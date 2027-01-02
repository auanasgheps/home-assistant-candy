"""Dedicated test suite for modern com.candy.tdlibrary tumble dryers (TD_SMARTPRO_*).

Grounded in Issue #57 (Candy CSO H7A3TE-S, TD_SMARTPRO_5D_HP_DOOR), probed cloud
catalog (31101741_CSO_H7A3TE-S.json), and decompiled APK bytecode (com.candy.tdlibrary).
"""

from __future__ import annotations

from datetime import UTC, datetime
import json
from pathlib import Path
from unittest.mock import AsyncMock, patch
from urllib.parse import parse_qs

from homeassistant.const import CONF_IP_ADDRESS, CONF_PASSWORD
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.candy import CONF_KEY_USE_ENCRYPTION, DOMAIN
from custom_components.candy.client.cloud import (
    CloudApplianceData,
    fetch_appliance_data,
)
from custom_components.candy.client.dryer_commands import (
    TD_RECIPE_UI_EXTRA,
    decode_dryer_recipe_id,
    encode_dryer_recipe_id,
)
from custom_components.candy.client.model import TumbleDryerStatus
from custom_components.candy.config_flow import apply_cloud_appliance_data
from custom_components.candy.const import (
    CONF_KEY_BRAND,
    CONF_KEY_DOWNLOADABLE_PROGRAMS,
    CONF_KEY_INTERFACE_TYPE,
    CONF_KEY_IS_TUMBLE_DRYER,
    CONF_KEY_MODE,
    CONF_KEY_PROGRAM_LANGUAGE,
    CONF_KEY_PROGRAMS,
    DATA_KEY_COORDINATOR,
    MODE_FULL_CONTROL,
    UNIQUE_ID_TUMBLE_ANTI_CREASE_BUTTON,
    UNIQUE_ID_TUMBLE_ANTI_CREASE_SWITCH,
    UNIQUE_ID_TUMBLE_BEST_IRONING_SWITCH,
    UNIQUE_ID_TUMBLE_DELAY_NUMBER,
    UNIQUE_ID_TUMBLE_DRY_LEVEL_SELECT,
    UNIQUE_ID_TUMBLE_EXTRA_SWITCH,
    UNIQUE_ID_TUMBLE_PROGRAM,
    UNIQUE_ID_TUMBLE_PROGRAM_SELECT,
    UNIQUE_ID_TUMBLE_RAPID_SELECT,
    UNIQUE_ID_TUMBLE_START_BUTTON,
    UNIQUE_ID_TUMBLE_STOP_BUTTON,
    UNIQUE_ID_TUMBLE_TIME_SELECT,
    UNIQUE_ID_TUMBLE_TOTAL_CYCLES,
)
from custom_components.candy.helpers import command_settling_delay

from .common import TEST_IP

_FIXTURES_DIR = Path(__file__).parent / "fixtures"

# Live Issue #57 statusTD telemetry from Candy CSO H7A3TE-S
_CSO_STATUS_IDLE = {
    "statusTD": {
        "StatoWiFi": "1",
        "StatoTD": "1",
        "Pr": "1",
        "PrPh": "0",
        "RemTime": "240",
        "DryLev": "2",
        "Time": "0",
        "Rapido": "0",
        "Refresh": "0",
        "CleanFilter": "0",
        "WaterTankFull": "0",
        "DryingManagerLevel": "2",
        "DelVal": "0",
        "DoorState": "1",
        "RecipeId": "NULL",
        "CheckUpState": "0",
        "CodiceErrore": "0",
        "Opt1": "0",
        "Opt2": "0",
        "Opt3": "0",
        "Opt4": "0",
        "Opt5": "0",
        "Opt6": "0",
        "Opt7": "0",
        "Opt8": "0",
    }
}

# Live Issue #57 http-getStatistics.json payload from Candy CSO H7A3TE-S
# s1..s21 sum = 100; low = 61, mid = 187, high = 104
_CSO_STATISTICS = {
    "statusCounters": {
        "s1": "3",
        "s2": "1",
        "s3": "4",
        "s4": "2",
        "s5": "10",
        "s6": "5",
        "s7": "20",
        "s8": "0",
        "s9": "15",
        "s10": "8",
        "s11": "2",
        "s12": "0",
        "s13": "10",
        "s14": "20",
        "s15": "0",
        "s16": "0",
        "s17": "0",
        "s18": "0",
        "s19": "0",
        "s20": "0",
        "s21": "0",
        "sCottonBone": "100",
        "sCottonStore": "180",
        "sCottonHang": "30",
        "sCottonIron": "10",
        "sSynthBone": "4",
        "sSynthStore": "7",
        "sSynthHang": "15",
        "sSynthIron": "6",
        "sCottonT120": "0",
        "sSynthT120": "0",
        "sCottonT60": "0",
        "sSynthT60": "0",
        "sCottonT180": "0",
        "sSynthT180": "0",
        "sCottonTMax": "0",
        "sSynthTMax": "0",
    }
}


