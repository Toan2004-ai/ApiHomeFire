from pydantic import BaseModel
from typing import List, Dict, Any, Optional

class DetectionResult(BaseModel):
    id: str
    snapshot_path: str
    video_path: str
    boxes: List[Dict[str, Any]] = []
