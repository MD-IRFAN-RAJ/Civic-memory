from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile


UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
MAX_UPLOAD_BYTES = 25 * 1024 * 1024
WRITE_CHUNK_SIZE = 1024 * 1024


def save_local_upload(file: UploadFile) -> tuple[str, Path]:
    suffix = Path(file.filename or "document").suffix or ".pdf"
    record_id = uuid4().hex
    destination = UPLOAD_DIR / f"{record_id}{suffix}"

    written = 0
    with destination.open("wb") as buffer:
        while True:
            chunk = file.file.read(WRITE_CHUNK_SIZE)
            if not chunk:
                break
            written += len(chunk)
            if written > MAX_UPLOAD_BYTES:
                destination.unlink(missing_ok=True)
                raise ValueError("File exceeds upload size limit")
            buffer.write(chunk)

    return record_id, destination
