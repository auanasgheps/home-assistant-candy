"""Regression tests for appliance schedule forecasts and program disclosures."""

from collections.abc import Iterator
import datetime as dt
from pathlib import Path
from typing import Any
from unittest.mock import patch
from zoneinfo import ZoneInfo

from homeassistant.core import HomeAssistant
from homeassistant.helpers.template import Template
import pytest
import yaml

from custom_components.candy.const import DOMAIN

APPLIANCES = (
    "washing-machine",
    "washer-dryer",
    "tumble-dryer",
    "dishwasher",
)
PREFIX = f"test_{DOMAIN}_appliance"


def _cards(value: Any) -> Iterator[dict[str, Any]]:
    if isinstance(value, dict):
        if "type" in value:
            yield value
        for child in value.values():
            yield from _cards(child)
    elif isinstance(value, list):
        for child in value:
            yield from _cards(child)


@pytest.fixture(params=APPLIANCES)
def appliance_card(request: pytest.FixtureRequest) -> tuple[str, dict[str, Any]]:
    name = request.param
    path = Path(__file__).parent.parent / "dashboard" / f"{name}.yaml"
    content = path.read_text(encoding="utf-8").replace("<machine_name>", PREFIX)
    return name, yaml.safe_load(content)


def _forecast(card: dict[str, Any], label: str) -> dict[str, Any]:
    return next(item for item in _cards(card) if item.get("primary") == label)


def _set_forecast_states(
    hass: HomeAssistant, name: str, state: str, delay: str, duration: int
) -> None:
    hass.states.async_set(
        f"sensor.{PREFIX}",
        state,
        {"delay_value": 60, "delayed_start_minutes": 60},
    )
    hass.states.async_set(f"number.{PREFIX}_delay", delay)
    hass.states.async_set(f"sensor.{PREFIX}_wash_scheduled_start", "unavailable")
    hass.states.async_set(f"sensor.{PREFIX}_wash_scheduled_finish", "unavailable")
    hass.states.async_set(f"sensor.{PREFIX}_estimated_cycle_duration", str(duration))
    suffix = "dryer_program" if name == "tumble-dryer" else "program"
    hass.states.async_set(
        f"sensor.{PREFIX}_{suffix}", "Cotton", {"duration_minutes": duration}
    )
    for suffix in (
        "wash_cycle_remaining_time",
        "dryer_cycle_remaining_time",
        "remaining_time",
    ):
        hass.states.async_set(f"sensor.{PREFIX}_{suffix}", "45")


def _render(hass: HomeAssistant, template: str, now: str) -> str:
    timezone = ZoneInfo("Europe/Paris")
    fixed_now = dt.datetime.fromisoformat(now).astimezone(timezone)
    with (
        patch("homeassistant.util.dt.now", return_value=fixed_now),
        patch("homeassistant.util.dt.DEFAULT_TIME_ZONE", timezone),
    ):
        return str(Template(template, hass).async_render()).strip()


def test_forecast_visibility(appliance_card: tuple[str, dict[str, Any]]) -> None:
    """Both forecasts accept positive delay and delayed appliance states."""
    _, card = appliance_card
    for label in ("Scheduled start", "Scheduled finish"):
        wrapper = next(
            item
            for item in _cards(card)
            if item.get("type") == "conditional"
            and item.get("card", {}).get("primary") == label
        )
        alternatives = wrapper["conditions"][0]["conditions"]
        assert any(
            condition.get("condition") == "numeric_state"
            and condition.get("entity") == f"number.{PREFIX}_delay"
            and condition.get("above") == 0
            for condition in alternatives
        )
        states = next(
            condition["state"]
            for condition in alternatives
            if condition["condition"] == "state"
        )
        assert "Delayed start programmed" in states
        assert ("Running" in states) == (label == "Scheduled finish")
        assert ("Paused" in states) == (label == "Scheduled finish")


