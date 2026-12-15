"""Regression checks for local gallery navigation and source caching."""

from collections.abc import Iterator
from http.server import ThreadingHTTPServer
from threading import Thread
from unittest.mock import call, patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest

from scripts.preview_appliances import GalleryHandler


@pytest.fixture
def gallery_url() -> Iterator[str]:
    """Serve the real preview handler on an unused local port."""
    with ThreadingHTTPServer(("127.0.0.1", 0), GalleryHandler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
            thread.join()


def test_gallery_routes_bootstrap_after_refresh(gallery_url: str) -> None:
    """The root and URL selected by the frontend both load the gallery."""
    with patch(
        "scripts.preview_appliances.fetch_demo",
        return_value=(b"<html><body></body></html>", "text/html"),
    ) as fetch:
        for path in ["/", "/lovelace/0"]:
            with urlopen(gallery_url + path, timeout=5) as response:
                assert response.status == 200
                assert b"/tests/appliance-gallery.js" in response.read()
        assert fetch.call_args_list == [call("/"), call("/")]


def test_local_source_ignores_conditional_cache_requests(gallery_url: str) -> None:
    """Reloading always returns current card source, even with a cached copy."""
    request = Request(
        gallery_url + "/custom_components/candy/frontend/surface.js",
        headers={"If-Modified-Since": "Fri, 31 Dec 9999 23:59:59 GMT"},
    )
    with urlopen(request, timeout=5) as response:
        assert response.status == 200
        assert response.headers["Cache-Control"] == "no-store"
        assert b"CandySurfaceCard" in response.read()


def test_unrelated_files_are_rejected(gallery_url: str) -> None:
    """Serving SPA routes does not expose unrelated repository files."""
    with pytest.raises(HTTPError) as error:
        urlopen(gallery_url + "/pyproject.toml", timeout=5)
    assert error.value.code == 404
    error.value.close()
