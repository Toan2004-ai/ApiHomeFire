from fastapi import APIRouter
from fastapi.responses import JSONResponse
from pathlib import Path
from typing import List, Dict, Any
import json
from ..core.config import settings

router = APIRouter(prefix="/logs", tags=["logs"])

@router.get("", response_model=List[Dict[str, Any]])
async def list_logs():
    log_path = Path(settings.EMAIL_LOG_FILE)
    if not log_path.exists():
        return []
    try:
        logs = json.loads(log_path.read_text(encoding="utf-8"))
        if not isinstance(logs, list):
            return JSONResponse({"error": "File log không đúng định dạng"}, status_code=500)
        return logs
    except json.JSONDecodeError:
        return JSONResponse({"error": "Không đọc được file log"}, status_code=500)