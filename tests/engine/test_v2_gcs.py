import io
from types import SimpleNamespace

import pytest
import requests

from app import app
from engine.models import SliceMetrics
from versions.v2 import routes, storage

# Deliberately fake V4 signing values. Tests never request a real object.
QUERY = ("X-Goog-Algorithm=GOOG4-RSA-SHA256&X-Goog-Credential=test"
         "&X-Goog-Date=20261209T170000Z&X-Goog-Expires=300"
         "&X-Goog-SignedHeaders=host&X-Goog-Signature=fake")
URL = "https://storage.googleapis.com/prototisk-bucket/user_files/cube.stl?" + QUERY


class GCSResponse:
    def __init__(self, chunks, code=200, headers=None):
        self.chunks, self.status_code, self.headers = chunks, code, headers or {}

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass

    def iter_content(self, chunk_size):
        yield from self.chunks


@pytest.mark.parametrize("path", ["/v2/", "/v2", "/v2/slice"])
def test_signed_gcs_link_works_as_legacy_form_post(path, monkeypatch):
    def get(url, **options):
        assert url == URL
        assert options["stream"] is True
        assert options["allow_redirects"] is False
        return GCSResponse([b"solid ", b"test"])

    class Engine:
        def __init__(self, work_root):
            self.work_root = work_root

        def slice(self, request):
            assert request.source.parent == self.work_root
            assert request.source.read_bytes() == b"solid test"
            assert request.process_id == "extra_fine_008"
            return SimpleNamespace(
                printer_id=request.printer_id, process_id=request.process_id,
                filament_id=request.filament_id,
                metrics=SliceMetrics(3.7, 2.96, None, 58.08, None, None, None, "orca_gcode"),
            )

    monkeypatch.setattr(storage.requests, "get", get)
    monkeypatch.setattr(routes, "SlicingEngine", Engine)
    result = app.test_client().post(path, data={"gcsLink": URL, "quality": "extra_fine_008"})
    assert result.status_code == 200
    assert result.json["metrics"]["used_g"] == 3.7


@pytest.mark.parametrize("link", [
    "https://example.com/cube.stl",
    URL.replace("https://", "http://"),
    URL.replace("storage.googleapis.com", "storage.googleapis.com.example.com"),
    URL.replace("storage.googleapis.com", "user@storage.googleapis.com"),
    URL.replace("storage.googleapis.com", "storage.googleapis.com:443"),
    URL.replace("prototisk-bucket", "other-bucket"),
    URL.replace("user_files/", "other/"),
    URL.replace("cube.stl", "%2e%2e/cube.stl"),
    URL.split("?")[0],
])
def test_unapproved_links_never_download(link, monkeypatch):
    def fail(*_, **__):
        pytest.fail("Rejected URL reached HTTP client")

    monkeypatch.setattr(storage.requests, "get", fail)
    result = app.test_client().post("/v2/", data={"gcsLink": link})
    assert result.status_code == 400
    assert result.json["error"]["code"] == "invalid_gcs_link"
    assert link not in result.text


@pytest.mark.parametrize(("response", "status", "code"), [
    (GCSResponse([], code=302, headers={"Location": "https://example.com/cube.stl"}), 502, "gcs_download_failed"),
    (GCSResponse([], code=403), 502, "gcs_download_failed"),
    (GCSResponse([], headers={"Content-Length": "9"}), 413, "input_too_large"),
    (GCSResponse([b"1234", b"56789"]), 413, "input_too_large"),
    (GCSResponse([]), 400, "invalid_input"),
])
def test_gcs_download_errors(response, status, code, monkeypatch):
    monkeypatch.setattr(routes, "MAX_STL_BYTES", 8)
    monkeypatch.setattr(storage.requests, "get", lambda *_, **__: response)
    result = app.test_client().post("/v2/", data={"gcsLink": URL})
    assert result.status_code == status
    assert result.json["error"]["code"] == code
    assert "Signature" not in result.text


def test_download_timeout_and_conflicting_sources(monkeypatch):
    def timeout(*_, **__):
        raise requests.Timeout(URL)

    monkeypatch.setattr(storage.requests, "get", timeout)
    client = app.test_client()
    result = client.post("/v2/", data={"gcsLink": URL})
    assert result.status_code == 504
    assert "Signature" not in result.text
    result = client.post("/v2/", data={
        "gcsLink": URL, "stlFile": (io.BytesIO(b"local STL"), "cube.stl"),
    })
    assert result.status_code == 400
    assert result.json["error"]["code"] == "invalid_input"
