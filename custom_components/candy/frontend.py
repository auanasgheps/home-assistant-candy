"""Frontend static asset registration for the Candy integration."""

from __future__ import annotations

import json
import logging
from pathlib import Path

from homeassistant.components import frontend
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

URL_BASE = "/candy_assets"
ENTRYPOINT_FILENAME = "candy-dashboard.js"
DATA_KEY_FRONTEND_REGISTERED = f"{DOMAIN}_frontend_registered"


def _read_manifest_version() -> str:
    """Return the integration version from manifest.json for cache-busting."""
    manifest_path = Path(__file__).parent / "manifest.json"
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    version = data.get("version")
    if not isinstance(version, str) or not version:
        raise ValueError(f"Invalid or missing 'version' in {manifest_path}")
    return version


async def async_register_frontend(hass: HomeAssistant) -> None:
    """Serve bundled dashboard JS assets and inject the entrypoint once per HA instance."""
    if hass.data.get(DATA_KEY_FRONTEND_REGISTERED):
        return

    frontend_dir = Path(__file__).parent / "frontend"
    if not await hass.async_add_executor_job(frontend_dir.is_dir):
        _LOGGER.warning("Candy frontend directory not found at %s", frontend_dir)
        return

    version = await hass.async_add_executor_job(_read_manifest_version)
    versioned_url_base = f"{URL_BASE}/{version}"
    if hass.http is not None:
        await hass.http.async_register_static_paths(
            [
                StaticPathConfig(
                    versioned_url_base, str(frontend_dir), cache_headers=True
                )
            ]
        )

    js_url = f"{versioned_url_base}/{ENTRYPOINT_FILENAME}"
    if "frontend" in hass.config.components:
        try:
            frontend.add_extra_js_url(hass, js_url)
        except KeyError:
            _LOGGER.debug(
                "Frontend extra module registry not initialized; skipping add_extra_js_url"
            )

    hass.data[DATA_KEY_FRONTEND_REGISTERED] = True
