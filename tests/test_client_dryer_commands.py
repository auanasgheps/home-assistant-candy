"""Tests for tumble dryer command builders."""

from datetime import UTC, datetime

import pytest

from custom_components.candy.client.dryer_commands import (
    TD_RECIPE_UI_STANDARD,
    TD_RECIPE_UI_TIMED,
    DualTechDryerCommandBuilder,
    ModernDryerCommandBuilder,
    compute_dryer_opt_mask,
    dryer_supports_half_hour_delay,
    encode_dryer_recipe_id,
    get_dryer_command_builder,
    is_dualtech_dryer_interface,
    is_modern_dryer_interface,
    is_supported_dryer_interface,
)


def test_dualtech_standard_start() -> None:
    builder = DualTechDryerCommandBuilder()
    params = builder.build_standard_start(selector_position=2, dry_level=3)
    assert params == {
        "Write": 1,
        "Pa": 0,
        "Sel": 0,
        "PrNm": 2,
        "DryLev": 3,
        "StSt": 1,
    }


def test_dualtech_timed_start() -> None:
    builder = DualTechDryerCommandBuilder()
    params = builder.build_timed_start(selector_position=5, time_minutes=60)
    assert params == {
        "Write": 1,
        "Pa": 0,
        "Sel": 0,
        "PrNm": 5,
        "Time": 60,
        "StSt": 1,
    }


def test_dualtech_rapid_start() -> None:
    builder = DualTechDryerCommandBuilder()
    params = builder.build_rapid_start(selector_position=3, rapid_level=2)
    assert params == {
        "Write": 1,
        "Pa": 0,
        "Sel": 0,
        "PrNm": 3,
        "Rapido": 2,
        "StSt": 1,
    }


def test_dualtech_delay_start() -> None:
    builder = DualTechDryerCommandBuilder()
    params = builder.build_delay_start(
        selector_position=1, dry_level=4, delay_minutes=180
    )
    assert params == {
        "Write": 1,
        "Pa": 0,
        "Sel": 0,
        "PrNm": 1,
        "DryLev": 4,
        "DelMd": 1,
        "DelVl": 180,
    }


def test_dualtech_timed_delay_start() -> None:
    builder = DualTechDryerCommandBuilder()
    params = builder.build_timed_delay_start(
        selector_position=3, time_minutes=45, delay_minutes=60
    )
    assert params == {
        "Write": 1,
        "Pa": 0,
        "Sel": 0,
        "PrNm": 3,
        "Time": 45,
        "DelMd": 1,
        "DelVl": 60,
    }


def test_dualtech_stop() -> None:
    builder = DualTechDryerCommandBuilder()
    params = builder.build_stop(current_program=4)
    assert params == {
        "Write": 1,
        "StSt": 0,
        "DelMd": 0,
        "PrNm": 4,
    }


def test_dualtech_pause() -> None:
    builder = DualTechDryerCommandBuilder()
    params = builder.build_pause()
    assert params == {
        "Write": 1,
        "SetPauseDryMgr": 1,
    }


def test_dualtech_resume() -> None:
    builder = DualTechDryerCommandBuilder()
    params = builder.build_resume()
    assert params == {
        "Write": 1,
        "SetRestartDryMgr": 1,
    }


def test_dualtech_cancel_anticrease() -> None:
    builder = DualTechDryerCommandBuilder()
    params = builder.build_cancel_anticrease()
    assert params == {
        "Write": 1,
        "DontTumbling": 1,
    }


def test_dualtech_checkup_start() -> None:
    builder = DualTechDryerCommandBuilder()
    params = builder.build_checkup_start()
    assert params == {
        "Write": 1,
        "CheckUpState": 1,
    }


def test_dualtech_checkup_reset() -> None:
    builder = DualTechDryerCommandBuilder()
    params = builder.build_checkup_reset()
    assert params == {
        "Write": 1,
        "CheckUpState": 0,
    }


def test_dualtech_reset_warnings() -> None:
    builder = DualTechDryerCommandBuilder()
    params = builder.build_reset_warnings()
    assert params == {
        "Write": 1,
        "ResetWarnings": 1,
    }


def test_is_dualtech_dryer_interface() -> None:
    assert is_dualtech_dryer_interface("TD_DIGIT_1") is True
    assert is_dualtech_dryer_interface("td_digit_pro") is True
    assert is_dualtech_dryer_interface("TD_LED_3") is True
    assert is_dualtech_dryer_interface("3D_DUAL") is True
    assert is_dualtech_dryer_interface("BIANCA") is False
    assert is_dualtech_dryer_interface("RAPIDO") is False
    assert is_dualtech_dryer_interface("") is False
    assert is_dualtech_dryer_interface(None) is False


