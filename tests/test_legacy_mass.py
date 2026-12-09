import io
import zipfile
from pathlib import Path

import pytest

from app import app
from versions.orca_mass import read_filament_mass_g
from versions.v0_1_1 import routes as v011
from versions.v0_1_3 import routes as v013


@pytest.mark.parametrize(("footer", "expected"), [
    ("; filament used [g] = 3.75", 3.75),
    ("; filament used [g] = 0, 3.75, 1.25", 5.0),
    ("; filament used [g] = 3.75, 1.25\n; total filament used [g] = 5.00", 5.0),
    ("; total filament used [g] = 3.75\r\n", 3.75),
    ("; filament used [cm3] = 3.75", None),
    ("; filament used [g] = 0", None),
    ("; filament used [g] = 3.7.5", None),
    ("; filament used [g] = -4", None),
    ("; filament used [g] = NaN", None),
    ("; filament used [g] = 3.75\n; filament used [g] = 4", None),
    ("; total filament used [g] = missing\n; filament used [g] = 3.75", None),
])
def test_read_mass_only_from_grams(footer, expected):
    assert read_filament_mass_g(footer) == expected


@pytest.mark.parametrize("with_mass", [True, False])
@pytest.mark.parametrize("version", ["v0.1.1", "v0.1.3"])
def test_flask_response_preserves_legacy_fields(version, with_mass, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "temp").mkdir()
    result_file = tmp_path / "temp" / "output.3mf"
    gcode = (
        "; filament used [mm] = 123.00\n"
        "; filament used [cm3] = 3.00\n"
        "; max_z_height: 20.0\n"
        "; filament_type = PETG\n"
        "; default_print_profile = 0.20mm Standard\n"
        "; model printing time: 10m 00s; total estimated time: 12m 00s\n"
        "; estimated first layer printing time (normal mode) = 1m 00s\n"
    )
    if with_mass:
        gcode += "; filament used [g] = 3.75\n"
    with zipfile.ZipFile(result_file, "w") as archive:
        archive.writestr("Metadata/plate_1.gcode", gcode)
    if version == "v0.1.1":
        (tmp_path / "result.json").write_text('{"error_string":"Success."}')
        monkeypatch.setattr(v011, "run_orcaslicer", lambda *args: True)
        options = {}
    else:
        monkeypatch.setattr(v013, "cleanup_old_jobs", lambda **kwargs: None)
        monkeypatch.setattr(v013, "create_job_folder", lambda: ("test", Path(tmp_path)))
        monkeypatch.setattr(v013, "resolve_profile", lambda *args: ("process", "filament", None))
        monkeypatch.setattr(v013, "run_orcaslicer", lambda *args: {
            "success": True, "output_3mf_path": str(result_file),
            "warnings": {}, "orca_result": {}, "applied_overrides": {},
        })
        options = {"supports": "false"}
    with app.test_client() as client:
        response = client.post(f"/{version}/", data={
            "stlFile": (io.BytesIO(b"local test placeholder"), "fixture.stl"), **options,
        })
    assert response.status_code == 200
    data = response.get_json()
    metrics = data if version == "v0.1.1" else data["metadata"]
    assert metrics["used_cm3"] == 3.0
    assert metrics["total_time"] == 12.0
    if with_mass:
        assert metrics["used_g"] == 3.75
    else:
        assert "used_g" not in metrics
