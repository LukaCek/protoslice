"""Opt-in CI smoke: produce a real 3MF and read it with both legacy parsers."""

import os
import shutil
import tempfile
from pathlib import Path

from engine import SliceRequest, SliceSettings, SlicingEngine
from versions.v0_1_1 import routes as v011
from versions.v0_1_3 import routes as v013


def main():
    v2 = Path("/v2")
    source = v2 / "tests" / "fixtures" / "models" / "cube_20mm.stl"
    with tempfile.TemporaryDirectory() as work:
        work = Path(work)
        engine = SlicingEngine(project_root=v2, work_root=work, timeout_seconds=240)
        result = engine.slice(SliceRequest(source=source, settings=SliceSettings(
            supports=False, auto_arrange=True, auto_orient=True, layer_height_mm=0.20,
        )))
        try:
            newer = v013.get_data_from_orcaslicer_output(str(result.output_3mf))
            legacy_dir = work / "temp"
            legacy_dir.mkdir()
            shutil.copyfile(result.output_3mf, legacy_dir / "output.3mf")
            cwd = Path.cwd()
            try:
                os.chdir(work)
                older = v011.get_data_from_orcaslicer_output()
            finally:
                os.chdir(cwd)
            assert older["used_g"] == newer["used_g"] > 0
            assert older["used_cm3"] == newer["used_cm3"] > 0
            assert abs(older["used_g"] - result.metrics.used_g) < 0.02
            print(f"Both legacy parsers read {older['used_g']} g from real OrcaSlicer output.")
        finally:
            engine.delete_job(result)


if __name__ == "__main__":
    main()
