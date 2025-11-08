from fastapi import APIRouter, UploadFile, File
from fastapi.responses import JSONResponse
from uuid import uuid4
from pathlib import Path
from datetime import datetime, timedelta
import os, shutil, cv2, asyncio

from .schemas import DetectionResult
from ..core.config import settings
from ..services.yolo_service import get_model
from ..services.storage_service import ensure_dirs, save_upload_to_disk
from ..services.email_service import send_email_alert  # nếu có

router = APIRouter(prefix="/detect", tags=["detection"])

@router.post("/upload", response_model=DetectionResult)
async def detect_from_upload(file: UploadFile = File(...)):
    ensure_dirs(settings.RESULTS_DIR, settings.UPLOADS_DIR)
    file_id = uuid4().hex
    upload_dest = Path(settings.UPLOADS_DIR) / f"{file_id}_{file.filename}"
    save_upload_to_disk(file, str(upload_dest))

    cap = cv2.VideoCapture(str(upload_dest))
    ok, frame = cap.read()
    cap.release()

    if not ok or frame is None:
        return JSONResponse({"error": "Không đọc được video"}, status_code=400)

    model = get_model()
    results = model.predict(source=frame, imgsz=640, verbose=False)

    snapshot_path = Path(settings.RESULTS_DIR) / f"snapshot_{uuid4().hex}.jpg"
    cv2.imwrite(str(snapshot_path), results[0].plot())

    boxes = []
    if hasattr(results[0], 'boxes') and results[0].boxes is not None:
        for b in results[0].boxes:
            try:
                cls_id = int(b.cls.item())
                conf = float(b.conf.item())
                boxes.append({"class_id": cls_id, "conf": conf})
            except Exception:
                continue

    return DetectionResult(
        id=file_id,
        snapshot_path=str(snapshot_path),
        video_path=str(upload_dest),
        boxes=boxes
    )

@router.post("", response_class=JSONResponse)
async def detect_video(file: UploadFile = File(...)):
    model = get_model()
    file_id = uuid4().hex
    input_path = os.path.join(settings.UPLOADS_DIR, f"{file_id}_{file.filename}")
    ensure_dirs(settings.RESULTS_DIR, settings.UPLOADS_DIR)

    with open(input_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    results = model.predict(source=input_path, conf=0.25, iou=0.45, save=True,
                            project=settings.RESULTS_DIR, name=f"run_{file_id}", exist_ok=True, verbose=False)

    class_map = {0: "fire", 1: "smoke"}
    detected_objects, fire_frames, confs = set(), [], []

    for frame_idx, r in enumerate(results):
        if r.boxes is not None and len(r.boxes) > 0:
            for box in r.boxes:
                cls_id, conf = int(box.cls[0]), float(box.conf[0])
                label = class_map.get(cls_id, "")
                if label:
                    detected_objects.add(label)
                if label == "fire":
                    fire_frames.append(frame_idx)
                confs.append(conf)

    cap = cv2.VideoCapture(input_path)
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    cap.release()

    fire_intervals = []
    if fire_frames:
        merge_gap = int(fps)
        start, end = fire_frames[0], fire_frames[0]
        for i in range(1, len(fire_frames)):
            if fire_frames[i] - end <= merge_gap:
                end = fire_frames[i]
            else:
                fire_intervals.append((start, end))
                start, end = fire_frames[i], fire_frames[i]
        fire_intervals.append((start, end))

    def frame_to_time(f): return str(timedelta(seconds=round(f / fps)))
    fire_timeline = [{"start": frame_to_time(s), "end": frame_to_time(e)} for s, e in fire_intervals]

    conf_avg = round(sum(confs) / len(confs), 3) if confs else 0
    conf_max = round(max(confs), 3) if confs else 0
    result_dir = os.path.join(settings.RESULTS_DIR, f"run_{file_id}")
    output_video_path = next((os.path.join(result_dir, f) for f in os.listdir(result_dir)
                              if f.endswith((".mp4", ".avi", ".mov"))), "")

    result_json = {
        "source": file.filename,
        "detected_objects": list(detected_objects),
        "confidence_max": conf_max,
        "confidence_avg": conf_avg,
        "fire_timeline": fire_timeline,
        "realtime": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "output_video_path": output_video_path,
        "input_video_path": input_path,
    }

    if detected_objects:
        snapshot_path = os.path.join(settings.RESULTS_DIR, f"snapshot_{uuid4().hex}.jpg")
        cap = cv2.VideoCapture(output_video_path)
        ret, frame = cap.read()
        cap.release()
        if ret:
            cv2.imwrite(snapshot_path, frame)

        subject = f"[ALERT] Fire/Smoke detected in {file.filename}"
        body = f"Detected objects: {', '.join(detected_objects)}\nTime: {result_json['realtime']}"

        log_id = await asyncio.to_thread(send_email_alert, subject, body, snapshot_path,
                                         list(detected_objects), output_video_path, conf_avg)
        result_json["email_log_id"] = log_id
        print(f"📧 Email cảnh báo [{log_id}] đã gửi!")

    return JSONResponse(result_json)