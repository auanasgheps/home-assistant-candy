"""Serve current Candy cards with simulated states and native HA controls.

Run python scripts/preview_appliances.py and open the printed local URL.
The Home Assistant demo supplies frontend assets; no packages are installed.
"""

from __future__ import annotations

import argparse
import ast
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
from pathlib import Path
import re
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent.parent
COMPONENT = ROOT / "custom_components" / "candy"
DEMO = "https://demo.home-assistant.io"
LOGGER = logging.getLogger(__name__)


def build_fixtures() -> dict:
    """Read state labels and entity keys directly from the current source."""
    tree = ast.parse((COMPONENT / "client" / "model.py").read_text(encoding="utf-8"))
    enums = {}
    for node in tree.body:
        if not isinstance(node, ast.ClassDef) or node.name not in {
            "MachineState",
            "WashProgramState",
            "DryerProgramState",
            "DishwasherProgramPhase",
            "OvenState",
            "WineCoolerState",
        }:
            continue
        enums[node.name] = [
            ast.literal_eval(item.value)[1]
            for item in node.body
            if isinstance(item, ast.Assign) and isinstance(item.value, ast.Tuple)
        ]
    layouts = (COMPONENT / "frontend" / "layouts.js").read_text(encoding="utf-8")
    keys = sorted(
        set(
            re.findall(
                r'"((?:sensor|binary_sensor|select|number|button|switch|light)\.[a-z0-9_]+)"',
                layouts,
            )
        )
    )
    strings = json.loads((COMPONENT / "strings.json").read_text(encoding="utf-8"))
    return {"enums": enums, "keys": keys, "entityStrings": strings["entity"]}


def fetch_demo(path: str) -> tuple[bytes, str]:
    """Fetch public frontend assets, retrying only transient failures."""
    request = Request(DEMO + path, headers={"User-Agent": "Mozilla/5.0"})
    for attempt in range(3):
        try:
            with urlopen(request, timeout=25) as response:
                return response.read(), response.headers.get_content_type()
        except (URLError, TimeoutError) as error:
            if isinstance(error, HTTPError) and error.code not in {
                429,
                500,
                502,
                503,
                504,
            }:
                raise
            if attempt == 2:
                raise
            LOGGER.warning("Could not fetch %s: %s; retrying", request.full_url, error)
            time.sleep(attempt + 1)
    raise RuntimeError(f"Failed to fetch frontend asset {path}")


class GalleryHandler(SimpleHTTPRequestHandler):
    """Expose only preview files and public Home Assistant demo assets."""

    def do_GET(self) -> None:
        """Serve the gallery, source-derived fixtures, or a frontend asset."""
        path = urlsplit(self.path).path
        gallery_page = path in {"/", "/lovelace"} or path.startswith("/lovelace/")
        if path == "/fixtures.json":
            self.send_content(json.dumps(build_fixtures()).encode(), "application/json")
            return
        if (
            gallery_page
            or path.startswith(("/frontend_latest/", "/frontend_es5/", "/static/"))
            or path == "/manifest.json"
        ):
            try:
                body, content_type = fetch_demo("/" if gallery_page else path)
            except (URLError, TimeoutError) as error:
                LOGGER.error(
                    "Home Assistant demo request failed for %s: %s", path, error
                )
                self.send_error(502, f"Home Assistant frontend could not load: {error}")
                return
            if gallery_page:
                body = body.replace(
                    b"</body>",
                    b'<script type="module" src="/tests/appliance-gallery.js"></script></body>',
                )
            self.send_content(body, content_type)
            return
        allowed = {
            "/tests/appliance-gallery.html",
            "/tests/appliance-gallery.js",
            "/tests/appliance-gallery.test.js",
            "/tests/frontend-card.html",
        }
        allowed.update(
            f"/custom_components/candy/frontend/{item.name}"
            for item in (COMPONENT / "frontend").glob("*.js")
        )
        if path not in allowed:
            self.send_error(404, "This file is not part of the appliance preview")
            return
        self.send_content((ROOT / path.lstrip("/")).read_bytes(), self.guess_type(path))

    def send_content(self, body: bytes, content_type: str) -> None:
        """Return a UTF-8 asset without caching local card changes."""
        self.send_response(200)
        self.send_header("Content-Type", content_type + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)


def main() -> None:
    """Start a local-only preview server."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8124)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    handler = partial(GalleryHandler, directory=str(ROOT))
    with ThreadingHTTPServer(("127.0.0.1", args.port), handler) as server:
        LOGGER.info("Candy appliance gallery: http://127.0.0.1:%s/", server.server_port)
        server.serve_forever()


if __name__ == "__main__":
    main()
