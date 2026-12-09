"""Bounded download from the two Prototisk GCS user-file buckets."""
from time import monotonic
from urllib.parse import parse_qs, unquote, urlsplit

import requests

BUCKETS = {"prototisk-bucket", "prototisk-bucket-staging"}
SIGNED_FIELDS = {
    "X-Goog-Algorithm", "X-Goog-Credential", "X-Goog-Date",
    "X-Goog-Expires", "X-Goog-SignedHeaders", "X-Goog-Signature",
}


class StorageError(Exception):
    def __init__(self, code, message, status):
        super().__init__(message)
        self.code = code
        self.status = status


def validate_gcs_link(url):
    try:
        if len(url) > 8192 or any(ord(char) <= 32 or ord(char) == 127 for char in url):
            raise ValueError
        parts = urlsplit(url)
        path = unquote(parts.path, errors="strict").split("/")
        query = parse_qs(parts.query, max_num_fields=16, keep_blank_values=True)
        if (
            parts.scheme != "https" or parts.netloc != "storage.googleapis.com" or parts.fragment
            or len(path) < 4 or path[0] or path[1] not in BUCKETS or path[2] != "user_files"
            or any(not part or part in {".", ".."} or "\\" in part or
                   any(ord(char) < 32 or ord(char) == 127 for char in part) for part in path[3:])
            or not path[-1].lower().endswith(".stl")
            or not SIGNED_FIELDS <= query.keys()
            or any(len(query[key]) != 1 or not query[key][0] for key in SIGNED_FIELDS)
            or query["X-Goog-Algorithm"][0] not in {"GOOG4-RSA-SHA256", "GOOG4-HMAC-SHA256"}
        ):
            raise ValueError
    except (ValueError, UnicodeError):
        raise StorageError("invalid_gcs_link", "Use a signed Prototisk GCS STL link", 400) from None


def write_bounded(chunks, target, max_bytes, deadline=None):
    size = 0
    with target.open("wb") as stream:
        for chunk in chunks:
            if deadline is not None and monotonic() > deadline:
                raise StorageError("gcs_timeout", "GCS download timed out", 504)
            size += len(chunk)
            if size > max_bytes:
                raise StorageError("input_too_large", "STL exceeds 16 MiB", 413)
            stream.write(chunk)
    if not size:
        raise StorageError("invalid_input", "STL is empty", 400)


def download_gcs_stl(url, target, max_bytes):
    validate_gcs_link(url)
    deadline = monotonic() + 30
    try:
        with requests.get(
            url, stream=True, allow_redirects=False, timeout=(3, 10),
            headers={"Accept-Encoding": "identity"},
        ) as response:
            if response.status_code != 200:
                raise StorageError("gcs_download_failed", "Could not read the signed GCS object", 502)
            length = response.headers.get("Content-Length")
            if length and length.isdecimal() and int(length) > max_bytes:
                raise StorageError("input_too_large", "STL exceeds 16 MiB", 413)
            write_bounded(response.iter_content(64 * 1024), target, max_bytes, deadline)
    except requests.Timeout:
        raise StorageError("gcs_timeout", "GCS download timed out", 504) from None
    except requests.RequestException:
        raise StorageError("gcs_download_failed", "Could not read the signed GCS object", 502) from None
