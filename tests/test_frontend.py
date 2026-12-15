"""Tests for Candy bundled frontend asset registration and JS/Python key alignment."""

from __future__ import annotations

import json
from pathlib import Path
import re
from unittest.mock import AsyncMock, MagicMock, patch

from homeassistant.core import HomeAssistant

from custom_components.candy.const import WASH_OPTIONS
from custom_components.candy.frontend import (
    DATA_KEY_FRONTEND_REGISTERED,
    URL_BASE,
    async_register_frontend,
)

FRONTEND_DIR = (
    Path(__file__).resolve().parent.parent / "custom_components" / "candy" / "frontend"
)
CANDY_DIR = Path(__file__).resolve().parent.parent / "custom_components" / "candy"


async def test_async_register_frontend_registers_once(hass: HomeAssistant) -> None:
    """Static path and extra JS URL should be registered once per HA instance."""
    hass.http = MagicMock()
    hass.http.async_register_static_paths = AsyncMock()
    hass.config.components.add("frontend")

    manifest = json.loads((CANDY_DIR / "manifest.json").read_text(encoding="utf-8"))
    versioned_url_base = f"{URL_BASE}/{manifest['version']}"
    expected_url = f"{versioned_url_base}/candy-dashboard.js"

    with patch(
        "custom_components.candy.frontend.frontend.add_extra_js_url"
    ) as mock_add_js:
        await async_register_frontend(hass)
        await async_register_frontend(hass)

    assert hass.http.async_register_static_paths.await_count == 1
    configs = hass.http.async_register_static_paths.await_args.args[0]
    assert len(configs) == 1
    assert configs[0].url_path == versioned_url_base
    assert Path(configs[0].path) == FRONTEND_DIR

    mock_add_js.assert_called_once_with(hass, expected_url)
    assert hass.data[DATA_KEY_FRONTEND_REGISTERED] is True


async def test_frontend_filesystem_operations_run_in_executor(
    hass: HomeAssistant,
) -> None:
    """Frontend setup delegates filesystem operations to the HA executor."""
    hass.http = MagicMock()
    hass.http.async_register_static_paths = AsyncMock()
    hass.config.components.add("frontend")
    with (
        patch(
            "custom_components.candy.frontend.Path.is_dir",
            return_value=True,
        ) as mock_is_dir,
        patch(
            "custom_components.candy.frontend._read_manifest_version",
            return_value="1.9.0",
        ) as mock_read_version,
        patch.object(
            hass, "async_add_executor_job", wraps=hass.async_add_executor_job
        ) as mock_executor,
        patch(
            "custom_components.candy.frontend.frontend.add_extra_js_url"
        ) as mock_add_js,
    ):
        await async_register_frontend(hass)

    mock_is_dir.assert_called_once_with()
    mock_read_version.assert_called_once_with()
    mock_executor.assert_any_call(mock_is_dir)
    mock_executor.assert_any_call(mock_read_version)
    configs = hass.http.async_register_static_paths.await_args.args[0]
    assert configs[0].url_path == f"{URL_BASE}/1.9.0"
    mock_add_js.assert_called_once_with(hass, f"{URL_BASE}/1.9.0/candy-dashboard.js")


async def test_async_register_frontend_without_frontend_component(
    hass: HomeAssistant,
) -> None:
    """Registration should succeed cleanly when the frontend component is not loaded."""
    hass.http = MagicMock()
    hass.http.async_register_static_paths = AsyncMock()
    if "frontend" in hass.config.components:
        hass.config.components.remove("frontend")

    with patch(
        "custom_components.candy.frontend.frontend.add_extra_js_url"
    ) as mock_add_js:
        await async_register_frontend(hass)

    mock_add_js.assert_not_called()
    assert hass.data[DATA_KEY_FRONTEND_REGISTERED] is True


