from fastapi import FastAPI
from .core.config import settings
from .services.yolo_service import load_model
from .api.detection import router as detection_router
from .api.logs import router as logs_router
from .api.stream import router as stream_router
app = FastAPI(
    title=settings.PROJECT_NAME,
    version="0.1.0",
    description="🔥 Fire Detection API using YOLO"
)

@app.on_event("startup")
async def startup_event():
    load_model(settings.MODEL_PATH)

app.include_router(detection_router)
app.include_router(stream_router)
app.include_router(logs_router)

@app.get("/health")
async def health():
    return {"status": "ok"}