def _load_cso_catalog() -> dict:
    with open(
        _FIXTURES_DIR / "catalog_cso_h7a3te_s_tumble_dryer.json", encoding="utf-8"
    ) as f:
        return json.load(f)


async def _setup_smartpro_dryer(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    status_payload: dict | None = None,
    interface_type: str = "TD_SMARTPRO_5D_HP_DOOR",
) -> MockConfigEntry:
    catalog = _load_cso_catalog()
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="test-smartpro-tumble-dryer",
        data={
            CONF_IP_ADDRESS: TEST_IP,
            CONF_KEY_USE_ENCRYPTION: False,
            CONF_PASSWORD: "",
            CONF_KEY_MODE: MODE_FULL_CONTROL,
            CONF_KEY_PROGRAMS: catalog["programs"],
            CONF_KEY_INTERFACE_TYPE: interface_type,
            CONF_KEY_IS_TUMBLE_DRYER: True,
            CONF_KEY_PROGRAM_LANGUAGE: "en",
        },
    )
    aioclient_mock.get(
        f"http://{TEST_IP}/http-read.json?encrypted=0",
        text=json.dumps(status_payload or _CSO_STATUS_IDLE),
    )
    aioclient_mock.get(
        f"http://{TEST_IP}/http-getStatistics.json?encrypted=0",
        text=json.dumps(_CSO_STATISTICS),
    )
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def _get_entity_id(
    hass: HomeAssistant, entry: MockConfigEntry, platform: str, template: str
) -> str:
    registry = er.async_get(hass)
    eid = registry.async_get_entity_id(
        platform, DOMAIN, template.format(entry.entry_id)
    )
    assert eid is not None, f"Entity {platform}.{template} not found"
    return eid


def test_config_flow_accepts_smartpro_dryer_full_control() -> None:
    """TD_SMARTPRO_5D_HP_DOOR stays in MODE_FULL_CONTROL instead of falling back to read_only."""
    catalog = _load_cso_catalog()
    appliance = CloudApplianceData(
        mac_address="aa-bb-cc-dd-ee-ff",
        encryption_key="0123456789abcdef",
        appliance_model="CSO H7A3TE-S",
        serial_number="3110174122241439",
        purchase_date="2023-01-01",
        programs=catalog["programs"],
        interface_type="TD_SMARTPRO_5D_HP_DOOR",
        downloadable_programs=[],
        brand="candy",
        appliance_type="tumble_dryer",
    )
    data = apply_cloud_appliance_data(
        {CONF_KEY_MODE: MODE_FULL_CONTROL},
        appliance,
        is_washing_machine=False,
        is_tumble_dryer=True,
        is_dishwasher=False,
    )
    assert data[CONF_KEY_MODE] == MODE_FULL_CONTROL
    assert data[CONF_KEY_INTERFACE_TYPE] == "TD_SMARTPRO_5D_HP_DOOR"
    assert command_settling_delay("TD_SMARTPRO_5D_HP_DOOR") == 15


