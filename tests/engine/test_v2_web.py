import io

from app import app
from engine.profiles import PROCESSES
from versions.v2 import routes


def test_home_opens_v2_form_and_legacy_form_still_loads():
    with app.test_client() as client:
        response = client.get("/", follow_redirects=True)
        assert response.status_code == 200
        assert response.request.path == "/v2/"
        assert "ProtoSlice V2" in response.text
        assert 'name="stlFile"' in response.text
        assert all(f'value="{quality}"' in response.text for quality in PROCESSES)
        assert 'value="standard_020" selected' in response.text
        assert client.get("/v0.1.3/").status_code == 200


def test_browser_form_renders_results_and_errors(monkeypatch):
    def slice_stl():
        return {"success": True, "profiles": {"quality": "extra_fine_008"},
                "metrics": {"used_g": 3.7, "total_time_min": 58.0833}}
    monkeypatch.setattr(routes, "slice_stl", slice_stl)
    with app.test_client() as client:
        result = client.post("/v2/", data={
            "stlFile": (io.BytesIO(b"local test"), "cube.stl"), "quality": "extra_fine_008",
        })
        assert result.status_code == 200
        assert "3,70 g" in result.text
        assert "58,1 min" in result.text
        assert 'value="extra_fine_008" selected' in result.text
        monkeypatch.undo()
        error = client.post("/v2/", data={}, content_type="multipart/form-data")
        assert error.status_code == 400
        assert "Izberi veljavno STL datoteko." in error.text
