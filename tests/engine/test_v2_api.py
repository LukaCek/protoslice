import io

from app import app
from engine import SlicingError
from versions.v2 import routes


def test_v2_validates_input_before_slicing(monkeypatch):
    def fail(**_):
        raise AssertionError("Invalid request invoked engine")
    monkeypatch.setattr(routes, "SlicingEngine", fail)
    with app.test_client() as client:
        for form in (
            {},
            {"gcsLink": "https://example.com/model.stl"},
            {"stlFile": (io.BytesIO(b""), "cube.stl")},
            {"stlFile": (io.BytesIO(b"test"), "cube.3mf")},
            {"stlFile": (io.BytesIO(b"test"), "cube.stl"), "quality": "unknown"},
            {"stlFile": (io.BytesIO(b"test"), "cube.stl"), "material": "pla"},
        ):
            response = client.post("/v2/slice", data=form, content_type="multipart/form-data")
            assert response.status_code == 400
            assert not response.json["success"]


def test_v2_limits_uploaded_file(monkeypatch):
    monkeypatch.setattr(routes, "MAX_STL_BYTES", 8)
    with app.test_client() as client:
        response = client.post("/v2/slice", data={"stlFile": (io.BytesIO(b"x" * 9), "cube.stl")})
    assert response.status_code == 413
    assert response.json["error"]["code"] == "input_too_large"


def test_v2_error_does_not_expose_diagnostics(monkeypatch):
    class Engine:
        def __init__(self, work_root):
            self.work_root = work_root

        def slice(self, request):
            assert request.source.read_bytes() == b"local fixture"
            assert request.process_id == "extra_fine_008"
            raise SlicingError("orca_failed", "Internal path", diagnostics="not for the client")

    monkeypatch.setattr(routes, "SlicingEngine", Engine)
    with app.test_client() as client:
        response = client.post("/v2/slice", data={
            "stlFile": (io.BytesIO(b"local fixture"), "../../cube.stl"),
            "quality": "extra_fine_008",
        })
    assert response.status_code == 422
    assert "Internal path" not in response.text
    assert "not for the client" not in response.text
