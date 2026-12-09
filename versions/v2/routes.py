"""Small synchronous HTTP interface for the reusable v2 engine."""
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory

from flask import Blueprint, current_app, render_template, request
from werkzeug.exceptions import BadRequest, RequestEntityTooLarge

from engine import SliceRequest, SlicingEngine, SlicingError
from engine.profiles import FILAMENTS, PROCESSES
from .storage import StorageError, download_gcs_stl, write_bounded

app = Blueprint("protoslice_v2", __name__)
MAX_STL_BYTES = 16 * 1024 * 1024


def error(code, message, status):
    return {"success": False, "error": {"code": code, "message": message}}, status


@app.post("/slice")
def slice_stl():
    # Bound the entire request as well as the actual model.
    request.max_content_length = MAX_STL_BYTES + 128 * 1024
    request.max_form_memory_size = 128 * 1024
    request.max_form_parts = 8
    try:
        if request.mimetype not in {"multipart/form-data", "application/x-www-form-urlencoded"}:
            return error("invalid_request", "Expected multipart or URL-encoded form data", 400)
        form = request.form
        files = request.files
        if set(form) - {"quality", "material", "gcsLink"} or set(files) - {"stlFile"}:
            return error("invalid_request", "Use stlFile or gcsLink, plus quality and material", 400)
        if any(len(form.getlist(key)) != 1 for key in form) or len(files.getlist("stlFile")) > 1:
            return error("invalid_request", "Fields must not be repeated", 400)
        upload = files.get("stlFile")
        link = form.get("gcsLink", "")
        if upload and link:
            return error("invalid_input", "Send one STL file or one gcsLink, not both", 400)
        if upload and not upload.filename.lower().endswith(".stl"):
            return error("invalid_input", "stlFile must be an STL file", 400)
        if not upload and not link:
            return error("invalid_input", "Provide stlFile or gcsLink", 400)
        quality = form.get("quality", "standard_020")
        material = form.get("material", "bambu_petg_basic")
        if quality not in PROCESSES or material not in FILAMENTS:
            return error("unknown_profile", "Unsupported quality or material", 400)

        with TemporaryDirectory(prefix="protoslice-upload-") as directory:
            workspace = Path(directory)
            model = workspace / "model.stl"
            if link:
                download_gcs_stl(link, model, MAX_STL_BYTES)
            else:
                write_bounded(iter(lambda: upload.stream.read(64 * 1024), b""), model, MAX_STL_BYTES)
            result = SlicingEngine(work_root=workspace).slice(
                SliceRequest(source=model, process_id=quality, filament_id=material)
            )
            return {
                "success": True,
                "profiles": {"printer": result.printer_id, "quality": result.process_id,
                             "material": result.filament_id},
                "metrics": asdict(result.metrics),
            }
    except RequestEntityTooLarge:
        return error("input_too_large", "Upload exceeds the request limit", 413)
    except BadRequest:
        return error("invalid_request", "Malformed multipart request", 400)
    except StorageError as exc:
        return error(exc.code, str(exc), exc.status)
    except SlicingError as exc:
        if exc.code in {"invalid_input", "unknown_profile", "invalid_settings"}:
            return error(exc.code, str(exc), 400)
        if exc.code == "orca_timeout":
            return error(exc.code, "Slicing timed out", 504)
        current_app.logger.warning("ProtoSlice v2 engine failed (%s)", exc.code)
        return error("slicing_failed", "Could not slice this STL", 422)


@app.route("/", methods=["GET", "POST"], strict_slashes=False)
def home():
    if request.method == "POST":
        return slice_stl()
    return render_template("protoslice_v2.html", profiles=PROCESSES)
