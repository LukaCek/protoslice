"""Verify the new endpoint invokes real OrcaSlicer on the legacy regression case."""
import io
import os
from pathlib import Path

import pytest

from app import app
from engine import SlicingEngine
from versions.v2 import routes

if os.environ.get("ORCA_LIVE") != "1":
    pytest.skip("Requires real OrcaSlicer (ORCA_LIVE=1)", allow_module_level=True)

CUBE = Path(__file__).resolve().parents[1] / "fixtures" / "models" / "cube_20mm.stl"


def test_v2_slices_real_petg_cube_at_008(monkeypatch):
    from zipfile import ZipFile
    import re

    class InspectingEngine(SlicingEngine):
        def slice(self, request):
            result = super().slice(request)
            with ZipFile(result.output_3mf) as project:
                gcode = project.read("Metadata/plate_1.gcode").decode()
            assert re.search(r"(?m)^; filament_type = PETG\s*$", gcode)
            assert re.search(r"(?m)^; layer_height = 0\.08\s*$", gcode)
            assert re.search(r"(?m)^; (?:total )?filament used \[g\] = [1-9]", gcode)
            return result

    monkeypatch.setattr(routes, "SlicingEngine", InspectingEngine)
    with app.test_client() as client:
        response = client.post("/v2/", data={
            "stlFile": (io.BytesIO(CUBE.read_bytes()), "cube.stl"),
            "quality": "extra_fine_008",
            "material": "bambu_petg_basic",
        })
    assert response.status_code == 200, response.json
    result = response.json
    assert result["profiles"]["quality"] == "extra_fine_008"
    assert result["metrics"]["used_g"] > 0
    assert result["metrics"]["total_time_min"] > 0


def test_v2_console_posts_to_real_slicing_endpoint():
    with app.test_client() as client:
        form = client.get("/v2/")
        assert 'action="/v2/"' in form.text
        response = client.post("/v2/", data={
            "stlFile": (io.BytesIO(CUBE.read_bytes()), "cube.stl"),
            "quality": "extra_fine_008",
        })
    assert response.status_code == 200
    assert response.json["metrics"]["used_g"] == pytest.approx(3.7)
    assert response.json["metrics"]["total_time_min"] == pytest.approx(58.0833)


def test_v2_slices_gcs_body_with_real_orca(monkeypatch):
    from versions.v2 import storage

    class TestStorageResponse:
        status_code = 200
        headers = {}

        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

        def iter_content(self, chunk_size):
            with CUBE.open("rb") as model:
                while chunk := model.read(chunk_size):
                    yield chunk

    link = (
        "https://storage.googleapis.com/prototisk-bucket/user_files/cube.stl?"
        "X-Goog-Algorithm=GOOG4-RSA-SHA256&X-Goog-Credential=test"
        "&X-Goog-Date=20261209T170000Z&X-Goog-Expires=300"
        "&X-Goog-SignedHeaders=host&X-Goog-Signature=fake"
    )

    def gcs_response(url, **options):
        assert url == link and options["allow_redirects"] is False
        return TestStorageResponse()

    monkeypatch.setattr(storage.requests, "get", gcs_response)
    response = app.test_client().post("/v2/", data={
        "gcsLink": link,
        "quality": "extra_fine_008",
        "material": "bambu_petg_basic",
    })
    assert response.status_code == 200, response.json
    assert response.json["metrics"]["used_g"] == pytest.approx(3.7)
    assert response.json["metrics"]["mass_source"] == "orca_gcode"
