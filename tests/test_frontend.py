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
    expected_url = f"{URL_BASE}/candy-dashboard.js?v={manifest['version']}"

    with patch(
        "custom_components.candy.frontend.frontend.add_extra_js_url"
    ) as mock_add_js:
        await async_register_frontend(hass)
        await async_register_frontend(hass)

    assert hass.http.async_register_static_paths.await_count == 1
    configs = hass.http.async_register_static_paths.await_args.args[0]
    assert len(configs) == 1
    assert configs[0].url_path == URL_BASE
    assert Path(configs[0].path) == FRONTEND_DIR

    mock_add_js.assert_called_once_with(hass, expected_url)
    assert hass.data[DATA_KEY_FRONTEND_REGISTERED] is True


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
