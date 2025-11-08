from ultralytics import YOLO
from typing import Optional
from pathlib import Path

_model: Optional[YOLO] = None

def load_model(model_path: str) -> YOLO:
    global _model
    if _model is None:
        _model = YOLO(model_path)
    return _model

def get_model() -> YOLO:
    if _model is None:
        raise RuntimeError("YOLO model has not been loaded. Call load_model() on startup.")
    return _model