async def test_smartpro_entities_filtering_dedup_delay_and_stats(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """Verify CSO H7A3TE-S entity registration, pos 15 hiding, Whites dedup, 30m delay, stats, and no DontTumbling."""
    entry = await _setup_smartpro_dryer(hass, aioclient_mock)
    registry = er.async_get(hass)

    # DontTumbling button must NOT be registered on tdlibrary dryers
    assert (
        registry.async_get_entity_id(
            "button", DOMAIN, UNIQUE_ID_TUMBLE_ANTI_CREASE_BUTTON.format(entry.entry_id)
        )
        is None
    )

    # Delay number has 30-minute step on 5D electronics
    delay_eid = _get_entity_id(hass, entry, "number", UNIQUE_ID_TUMBLE_DELAY_NUMBER)
    delay_state = hass.states.get(delay_eid)
    assert delay_state is not None
    assert delay_state.attributes["step"] == 30

    # Program select hides pos 15 (Small Load) and deduplicates Whites (pos 1 & pos 3)
    prog_eid = _get_entity_id(hass, entry, "select", UNIQUE_ID_TUMBLE_PROGRAM_SELECT)
    prog_state = hass.states.get(prog_eid)
    assert prog_state is not None
    options = prog_state.attributes["options"]
    assert "Small load" not in options
    assert options.count("Whites") == 1
    assert (
        len(options) == 13
    )  # 16 raw - pos 0 (OFF) - pos 15 (Small Load) - duplicate Whites

    # Telemetry Pr=3 (duplicate Whites slot) still resolves cleanly to "Whites"
    running_payload = json.loads(json.dumps(_CSO_STATUS_IDLE))
    running_payload["statusTD"]["StatoTD"] = "2"
    running_payload["statusTD"]["Pr"] = "3"
    coordinator = hass.data[DOMAIN][entry.entry_id][DATA_KEY_COORDINATOR]
    coordinator.async_set_updated_data(
        TumbleDryerStatus.from_json(running_payload["statusTD"])
    )
    await hass.async_block_till_done()
    prog_sensor_eid = _get_entity_id(hass, entry, "sensor", UNIQUE_ID_TUMBLE_PROGRAM)
    prog_sensor_state = hass.states.get(prog_sensor_eid)
    assert prog_sensor_state is not None
    assert prog_sensor_state.state == "3"
    assert prog_sensor_state.attributes["program_name"] == "Whites"

    # Single-step statistics sensor reports 100 total cycles + energy impact breakdown
    stats_eid = _get_entity_id(hass, entry, "sensor", UNIQUE_ID_TUMBLE_TOTAL_CYCLES)
    stats_state = hass.states.get(stats_eid)
    assert stats_state is not None
    assert stats_state.state == "100"
    assert stats_state.attributes["low_energy_cycles"] == 61
    assert stats_state.attributes["mid_energy_cycles"] == 187
    assert stats_state.attributes["high_energy_cycles"] == 104

    # Verify /http-prepareStatistics.json was NEVER called
    requested_urls = [str(call[1]) for call in aioclient_mock.mock_calls]
    assert not any("http-prepareStatistics.json" in u for u in requested_urls)


async def test_smartpro_time_options_and_option_switches_gating(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """Verify dynamic 70..220m / 70..150m timed options and Anti-Crease / Best Ironing switch gating."""
    entry = await _setup_smartpro_dryer(hass, aioclient_mock)
    prog_eid = _get_entity_id(hass, entry, "select", UNIQUE_ID_TUMBLE_PROGRAM_SELECT)
    time_eid = _get_entity_id(hass, entry, "select", UNIQUE_ID_TUMBLE_TIME_SELECT)
    ac_eid = _get_entity_id(hass, entry, "switch", UNIQUE_ID_TUMBLE_ANTI_CREASE_SWITCH)
    bi_eid = _get_entity_id(hass, entry, "switch", UNIQUE_ID_TUMBLE_BEST_IRONING_SWITCH)

    # Default program is Whites (pos 1): default_time_level=5, max_time_level=20 -> 70..220m, mask1=20
    time_state = hass.states.get(time_eid)
    assert time_state is not None
    assert time_state.attributes["options"] == [
        "off",
        "70",
        "80",
        "90",
        "100",
        "110",
        "120",
        "130",
        "140",
        "150",
        "160",
        "170",
        "180",
        "190",
        "200",
        "210",
        "220",
    ]
    assert hass.states.get(ac_eid).state == "off"
    assert hass.states.get(bi_eid).state == "off"

    # Turn Anti-Crease on for Whites
    await hass.services.async_call(
        "switch", "turn_on", {"entity_id": ac_eid}, blocking=True
    )
    assert hass.states.get(ac_eid).state == "on"

    # Select Synthetics (pos 6): default_time_level=5, max_time_level=13 -> 70..150m, mask1=20
    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": prog_eid, "option": "Synthetics"},
        blocking=True,
    )
    assert hass.states.get(time_eid).attributes["options"] == [
        "off",
        "70",
        "80",
        "90",
        "100",
        "110",
        "120",
        "130",
        "140",
        "150",
    ]
    assert hass.states.get(ac_eid).state == "on"

    # Select Woolmark (pos 2): set_dry_level=0, set_time_level=0, mask1=0 -> switches unavailable & reset
    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": prog_eid, "option": "Woolmark"},
        blocking=True,
    )
    assert hass.states.get(ac_eid).state == "unavailable"
    assert hass.states.get(bi_eid).state == "unavailable"
    assert hass.states.get(time_eid).state == "unavailable"


