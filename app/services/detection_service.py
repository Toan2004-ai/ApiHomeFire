import os
import cv2
from datetime import datetime, timedelta
from fastapi.responses import JSONResponse
from ..core.config import settings
from ..services.yolo_service import get_model

async def process_detection(input_path: str, source_name: str):
    cap = cv2.VideoCapture(input_path)
    fps = cap.get(cv2.CAP_PROP_FPS)
    cap.release()
    if fps <= 0:
        fps = 30

    file_id = os.path.basename(input_path).split("_")[0]
    model = get_model()

    results = model.predict(
        source=input_path,
        conf=0.25,
        iou=0.45,
        save=True,
        project=settings.RESULTS_DIR,
        name=f"run_{file_id}",
        exist_ok=True,
        verbose=False
    )

    class_map = {0: "fire", 1: "smoke"}
    fire_frames = []
    confs = []

    for frame_idx, r in enumerate(results):
        if r.boxes is not None and len(r.boxes) > 0:
            for box in r.boxes:
                cls_id = int(box.cls[0])
                conf = float(box.conf[0])
                confs.append(conf)
                if class_map.get(cls_id) == "fire":
                    fire_frames.append(frame_idx)

    fire_intervals = []
    if fire_frames:
        merge_gap = int(fps)
        start = fire_frames[0]
        end = start
        for i in range(1, len(fire_frames)):
            if fire_frames[i] - end <= merge_gap:
                end = fire_frames[i]
            else:
                fire_intervals.append((start, end))
                start = fire_frames[i]
                end = start
        fire_intervals.append((start, end))

    def frame_to_time(f):
        return str(timedelta(seconds=round(f / fps)))

    fire_timeline = [{"start": frame_to_time(s), "end": frame_to_time(e)} for s, e in fire_intervals]
    conf_avg = round(sum(confs) / len(confs), 3) if confs else 0
    conf_max = round(max(confs), 3) if confs else 0

    result_dir = os.path.join(settings.RESULTS_DIR, f"run_{file_id}")
    output_video_path = ""
    for f in os.listdir(result_dir):
        if f.endswith((".mp4", ".avi", ".mov")):
            output_video_path = os.path.join(result_dir, f)
            break

    return JSONResponse({
        "source": source_name,
        "confidence_max": conf_max,
        "confidence_avg": conf_avg,
        "fire_timeline": fire_timeline,
        "realtime": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "output_video_path": output_video_path,
        "input_video_path": input_path
    })