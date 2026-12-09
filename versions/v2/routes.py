"""Small synchronous HTTP interface for the reusable v2 engine."""
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory

from flask import Blueprint, current_app, render_template, request
from werkzeug.exceptions import BadRequest, RequestEntityTooLarge

from engine import SliceRequest, SlicingEngine, SlicingError
from engine.profiles import FILAMENTS, PROCESSES

app = Blueprint("protoslice_v2", __name__)
MAX_STL_BYTES = 16 * 1024 * 1024


def error(code, message, status):
    return {"success": False, "error": {"code": code, "message": message}}, status


@app.post("/slice")
def slice_stl():
    # Bound the entire request as well as the actual file; never follow a URL.
    request.max_content_length = MAX_STL_BYTES + 128 * 1024
    request.max_form_memory_size = 128 * 1024
    request.max_form_parts = 8
    try:
        if request.mimetype != "multipart/form-data":
            return error("invalid_request", "Expected multipart/form-data", 400)
        form = request.form
        files = request.files
        if set(form) - {"quality", "material"} or set(files) - {"stlFile"}:
            return error("invalid_request", "Use stlFile, quality and material only", 400)
        if any(len(form.getlist(key)) != 1 for key in form) or len(files.getlist("stlFile")) > 1:
            return error("invalid_request", "Fields must not be repeated", 400)
        upload = files.get("stlFile")
        if not upload or not upload.filename.lower().endswith(".stl"):
            return error("invalid_input", "Upload one STL file as stlFile", 400)
        quality = form.get("quality", "standard_020")
        material = form.get("material", "bambu_petg_basic")
        if quality not in PROCESSES or material not in FILAMENTS:
            return error("unknown_profile", "Unsupported quality or material", 400)

        with TemporaryDirectory(prefix="protoslice-upload-") as directory:
            workspace = Path(directory)
            model = workspace / "model.stl"
            size = 0
            with model.open("wb") as target:
                while chunk := upload.stream.read(64 * 1024):
                    size += len(chunk)
                    if size > MAX_STL_BYTES:
                        return error("input_too_large", "STL exceeds 16 MiB", 413)
                    target.write(chunk)
            if not size:
                return error("invalid_input", "STL is empty", 400)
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
    except SlicingError as exc:
        if exc.code in {"invalid_input", "unknown_profile", "invalid_settings"}:
            return error(exc.code, str(exc), 400)
        if exc.code == "orca_timeout":
            return error(exc.code, "Slicing timed out", 504)
        current_app.logger.warning("ProtoSlice v2 engine failed (%s)", exc.code)
        return error("slicing_failed", "Could not slice this STL", 422)


@app.route("/", methods=["GET", "POST"])
def home():
    result = None
    message = None
    status = 200
    selected = "standard_020"
    if request.method == "POST":
        response = current_app.make_response(slice_stl())
        status = response.status_code
        payload = response.get_json()
        if status == 200:
            result = payload["metrics"]
            selected = payload["profiles"]["quality"]
        else:
            code = payload["error"]["code"]
            message = {
                "invalid_input": "Izberi veljavno STL datoteko.",
                "input_too_large": "Datoteka je prevelika. Največja velikost je 16 MiB.",
                "unknown_profile": "Ta kakovost ni podprta. Izberi jo s seznama.",
                "orca_timeout": "Rezanje je trajalo predolgo. Poskusi z manjšim modelom.",
            }.get(code, "Modela ni bilo mogoče razrezati. Preveri datoteko in poskusi znova.")
    return render_template(
        "protoslice_v2.html", profiles=PROCESSES, selected=selected, result=result, message=message
    ), status
