"""Tests for program metadata used by the appliance dashboard cards."""

import dataclasses
from unittest.mock import MagicMock, patch

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry, load_fixture
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.candy.client import TumbleDryerProgram
from custom_components.candy.client.model import MachineState
from custom_components.candy.const import (
    CONF_KEY_INTERFACE_TYPE,
    CONF_KEY_MODE,
    CONF_KEY_PROGRAM_LANGUAGE,
    CONF_KEY_PROGRAMS,
    DATA_KEY_COORDINATOR,
    DOMAIN,
    MODE_FULL_CONTROL,
    UNIQUE_ID_DISHWASHER_PROGRAM,
    UNIQUE_ID_DISHWASHER_PROGRAM_SELECT,
    UNIQUE_ID_TUMBLE_PROGRAM,
    UNIQUE_ID_TUMBLE_PROGRAM_SELECT,
    UNIQUE_ID_TUMBLE_RAPID_SELECT,
    UNIQUE_ID_TUMBLE_TIME_SELECT,
)
from custom_components.candy.select import CandyWashProgramDescriptionSensor
from custom_components.candy.sensor import CandyDishwasherProgramDescriptionSensor

from .common import init_integration

DRYER_PROGRAMS = [
    {
        "position": 1,
        "name": "NFC_TD_PROGRAM_NAME_WHITES",
        "parameters": {
            "selector_position": 1,
            "duration": 90,
            "set_dry_level": 1,
            "set_time_level": 1,
            "set_rapido": 1,
        },
    },
    {
        "position": 2,
        "name": "NFC_TD_PROGRAM_NAME_MIX_AND_DRY",
        "parameters": {"selector_position": 2, "duration": 120, "set_dry_level": 1},
    },
]


def _entity(
    hass: HomeAssistant, entry: MockConfigEntry, domain: str, unique_id: str
) -> str:
    entity_id = er.async_get(hass).async_get_entity_id(
        domain, DOMAIN, unique_id.format(entry.entry_id)
    )
    assert entity_id is not None
    return entity_id


async def test_dryer_metadata_tracks_program_and_duration_controls(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    entry = await init_integration(
        hass,
        aioclient_mock,
        load_fixture("tumble_dryer/idle.json"),
        extra_config_data={
            CONF_KEY_MODE: MODE_FULL_CONTROL,
            CONF_KEY_PROGRAMS: DRYER_PROGRAMS,
            CONF_KEY_PROGRAM_LANGUAGE: "en",
            CONF_KEY_INTERFACE_TYPE: "TD_DIGIT_HP_DOOR",
        },
    )
    program_sensor = _entity(hass, entry, "sensor", UNIQUE_ID_TUMBLE_PROGRAM)
    state = hass.states.get(program_sensor)
    assert state is not None
    assert state.attributes["duration_minutes"] == 90
    assert state.attributes["description"] == TumbleDryerProgram.from_dict(
        DRYER_PROGRAMS[0]
    ).localized_description("en")

    for unique_id, option, expected_duration in (
        (UNIQUE_ID_TUMBLE_TIME_SELECT, "60", 60),
        (UNIQUE_ID_TUMBLE_RAPID_SELECT, "45", 45),
        (UNIQUE_ID_TUMBLE_RAPID_SELECT, "off", 60),
        (UNIQUE_ID_TUMBLE_PROGRAM_SELECT, "Mix & Dry", 120),
    ):
        if unique_id == UNIQUE_ID_TUMBLE_PROGRAM_SELECT:
            option = TumbleDryerProgram.from_dict(DRYER_PROGRAMS[1]).localized_name(
                "en"
            )
        await hass.services.async_call(
            "select",
            "select_option",
            {"entity_id": _entity(hass, entry, "select", unique_id), "option": option},
            blocking=True,
        )
        await hass.async_block_till_done()
        state = hass.states.get(program_sensor)
        assert state is not None
        assert state.attributes["duration_minutes"] == expected_duration

    coordinator = hass.data[DOMAIN][entry.entry_id][DATA_KEY_COORDINATOR]
    coordinator.async_set_updated_data(
        dataclasses.replace(
            coordinator.data,
            machine_state=MachineState.DELAYED_START_PROGRAMMED,
            delay_value=60,
        )
    )
    await hass.async_block_till_done()
    selector = hass.states.get(
        _entity(hass, entry, "select", UNIQUE_ID_TUMBLE_PROGRAM_SELECT)
    )
    assert selector is not None and selector.state == "unavailable"
    state = hass.states.get(program_sensor)
    assert state is not None
    assert state.attributes["duration_minutes"] == 120
    assert state.attributes["program_name"] == TumbleDryerProgram.from_dict(
        DRYER_PROGRAMS[1]
    ).localized_name("en")


async def test_dishwasher_duration_updates_with_selection(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    entry = await init_integration(
        hass,
        aioclient_mock,
        load_fixture("dishwasher/idle.json"),
        statistics_response='{"statusCounters": {"Program1": "10"}}',
        extra_config_data={CONF_KEY_MODE: MODE_FULL_CONTROL},
    )
    selector = _entity(hass, entry, "select", UNIQUE_ID_DISHWASHER_PROGRAM_SELECT)
    program_sensor = _entity(hass, entry, "sensor", UNIQUE_ID_DISHWASHER_PROGRAM)
    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": selector, "option": "eco_45"},
        blocking=True,
    )
    await hass.async_block_till_done()
    state = hass.states.get(program_sensor)
    assert state is not None
    assert state.attributes["duration_minutes"] == 180


def test_washer_description_retains_complete_text() -> None:
    description = "Wash delicate fabrics. " * 30
    entry = MockConfigEntry(domain=DOMAIN, data={})
    sensor = CandyWashProgramDescriptionSensor(MagicMock(), entry)
    program = MagicMock()
    program.localized_description.return_value = description
    sensor.reset_for_standard_program(program)
    assert sensor.native_value == description[:255]
    assert sensor.extra_state_attributes["description"] == description


def test_dishwasher_description_retains_complete_text(hass: HomeAssistant) -> None:
    description = "Wash delicate tableware. " * 30
    entry = MockConfigEntry(domain=DOMAIN, data={})
    coordinator = MagicMock()
    coordinator.data.program = "P1"
    coordinator.data.running = True
    sensor = CandyDishwasherProgramDescriptionSensor(coordinator, entry)
    sensor.hass = hass
    with patch(
        "custom_components.candy.sensor.resolve_dishwasher_program_description",
        return_value=description,
    ):
        assert sensor.native_value == description[:255]
        assert sensor.extra_state_attributes["description"] == description