async def test_smartpro_start_standard_timed_fixed_delayed_and_stop(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """Verify exact tdlibrary wire commands for standard, timed, fixed (DryLev=0), delayed, and stop."""
    entry = await _setup_smartpro_dryer(hass, aioclient_mock)
    prog_eid = _get_entity_id(hass, entry, "select", UNIQUE_ID_TUMBLE_PROGRAM_SELECT)
    level_eid = _get_entity_id(hass, entry, "select", UNIQUE_ID_TUMBLE_DRY_LEVEL_SELECT)
    time_eid = _get_entity_id(hass, entry, "select", UNIQUE_ID_TUMBLE_TIME_SELECT)
    delay_eid = _get_entity_id(hass, entry, "number", UNIQUE_ID_TUMBLE_DELAY_NUMBER)
    ac_eid = _get_entity_id(hass, entry, "switch", UNIQUE_ID_TUMBLE_ANTI_CREASE_SWITCH)
    bi_eid = _get_entity_id(hass, entry, "switch", UNIQUE_ID_TUMBLE_BEST_IRONING_SWITCH)
    start_eid = _get_entity_id(hass, entry, "button", UNIQUE_ID_TUMBLE_START_BUTTON)
    stop_eid = _get_entity_id(hass, entry, "button", UNIQUE_ID_TUMBLE_STOP_BUTTON)

    sent_commands: list[str] = []

    async def _capture_send(query: str) -> None:
        sent_commands.append(query)

    with (
        patch(
            "custom_components.candy.client.CandyClient.send_command",
            new=AsyncMock(side_effect=_capture_send),
        ),
        patch("custom_components.candy.button.asyncio.sleep", new=AsyncMock()),
    ):
        # 1. Standard start: Whites (pos 1) with Store Dry (3) + Anti-Crease (16) + Best Ironing (4) -> OptMsk=20
        await hass.services.async_call(
            "select",
            "select_option",
            {"entity_id": level_eid, "option": "store_dry"},
            blocking=True,
        )
        await hass.services.async_call(
            "switch", "turn_on", {"entity_id": ac_eid}, blocking=True
        )
        await hass.services.async_call(
            "switch", "turn_on", {"entity_id": bi_eid}, blocking=True
        )
        await hass.services.async_call(
            "button", "press", {"entity_id": start_eid}, blocking=True
        )

        qs = parse_qs(sent_commands[-1])
        assert qs["Write"] == ["1"]
        assert qs["PrNm"] == ["1"]
        assert qs["DryLev"] == ["3"]
        assert qs["OptMsk"] == ["20"]
        assert qs["PrStr"] == ["Whites"]
        assert qs["StSt"] == ["1"]
        assert "RecipeId" in qs and len(qs["RecipeId"][0]) > 0
        assert "Pa" not in qs and "Sel" not in qs

        # 2. Timed + 30-min delayed start: Synthetics (pos 6), 100 min (key 8), delay 30 min, no switches -> OptMsk=1
        await hass.services.async_call(
            "switch", "turn_off", {"entity_id": ac_eid}, blocking=True
        )
        await hass.services.async_call(
            "switch", "turn_off", {"entity_id": bi_eid}, blocking=True
        )
        await hass.services.async_call(
            "select",
            "select_option",
            {"entity_id": prog_eid, "option": "Synthetics"},
            blocking=True,
        )
        await hass.services.async_call(
            "select",
            "select_option",
            {"entity_id": time_eid, "option": "100"},
            blocking=True,
        )
        await hass.services.async_call(
            "number",
            "set_value",
            {"entity_id": delay_eid, "value": 30},
            blocking=True,
        )
        await hass.services.async_call(
            "button", "press", {"entity_id": start_eid}, blocking=True
        )

        qs = parse_qs(sent_commands[-1])
        assert qs["PrNm"] == ["6"]
        assert qs["Time"] == ["8"]
        assert qs["OptMsk"] == ["1"]
        assert qs["StSt"] == ["1"]
        assert qs["DelMd"] == ["1"]
        assert qs["DelVl"] == ["30"]

        # 3. Fixed program with default_drying_level=0: Woolmark (pos 8), mask1=0 -> DryLev=0, OptMsk=0
        await hass.services.async_call(
            "number",
            "set_value",
            {"entity_id": delay_eid, "value": 0},
            blocking=True,
        )
        await hass.services.async_call(
            "select",
            "select_option",
            {"entity_id": prog_eid, "option": "Woolmark"},
            blocking=True,
        )
        await hass.services.async_call(
            "button", "press", {"entity_id": start_eid}, blocking=True
        )

        qs = parse_qs(sent_commands[-1])
        assert qs["PrNm"] == ["8"]
        assert qs["DryLev"] == ["0"]
        assert qs["OptMsk"] == ["0"]
        assert qs["StSt"] == ["1"]

        # 4. Stop while running: Write=1&StSt=0&PrNm=8 (no DelMd=0)
        running = json.loads(json.dumps(_CSO_STATUS_IDLE))
        running["statusTD"]["StatoTD"] = "2"
        running["statusTD"]["Pr"] = "8"
        coordinator = hass.data[DOMAIN][entry.entry_id][DATA_KEY_COORDINATOR]
        coordinator.async_set_updated_data(
            TumbleDryerStatus.from_json(running["statusTD"])
        )
        await hass.async_block_till_done()

        await hass.services.async_call(
            "button", "press", {"entity_id": stop_eid}, blocking=True
        )
        qs = parse_qs(sent_commands[-1])
        assert qs == {"Write": ["1"], "StSt": ["0"], "PrNm": ["8"]}


async def test_cloud_fetches_dryer_downloadable_programs(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """Verify cloud.py fetches /api/v1/td_wifi_download_programs.json for tumble_dryer."""
    catalog = _load_cso_catalog()
    aioclient_mock.get(
        "https://api-iot.he.services/ciam/authorize",
        json={"session_id": "sess-123"},
    )
    aioclient_mock.post(
        "https://api-iot.he.services/ciam/token",
        json={"tokens": {"id_token": "id-tok", "cognito_token": "cog-tok"}},
    )
    aioclient_mock.get(
        "https://simply-fi.herokuapp.com/api/v1/appliances.json?with_hidden_programs=1",
        json=[
            {
                "appliance": {
                    "mac_address": "aa-bb-cc-dd-ee-ff",
                    "encryption_key": "0123456789abcdef",
                    "appliance_model": "CSO H7A3TE-S",
                    "sixteen_digits_code": "3110174122241439",
                    "purchase_date": "2023-01-01",
                    "interface_type": "TD_SMARTPRO_5D_HP_DOOR",
                    "brand": "candy",
                    "appliance_type": "tumble_dryer",
                    "programs": catalog["programs"],
                }
            }
        ],
    )
    aioclient_mock.get(
        "https://simply-fi.herokuapp.com/api/v1/td_wifi_download_programs.json",
        json=[
            {
                "td_wifi_download_program": {
                    "id": 2,
                    "name": "DUAL_TD_PROGRAM_DOWNLOAD_DRY_DENIM_JEANS",
                }
            }
        ],
    )

    result = await fetch_appliance_data(
        async_get_clientsession(hass),
        "user@example.com",
        "secret",
        TEST_IP,
        expected_types=frozenset({"tumble_dryer"}),
    )
    assert result.matched is not None
    assert len(result.matched.downloadable_programs) == 1
    assert (
        result.matched.downloadable_programs[0]["name"]
        == "DUAL_TD_PROGRAM_DOWNLOAD_DRY_DENIM_JEANS"
    )
    requested_urls = [str(call[1]) for call in aioclient_mock.mock_calls]
    assert not any("wm_wd_programs.json" in u for u in requested_urls)


async def test_smartpro_stats_refresh_on_cycle_finish(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """Verify Total drying cycles refreshes immediately when a cycle transitions to FINISHED."""
    running_payload = json.loads(json.dumps(_CSO_STATUS_IDLE))
    running_payload["statusTD"]["StatoTD"] = "2"
    entry = await _setup_smartpro_dryer(hass, aioclient_mock, running_payload)

    stats_eid = _get_entity_id(hass, entry, "sensor", UNIQUE_ID_TUMBLE_TOTAL_CYCLES)
    assert hass.states.get(stats_eid).state == "100"

    # Update mock statistics to 101 cycles and transition dryer to FINISHED (StatoTD=8)
    updated_stats = json.loads(json.dumps(_CSO_STATISTICS))
    updated_stats["statusCounters"]["s1"] = "4"  # 100 -> 101
    aioclient_mock.clear_requests()
    aioclient_mock.get(
        f"http://{TEST_IP}/http-getStatistics.json?encrypted=0",
        text=json.dumps(updated_stats),
    )

    finished_payload = json.loads(json.dumps(_CSO_STATUS_IDLE))
    finished_payload["statusTD"]["StatoTD"] = "8"
    coordinator = hass.data[DOMAIN][entry.entry_id][DATA_KEY_COORDINATOR]
    coordinator.async_set_updated_data(
        TumbleDryerStatus.from_json(finished_payload["statusTD"])
    )
    await hass.async_block_till_done()

    assert hass.states.get(stats_eid).state == "101"


async def test_smartpro_switches_omitted_when_catalog_lacks_options(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """Verify Anti-Crease and Best Ironing switches are not registered if no program supports them."""
    catalog = _load_cso_catalog()
    # Keep only programs with mask1 == 0 (e.g. Eco, Jeans, Woolmark)
    no_opt_programs = [
        p
        for p in catalog["programs"]
        if any(
            cp.get("command_parameter", cp).get("name") == "mask1"
            and cp.get("command_parameter", cp).get("validation") == "0"
            for cp in (
                p.get("program", p).get("command_parameters")
                or p.get("program", p).get("parameters")
                or []
            )
        )
    ]
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="test-smartpro-no-opt-switches",
        data={
            CONF_IP_ADDRESS: TEST_IP,
            CONF_KEY_USE_ENCRYPTION: False,
            CONF_PASSWORD: "",
            CONF_KEY_MODE: MODE_FULL_CONTROL,
            CONF_KEY_PROGRAMS: no_opt_programs,
            CONF_KEY_INTERFACE_TYPE: "TD_SMARTPRO_5D_HP_DOOR",
            CONF_KEY_IS_TUMBLE_DRYER: True,
            CONF_KEY_PROGRAM_LANGUAGE: "en",
        },
    )
    aioclient_mock.get(
        f"http://{TEST_IP}/http-read.json?encrypted=0",
        text=json.dumps(_CSO_STATUS_IDLE),
    )
    aioclient_mock.get(
        f"http://{TEST_IP}/http-getStatistics.json?encrypted=0",
        text=json.dumps(_CSO_STATISTICS),
    )
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    registry = er.async_get(hass)
    assert (
        registry.async_get_entity_id(
            "switch", DOMAIN, UNIQUE_ID_TUMBLE_ANTI_CREASE_SWITCH.format(entry.entry_id)
        )
        is None
    )
    assert (
        registry.async_get_entity_id(
            "switch",
            DOMAIN,
            UNIQUE_ID_TUMBLE_BEST_IRONING_SWITCH.format(entry.entry_id),
        )
        is None
    )


def test_smartpro_translations_complete_across_all_locales() -> None:
    """Verify Smart Pro entity names, state attributes, and timed options across all locales."""
    base_dir = Path(__file__).parent.parent / "custom_components" / "candy"
    strings = json.loads((base_dir / "strings.json").read_text(encoding="utf-8"))
    en = json.loads((base_dir / "translations" / "en.json").read_text(encoding="utf-8"))
    assert strings["entity"] == en["entity"]

    expected_time_keys = {
        "off",
        "30",
        "45",
        "60",
        "70",
        "80",
        "90",
        "100",
        "110",
        "120",
        "130",
        "140",
        "150",
        "160",
        "170",
        "180",
        "190",
        "200",
        "210",
        "220",
    }
    expected_attrs = {
        "low_energy_cycles",
        "mid_energy_cycles",
        "high_energy_cycles",
    }

    for lang in ("en", "it", "es", "fr", "pt", "ca", "ru", "ua"):
        data = json.loads(
            (base_dir / "translations" / f"{lang}.json").read_text(encoding="utf-8")
        )
        entity = data["entity"]

        cycles = entity["sensor"]["tumble_total_cycles"]
        assert cycles["name"]
        assert set(cycles["state_attributes"]) == expected_attrs
        for attr in expected_attrs:
            assert cycles["state_attributes"][attr]["name"]

        switches = entity["switch"]
        assert switches["dryer_anti_crease_switch"]["name"]
        assert switches["dryer_best_ironing_switch"]["name"]
        assert switches["dryer_extra_programs_switch"]["name"]

        time_select = entity["select"]["dryer_time_select"]
        assert time_select["name"]
        assert set(time_select["state"]) == expected_time_keys
        if lang not in ("en", "fr"):
            for k, label in time_select["state"].items():
                if k != "off":
                    assert "minutes" not in label, (
                        f"Untranslated 'minutes' in {lang}.json for key {k}: {label}"
                    )


_SAMPLE_TD_DOWNLOADABLE = [
    {
        "id": 32,
        "brand": "candy",
        "name": "DUAL_TD_PROGRAM_DOWNLOAD_DRY_BATHROBE",
        "area": "DUAL_TD_PROGRAMS_DOWNLOAD_MENU_HOME_CARE",
        "command_parameters": {"parent": "22"},
    },
    {
        "id": 31,
        "brand": "candy",
        "name": "DUAL_TD_PROGRAM_DOWNLOAD_DRY_CUDDLY_TOYS",
        "area": "DUAL_TD_PROGRAMS_DOWNLOAD_MENU_SPECIAL_CARE",
        "command_parameters": {"parent": "25"},
    },
    {
        "id": 47,
        "brand": "candy",
        "name": "DUAL_TD_PROGRAM_DOWNLOAD_DRY_BACKPACKS",
        "area": "DUAL_TD_PROGRAMS_DOWNLOAD_MENU_HOME_CARE",
        "command_parameters": {"parent": "33"},
    },
    {
        "id": 49,
        "brand": "candy",
        "name": "DUAL_TD_PROGRAM_DOWNLOAD_DRY_AIR_REFRESH",
        "area": "DUAL_TD_PROGRAMS_DOWNLOAD_MENU_SPECIAL_CARE",
        "command_parameters": {"parent": "35"},
    },
    {
        "id": 48,
        "brand": "candy",
        "name": "DUAL_TD_PROGRAM_DOWNLOAD_DRY_RAPID_60_MIN_DELICATES",
        "area": "DUAL_TD_PROGRAMS_DOWNLOAD_MENU_SPECIAL_CARE",
        "command_parameters": {"parent": "34"},
    },
    {
        "id": 4,
        "brand": "hoover",
        "name": "DUAL_TD_PROGRAM_DOWNLOAD_DRY_BATHROBE",
        "area": "DUAL_TD_PROGRAMS_DOWNLOAD_MENU_HOME_CARE",
        "command_parameters": {"parent": "22"},
    },
]


async def test_smartpro_downloadable_extra_programs_e2e(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """Verify Special programs switch, select gating, start commands, and telemetry decoding."""
    catalog = _load_cso_catalog()
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            CONF_IP_ADDRESS: TEST_IP,
            CONF_PASSWORD: "",
            CONF_KEY_USE_ENCRYPTION: False,
            CONF_KEY_MODE: MODE_FULL_CONTROL,
            CONF_KEY_IS_TUMBLE_DRYER: True,
            CONF_KEY_INTERFACE_TYPE: "TD_SMARTPRO_5D_HP_DOOR",
            CONF_KEY_BRAND: "candy",
            CONF_KEY_PROGRAM_LANGUAGE: "en",
            CONF_KEY_PROGRAMS: catalog["programs"],
            CONF_KEY_DOWNLOADABLE_PROGRAMS: _SAMPLE_TD_DOWNLOADABLE,
        },
        entry_id="test_smartpro_extra_e2e",
    )
    aioclient_mock.get(
        f"http://{TEST_IP}/http-read.json?encrypted=0",
        text=json.dumps(_CSO_STATUS_IDLE),
    )
    aioclient_mock.get(
        f"http://{TEST_IP}/http-getStatistics.json?encrypted=0",
        text=json.dumps(_CSO_STATISTICS),
    )
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    extra_sw = _get_entity_id(hass, entry, "switch", UNIQUE_ID_TUMBLE_EXTRA_SWITCH)
    prog_eid = _get_entity_id(hass, entry, "select", UNIQUE_ID_TUMBLE_PROGRAM_SELECT)
    level_eid = _get_entity_id(hass, entry, "select", UNIQUE_ID_TUMBLE_DRY_LEVEL_SELECT)
    time_eid = _get_entity_id(hass, entry, "select", UNIQUE_ID_TUMBLE_TIME_SELECT)
    rapid_eid = _get_entity_id(hass, entry, "select", UNIQUE_ID_TUMBLE_RAPID_SELECT)
    ac_eid = _get_entity_id(hass, entry, "switch", UNIQUE_ID_TUMBLE_ANTI_CREASE_SWITCH)
    bi_eid = _get_entity_id(hass, entry, "switch", UNIQUE_ID_TUMBLE_BEST_IRONING_SWITCH)
    delay_eid = _get_entity_id(hass, entry, "number", UNIQUE_ID_TUMBLE_DELAY_NUMBER)
    start_eid = _get_entity_id(hass, entry, "button", UNIQUE_ID_TUMBLE_START_BUTTON)
    prog_sensor = _get_entity_id(hass, entry, "sensor", UNIQUE_ID_TUMBLE_PROGRAM)

    # 1. Switch starts OFF: only standard programs listed
    assert hass.states.get(extra_sw).state == "off"
    std_opts = hass.states.get(prog_eid).attributes["options"]
    assert "Home Care - Bathrobe" not in std_opts
    assert hass.states.get(ac_eid).state == "off"  # available on Whites

    # 2. Turn switch ON: 4 Candy extra programs appended in sorted "Category - Program" order
    await hass.services.async_call(
        "switch", "turn_on", {"entity_id": extra_sw}, blocking=True
    )
    await hass.async_block_till_done()
    all_opts = hass.states.get(prog_eid).attributes["options"]
    extra_tail = all_opts[len(std_opts) :]
    assert extra_tail == [
        "Home Care - Backpacks",
        "Home Care - Bathrobe",
        "Special Care - Air Refresh",
        "Special Care - Cuddly Toys",
    ]

    # 3. Selecting an extra program disables dry level, time, rapid, anti-crease, and best ironing
    await hass.services.async_call(
        "switch", "turn_on", {"entity_id": ac_eid}, blocking=True
    )
    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": prog_eid, "option": "Home Care - Bathrobe"},
        blocking=True,
    )
    await hass.async_block_till_done()
    assert hass.states.get(level_eid).state == "unavailable"
    assert hass.states.get(time_eid).state == "unavailable"
    assert hass.states.get(rapid_eid).state == "unavailable"
    assert hass.states.get(ac_eid).state == "unavailable"
    assert hass.states.get(bi_eid).state == "unavailable"

    # 4. Dispatch commands for dry-level, fixed, timed+delay, and rapid extra programs
    sent_commands: list[str] = []

    async def _capture_send(query: str) -> None:
        sent_commands.append(query)

    with (
        patch(
            "custom_components.candy.client.CandyClient.send_command",
            new=AsyncMock(side_effect=_capture_send),
        ),
        patch("custom_components.candy.button.asyncio.sleep", new=AsyncMock()),
    ):
        # Bathrobe (id 32, parent 22 -> WHITES pos 1 -> 22a DryLev=4, mask1=20 -> OptMsk=1)
        await hass.services.async_call(
            "button", "press", {"entity_id": start_eid}, blocking=True
        )
        qs = parse_qs(sent_commands[-1])
        assert qs["Write"] == ["1"]
        assert qs["PrNm"] == ["1"]
        assert qs["DryLev"] == ["4"]
        assert qs["OptMsk"] == ["1"]
        assert qs["PrStr"] == ["Bathrobe"]
        assert qs["StSt"] == ["1"]
        assert decode_dryer_recipe_id(qs["RecipeId"][0]) == (TD_RECIPE_UI_EXTRA, 32)
        assert "Time" not in qs and "Rapido" not in qs

        # Cuddly Toys (id 31, parent 25 -> WOOLMARK pos 8 -> fixed/no-param, mask1=0 -> OptMsk=0)
        await hass.services.async_call(
            "select",
            "select_option",
            {"entity_id": prog_eid, "option": "Special Care - Cuddly Toys"},
            blocking=True,
        )
        await hass.services.async_call(
            "button", "press", {"entity_id": start_eid}, blocking=True
        )
        qs = parse_qs(sent_commands[-1])
        assert qs["PrNm"] == ["8"]
        assert qs["OptMsk"] == ["0"]
        assert qs["PrStr"] == ["Cuddly Toys"]
        assert qs["StSt"] == ["1"]
        assert "DryLev" not in qs and "Time" not in qs and "Rapido" not in qs
        assert decode_dryer_recipe_id(qs["RecipeId"][0]) == (TD_RECIPE_UI_EXTRA, 31)

        # Backpacks (id 47, parent 33 -> SYNTHETICS pos 6 -> Time=7, delay 30 min)
        await hass.services.async_call(
            "select",
            "select_option",
            {"entity_id": prog_eid, "option": "Home Care - Backpacks"},
            blocking=True,
        )
        await hass.services.async_call(
            "number", "set_value", {"entity_id": delay_eid, "value": 30}, blocking=True
        )
        await hass.services.async_call(
            "button", "press", {"entity_id": start_eid}, blocking=True
        )
        qs = parse_qs(sent_commands[-1])
        assert qs["PrNm"] == ["6"]
        assert qs["Time"] == ["7"]
        assert qs["OptMsk"] == ["1"]
        assert qs["StSt"] == ["1"]
        assert qs["DelMd"] == ["1"]
        assert qs["DelVl"] == ["30"]
        assert decode_dryer_recipe_id(qs["RecipeId"][0]) == (TD_RECIPE_UI_EXTRA, 47)

        # Air Refresh (id 49, parent 35 -> SAVING_30_MIN pos 11 -> Rapido=1, no delay)
        await hass.services.async_call(
            "number", "set_value", {"entity_id": delay_eid, "value": 0}, blocking=True
        )
        await hass.services.async_call(
            "select",
            "select_option",
            {"entity_id": prog_eid, "option": "Special Care - Air Refresh"},
            blocking=True,
        )
        await hass.services.async_call(
            "button", "press", {"entity_id": start_eid}, blocking=True
        )
        qs = parse_qs(sent_commands[-1])
        assert qs["PrNm"] == ["11"]
        assert qs["Rapido"] == ["1"]
        assert qs["OptMsk"] == ["0"]
        assert qs["StSt"] == ["1"]
        assert "DelMd" not in qs
        assert decode_dryer_recipe_id(qs["RecipeId"][0]) == (TD_RECIPE_UI_EXTRA, 49)

    # 5. Turning Special programs switch OFF resets select and re-enables secondary controls
    await hass.services.async_call(
        "switch", "turn_off", {"entity_id": extra_sw}, blocking=True
    )
    await hass.async_block_till_done()
    assert hass.states.get(prog_eid).state == "Whites"
    assert hass.states.get(level_eid).state != "unavailable"
    assert hass.states.get(ac_eid).state == "off"

    # 6. Running telemetry with extra RecipeId decodes in program sensor even when switch is OFF
    bathrobe_rid = encode_dryer_recipe_id(
        TD_RECIPE_UI_EXTRA, 32, datetime(2025, 6, 15, 10, 0, tzinfo=UTC)
    )
    running = json.loads(json.dumps(_CSO_STATUS_IDLE))
    running["statusTD"]["StatoTD"] = "2"
    running["statusTD"]["Pr"] = "1"
    running["statusTD"]["RecipeId"] = bathrobe_rid
    coordinator = hass.data[DOMAIN][entry.entry_id][DATA_KEY_COORDINATOR]
    coordinator.async_set_updated_data(TumbleDryerStatus.from_json(running["statusTD"]))
    await hass.async_block_till_done()

    sensor_state = hass.states.get(prog_sensor)
    assert sensor_state.attributes["program_name"] == "Bathrobe"
    assert sensor_state.attributes.get("description")
    # Program select stays unavailable while running, and reports extra name when switch is ON
    await hass.services.async_call(
        "switch", "turn_on", {"entity_id": extra_sw}, blocking=True
    )
    await hass.async_block_till_done()
    assert hass.states.get(prog_eid).state == "unavailable"

    # 7. Special programs switch becomes unavailable when remote control is off
    local_mode = json.loads(json.dumps(_CSO_STATUS_IDLE))
    local_mode["statusTD"]["StatoWiFi"] = "0"
    coordinator.async_set_updated_data(
        TumbleDryerStatus.from_json(local_mode["statusTD"])
    )
    await hass.async_block_till_done()
    assert hass.states.get(extra_sw).state == "unavailable"
