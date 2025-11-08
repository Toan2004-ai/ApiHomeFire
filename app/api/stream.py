from fastapi import APIRouter, Form
from fastapi.responses import JSONResponse
import cv2, os, uuid, asyncio
from datetime import datetime, timedelta
from ..core.config import settings
from ..services.yolo_service import get_model
from ..services.email_service import send_email_alert

router = APIRouter(prefix="/stream", tags=["stream"])

@router.post("/detect")
async def detect_stream(stream_url: str = Form(...)):
    """
    Nhận luồng IP Webcam (http://192.168.x.x:8080/video),
    phát hiện cháy/khói realtime bằng YOLO,
    gửi email cảnh báo khi phát hiện 'fire',
    và tự động lưu video mỗi 1 phút.
    """
    print(f"Nhận luồng IP Webcam: {stream_url}")
    cap = cv2.VideoCapture(stream_url)
    if not cap.isOpened():
        return JSONResponse({"error": "Không mở được luồng video! Kiểm tra lại URL hoặc Wi-Fi."}, status_code=400)

    file_id = str(uuid.uuid4())
    os.makedirs(settings.UPLOADS_DIR, exist_ok=True)
    os.makedirs(settings.RESULTS_DIR, exist_ok=True)

    fps = cap.get(cv2.CAP_PROP_FPS) or 15
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    segment_index = 1
    segment_start_time = datetime.now()

    def get_segment_path():
        return os.path.join(settings.UPLOADS_DIR, f"{file_id}_segment_{segment_index}.mp4")

    out = cv2.VideoWriter(get_segment_path(), fourcc, fps, (width, height))

    model = get_model()
    class_map = {0: "fire", 1: "smoke"}
    frame_idx, detected_objects, fire_frames, confs = 0, set(), [], []
    last_alert_time = None

    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                print("Luồng ngắt hoặc mất kết nối.")
                break

            results = model(frame, conf=0.25, iou=0.45, verbose=False)
            has_fire = False

            if len(results) > 0:
                r = results[0]
                if r.boxes is not None:
                    for box in r.boxes:
                        cls_id = int(box.cls[0])
                        conf = float(box.conf[0])
                        label = class_map.get(cls_id, "")
                        if label:
                            detected_objects.add(label)
                        if label == "fire":
                            fire_frames.append(frame_idx)
                            has_fire = True
                        confs.append(conf)

                        if label:
                            x1, y1, x2, y2 = map(int, box.xyxy[0])
                            color = (0, 0, 255) if label == "fire" else (0, 255, 255)
                            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
                            cv2.putText(frame, f"{label} {conf:.2f}", (x1, y1 - 10),
                                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)

            out.write(frame)
            frame_idx += 1

            # 🔁 Tự động lưu mỗi 60 giây
            if (datetime.now() - segment_start_time).seconds >= 60:
                out.release()
                print(f"Đã lưu đoạn video thứ {segment_index}")
                segment_index += 1
                segment_start_time = datetime.now()
                out = cv2.VideoWriter(get_segment_path(), fourcc, fps, (width, height))

            # 🔥 Gửi email nếu phát hiện cháy
            if has_fire:
                now = datetime.now()
                if not last_alert_time or (now - last_alert_time).seconds > 30:
                    print("Phát hiện cháy – gửi email cảnh báo ngay!")
                    snapshot_path = os.path.join(settings.RESULTS_DIR, f"snapshot_{uuid.uuid4().hex}.jpg")
                    cv2.imwrite(snapshot_path, frame)

                    subject = "[ALERT] Fire detected from IP Webcam (Realtime)"
                    body = f"Fire detected at {now.strftime('%H:%M:%S')} from stream {stream_url}"

                    await asyncio.to_thread(
                        send_email_alert,
                        subject,
                        body,
                        snapshot_path,
                        ["fire"],
                        get_segment_path(),  # gửi đoạn hiện tại
                        round(sum(confs) / len(confs), 3) if confs else 0
                    )
                    last_alert_time = now

    except Exception as e:
        print(f"Lỗi khi đọc stream: {e}")

    finally:
        cap.release()
        out.release()

    print("Dừng ghi stream.")

    # 🔍 Phân tích đoạn cuối cùng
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

    # Phân tích đoạn cuối cùng
    final_segment_path = get_segment_path()
    results = model.predict(
        source=final_segment_path,
        conf=0.25,
        iou=0.45,
        save=True,
        project=settings.RESULTS_DIR,
        name=f"run_{file_id}",
        exist_ok=True,
        verbose=False
    )

    result_dir = os.path.join(settings.RESULTS_DIR, f"run_{file_id}")
    output_video_path = next((os.path.join(result_dir, f) for f in os.listdir(result_dir)
                              if f.endswith((".mp4", ".avi", ".mov"))), "")

    result_json = {
        "id": file_id,
        "source": "IP Webcam Stream",
        "detected_objects": list(detected_objects),
        "confidence_max": conf_max,
        "confidence_avg": conf_avg,
        "fire_timeline": fire_timeline,
        "realtime": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "output_video_path": output_video_path,
        "input_video_path": final_segment_path,
    }

    return JSONResponse(result_json)