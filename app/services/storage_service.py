import os
from uuid import uuid4
from pathlib import Path
from typing import Tuple

def ensure_dirs(*paths: str) -> None:
    for p in paths:
        Path(p).mkdir(parents=True, exist_ok=True)

def unique_video_path(base_dir: str, suffix: str = ".mp4") -> str:
    Path(base_dir).mkdir(parents=True, exist_ok=True)
    return str(Path(base_dir) / f"{uuid4()}_stream_capture{suffix}")

def save_upload_to_disk(upload, dest_path: str) -> None:
    with open(dest_path, "wb") as f:
        for chunk in iter(lambda: upload.file.read(8192), b""):
            f.write(chunk)