def test_get_dryer_command_builder() -> None:
    builder = get_dryer_command_builder("TD_DIGIT_1")
    assert isinstance(builder, DualTechDryerCommandBuilder)

    modern = get_dryer_command_builder("TD_SMARTPRO_5D_HP_DOOR")
    assert isinstance(modern, ModernDryerCommandBuilder)

    with pytest.raises(ValueError, match="Unsupported tumble dryer"):
        get_dryer_command_builder("UNKNOWN_INTERFACE")


def test_modern_dryer_interface_helpers() -> None:
    assert is_modern_dryer_interface("TD_SMARTPRO_5D_HP_DOOR") is True
    assert is_modern_dryer_interface("td_smartpro_3d_hp_door") is True
    assert is_modern_dryer_interface("TD_DIGIT_HP_DOOR") is False
    assert is_modern_dryer_interface(None) is False

    assert is_supported_dryer_interface("TD_SMARTPRO_5D_HP_DOOR") is True
    assert is_supported_dryer_interface("TD_DIGIT_HP_DOOR") is True
    assert is_supported_dryer_interface("BIANCA") is False

    assert dryer_supports_half_hour_delay("TD_SMARTPRO_5D_HP_DOOR") is True
    assert dryer_supports_half_hour_delay("TD_SMARTPRO_3D_HP_DOOR") is False
    assert dryer_supports_half_hour_delay("TD_DIGIT_HP_DOOR") is False
    assert dryer_supports_half_hour_delay(None) is False


def test_compute_dryer_opt_mask() -> None:
    assert compute_dryer_opt_mask(0, True, True) == 0
    assert compute_dryer_opt_mask(20, False, False) == 1
    assert compute_dryer_opt_mask(20, True, False) == 16
    assert compute_dryer_opt_mask(20, False, True) == 4
    assert compute_dryer_opt_mask(20, True, True) == 20


def test_encode_dryer_recipe_id() -> None:
    dt = datetime(2025, 1, 1, 12, 0, tzinfo=UTC)
    rid_std = encode_dryer_recipe_id(TD_RECIPE_UI_STANDARD, 1, dt)
    rid_timed = encode_dryer_recipe_id(TD_RECIPE_UI_TIMED, 6, dt)
    assert rid_std.isalnum()
    assert rid_timed.isalnum()
    assert rid_std != rid_timed


def test_modern_dryer_command_builder() -> None:
    builder = ModernDryerCommandBuilder()

    assert builder.build_standard_start(
        1, 3, opt_mask=20, recipe_id="abc", pr_str="Whites"
    ) == {
        "Write": 1,
        "PrNm": 1,
        "DryLev": 3,
        "OptMsk": 20,
        "RecipeId": "abc",
        "PrStr": "Whites",
        "StSt": 1,
    }

    assert builder.build_timed_start(
        6, 150, opt_mask=1, recipe_id="xyz", pr_str="Synthetics"
    ) == {
        "Write": 1,
        "PrNm": 6,
        "Time": 13,
        "OptMsk": 1,
        "RecipeId": "xyz",
        "PrStr": "Synthetics",
        "StSt": 1,
    }

    with pytest.raises(ValueError, match="Unsupported modern dryer timed duration"):
        builder.build_timed_start(6, 45)

    assert builder.build_delay_start(
        1, 2, 30, opt_mask=16, recipe_id="d1", pr_str="Whites"
    ) == {
        "Write": 1,
        "PrNm": 1,
        "DryLev": 2,
        "OptMsk": 16,
        "RecipeId": "d1",
        "PrStr": "Whites",
        "StSt": 1,
        "DelMd": 1,
        "DelVl": 30,
    }

    assert builder.build_timed_delay_start(
        6, 70, 60, opt_mask=1, recipe_id="d2", pr_str="Synthetics"
    ) == {
        "Write": 1,
        "PrNm": 6,
        "Time": 5,
        "OptMsk": 1,
        "RecipeId": "d2",
        "PrStr": "Synthetics",
        "StSt": 1,
        "DelMd": 1,
        "DelVl": 60,
    }

    assert builder.build_stop(6) == {"Write": 1, "StSt": 0, "PrNm": 6}
    assert builder.build_pause() == {"Write": 1, "SetPauseDryMgr": 1}
    assert builder.build_resume() == {"Write": 1, "SetRestartDryMgr": 1}
    assert builder.build_checkup_start() == {"Write": 1, "CheckUpState": 1}
    assert builder.build_checkup_reset() == {"Write": 1, "CheckUpState": 0}
    assert builder.build_reset_warnings() == {"Write": 1, "ResetWarnings": 1}

    with pytest.raises(NotImplementedError):
        builder.build_cancel_anticrease()