@pytest.mark.parametrize(
    ("now", "expected_start", "expected_finish"),
    [
        ("2026-01-01T12:00:00+00:00", "14:00", "15:30"),
        ("2026-01-01T22:00:00+00:00", "00:00", "01:30"),
        ("2026-03-29T00:30:00+00:00", "03:30", "05:00"),
    ],
)
async def test_delay_forecasts(
    hass: HomeAssistant,
    appliance_card: tuple[str, dict[str, Any]],
    now: str,
    expected_start: str,
    expected_finish: str,
) -> None:
    name, card = appliance_card
    _set_forecast_states(hass, name, "Idle", "60", 90)
    assert (
        _render(hass, _forecast(card, "Scheduled start")["secondary"], now)
        == expected_start
    )
    assert (
        _render(hass, _forecast(card, "Scheduled finish")["secondary"], now)
        == expected_finish
    )


@pytest.mark.parametrize("state", ["Running", "Paused"])
async def test_active_finish_uses_remaining_time(
    hass: HomeAssistant, appliance_card: tuple[str, dict[str, Any]], state: str
) -> None:
    name, card = appliance_card
    _set_forecast_states(hass, name, state, "unavailable", 90)
    assert (
        _render(
            hass,
            _forecast(card, "Scheduled finish")["secondary"],
            "2026-01-01T12:00:00+00:00",
        )
        == "13:45"
    )


async def test_delayed_countdown_without_available_control(
    hass: HomeAssistant, appliance_card: tuple[str, dict[str, Any]]
) -> None:
    name, card = appliance_card
    _set_forecast_states(hass, name, "Delayed start programmed", "unavailable", 90)
    hass.states.async_set(
        f"sensor.{PREFIX}_wash_scheduled_start", "2026-01-01T13:00:00+00:00"
    )
    hass.states.async_set(
        f"sensor.{PREFIX}_wash_scheduled_finish", "2026-01-01T14:30:00+00:00"
    )
    now = "2026-01-01T12:00:00+00:00"
    assert (
        _render(hass, _forecast(card, "Scheduled start")["secondary"], now) == "14:00"
    )
    assert (
        _render(hass, _forecast(card, "Scheduled finish")["secondary"], now) == "15:30"
    )


async def test_duration_change_and_missing_duration(
    hass: HomeAssistant, appliance_card: tuple[str, dict[str, Any]]
) -> None:
    name, card = appliance_card
    template = _forecast(card, "Scheduled finish")["secondary"]
    now = "2026-01-01T12:00:00+00:00"
    _set_forecast_states(hass, name, "Idle", "60", 30)
    assert _render(hass, template, now) == "14:30"
    _set_forecast_states(hass, name, "Idle", "60", 0)
    assert _render(hass, template, now) == "Duration unavailable"
    _set_forecast_states(hass, name, "Idle", "unavailable", 0)
    assert (
        _render(hass, _forecast(card, "Scheduled start")["secondary"], now)
        == "Start time unavailable"
    )


async def test_description_disclosure(
    hass: HomeAssistant, appliance_card: tuple[str, dict[str, Any]]
) -> None:
    name, card = appliance_card
    disclosure = next(item for item in _cards(card) if item.get("type") == "markdown")
    assert disclosure["show_empty"] is False
    suffix = "dryer_program" if name == "tumble-dryer" else "program_description"
    description = "Wash <delicate> fabrics & cotton. " * 20
    hass.states.async_set(
        f"sensor.{PREFIX}_{suffix}", "Description", {"description": description}
    )
    rendered = _render(hass, disclosure["content"], "2026-01-01T12:00:00+00:00")
    assert "<details>" in rendered
    assert "<summary>Program description</summary>" in rendered
    assert "<delicate>" not in rendered
    assert rendered.count("&lt;delicate&gt;") == 20
    assert "<details open" not in rendered
    hass.states.async_set(f"sensor.{PREFIX}_{suffix}", "unavailable")
    assert _render(hass, disclosure["content"], "2026-01-01T12:00:00+00:00") == ""
