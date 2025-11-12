from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from .core.config import settings
from .services.yolo_service import load_model
from .api.detection import router as detection_router
from .api.logs import router as logs_router
from .api.stream import router as stream_router
import os


# === Khởi tạo app ===
app = FastAPI(
    title=settings.PROJECT_NAME,
    version="0.1.0",
    description="🔥 Fire Detection API using YOLO"
)

# === Cấu hình đường dẫn tương đối ===
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Thư mục chứa static và templates
STATIC_DIR = os.path.join(BASE_DIR, "static")
TEMPLATES_DIR = os.path.join(BASE_DIR, "templates")

# === Mount static files ===
if not os.path.exists(STATIC_DIR):
    os.makedirs(STATIC_DIR, exist_ok=True)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

# === Jinja2 templates ===
templates = Jinja2Templates(directory=TEMPLATES_DIR)


# === Load model YOLO khi startup ===
@app.on_event("startup")
async def startup_event():
    load_model(settings.MODEL_PATH)
    print("✅ YOLO model loaded successfully.")


# === Include các router con ===
app.include_router(detection_router)
app.include_router(stream_router)
app.include_router(logs_router)


# === Trang chủ Dashboard ===
@app.get("/stream", response_class=HTMLResponse)
async def show_dashboard(request: Request):
    return templates.TemplateResponse("dashboard.html", {"request": request})

@app.get("/upload", response_class=HTMLResponse)
async def show_upload(request: Request):
    return templates.TemplateResponse("upload.html", {"request": request})

# === Endpoint kiểm tra sức khỏe server ===
@app.get("/health")
async def health():
    return {"status": "ok"}