def test_frontend_js_files_and_translation_keys_valid() -> None:
    """All bundled JS files exist and reference real Candy entity translation keys."""
    expected_files = [
        "candy-dashboard.js",
        "editor.js",
        "i18n.js",
        "layouts.js",
        "presentation.js",
        "overview.js",
        "overview-config.js",
        "surface.js",
        "resolver.js",
    ]
    for filename in expected_files:
        file_path = FRONTEND_DIR / filename
        assert file_path.is_file(), f"Missing frontend file: {filename}"
        assert file_path.read_text(encoding="utf-8").strip(), f"Empty file: {filename}"

    strings = json.loads((CANDY_DIR / "strings.json").read_text(encoding="utf-8"))
    entity_strings = strings.get("entity", {})
    wash_option_keys = {entry[1] for entry in WASH_OPTIONS}

    # Collect all Python-defined _attr_translation_key / translation_key values as well
    python_keys: set[str] = set(wash_option_keys)
    for py_file in CANDY_DIR.glob("*.py"):
        content = py_file.read_text(encoding="utf-8")
        python_keys.update(
            re.findall(r'(?:_attr_)?translation_key\s*=\s*"([a-z0-9_]+)"', content)
        )
        python_keys.update(
            re.findall(r'"((?:wash|dishwasher)_maint_[a-z0-9_]+_reset)"', content)
        )

    referenced_keys: set[tuple[str, str]] = set()
    for js_name in ("layouts.js", "resolver.js"):
        js_text = (FRONTEND_DIR / js_name).read_text(encoding="utf-8")
        for domain, key in re.findall(
            r'"(sensor|binary_sensor|select|number|button|switch|light)\.([a-z0-9_]+)"',
            js_text,
        ):
            if (domain, key) == ("button", "press"):
                continue
            referenced_keys.add((domain, key))

    assert referenced_keys, "Expected JS layouts to reference Candy entity keys"
    for domain, key in sorted(referenced_keys):
        in_strings = key in entity_strings.get(domain, {})
        in_python = key in python_keys
        assert in_strings or in_python, (
            f"JS references unknown entity key {domain}.{key}"
        )


def test_frontend_layouts_section_placement_and_domains() -> None:
    """Verify critical domain accuracy and logical section placement in layouts.js."""
    layouts_js = (FRONTEND_DIR / "layouts.js").read_text(encoding="utf-8")

    # Program descriptions are available on the device page, not repeated in the daily layout.
    assert '"sensor.wash_program_description"' not in layouts_js
    assert '"select.wash_program_description"' not in layouts_js

    # wash_nfc_switch ("Special programs") alters wash_program_select, so it belongs in Controls
    controls_block = layouts_js.split("if (cfg.show_controls) {", 1)[1].split(
        "if (cfg.show_options) {", 1
    )[0]
    options_block = layouts_js.split("if (cfg.show_options) {", 1)[1].split(
        "if (cfg.show_maintenance) {", 1
    )[0]
    assert '"switch.wash_nfc_switch"' in controls_block
    assert '"switch.wash_nfc_switch"' not in options_block
    assert '"sensor.wash_estimated_duration"' in controls_block
    assert '"sensor.wash_cycle_capacity"' in controls_block

    # Wine cooler controls and maintenance are properly separated and headed
    wine_block = layouts_js.split("function buildWineCoolerSection", 1)[1].split(
        "export function buildCandySectionCards", 1
    )[0]
    assert "cfg.show_controls &&" in wine_block
    assert "cfg.show_options" not in wine_block
    assert '"section_controls"' in wine_block
    assert "pushMaintenanceSection" in wine_block


def test_frontend_compact_mode_configuration_and_i18n() -> None:
    """Verify compact mode is wired across editor, dashboard, layouts, and all translations."""
    editor_js = (FRONTEND_DIR / "editor.js").read_text(encoding="utf-8")
    dashboard_js = (FRONTEND_DIR / "candy-dashboard.js").read_text(encoding="utf-8")
    layouts_js = (FRONTEND_DIR / "layouts.js").read_text(encoding="utf-8")
    i18n_js = (FRONTEND_DIR / "i18n.js").read_text(encoding="utf-8")

    assert 'name: "compact"' in editor_js
    assert 'compact: "editor_compact"' in editor_js
    assert "COMPACT_HIDDEN_FIELDS" in editor_js

    assert dashboard_js.count("compact: false") == 2
    assert "this._config?.compact ? 2 : 4" in dashboard_js
    assert "getConfigForm" not in dashboard_js

    assert "compact: config?.compact === true" in layouts_js
    compact_block = layouts_js.split("function buildCompactSection", 1)[1]
    assert "section_options" not in compact_block
    assert "section_maintenance" not in compact_block
    assert "section_statistics" not in compact_block
    assert "_stop_button" not in compact_block

    assert len(re.findall(r"\beditor_compact\s*:", i18n_js)) == 8
