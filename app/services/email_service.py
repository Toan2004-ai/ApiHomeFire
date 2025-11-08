import os
import json
import uuid
import smtplib
from datetime import datetime
from email.message import EmailMessage

# ⚠️ Bạn cần đảm bảo các biến này được định nghĩa đúng
EMAIL_SENDER = "ttranphamthai@gmail.com"
EMAIL_PASSWORD = "iafnfzcmaztujfnv"
EMAIL_RECEIVER = "tranphamthaitoan.ct2004@gmail.com"

def send_email_alert(subject, body, image_path=None, detected_objects=None, video_path=None, confidence_avg=None):
    log_file = "email_logs.json"

    # === Đọc log cũ ===
    logs = []
    if os.path.exists(log_file):
        try:
            with open(log_file, "r", encoding="utf-8") as f:
                logs = json.load(f)
        except json.JSONDecodeError:
            logs = []

    # === Sinh ID ngẫu nhiên ===
    log_id = str(uuid.uuid4())

    # === Thêm ID vào subject & body ===
    subject = f"[{log_id[:8]}] {subject}"
    body += f"\nLog ID: {log_id}\n"
    if confidence_avg is not None:
        body += f"Average confidence: {confidence_avg}\n"

    # === Gửi email ===
    msg = EmailMessage()
    msg["From"] = EMAIL_SENDER
    msg["To"] = EMAIL_RECEIVER
    msg["Subject"] = subject
    msg.set_content(body)

    # === Đính kèm ảnh nếu có ===
    if image_path and os.path.exists(image_path):
        size = os.path.getsize(image_path)
        if size < 5 * 1024 * 1024:
            with open(image_path, "rb") as f:
                msg.add_attachment(f.read(), maintype="image", subtype="jpeg", filename=os.path.basename(image_path))
        else:
            print(f"⚠️ File {image_path} quá lớn ({size/1024/1024:.2f}MB), bỏ qua.")
    else:
        print("⚠️ Không tìm thấy ảnh snapshot gửi kèm.")

    status = "failed"
    try:
        with smtplib.SMTP("smtp.gmail.com", 587) as server:
            server.starttls()
            server.login(EMAIL_SENDER, EMAIL_PASSWORD)
            server.send_message(msg)
        print(f"✅ Email [{log_id}] gửi thành công!")
        status = "sent"
    except Exception as e:
        print("❌ Lỗi gửi email:", e)

    # === Lưu log ===
    log_entry = {
        "id": log_id,
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "subject": subject,
        "receiver": EMAIL_RECEIVER,
        "detected_objects": detected_objects or [],
        "video_path": video_path or "",
        "snapshot_path": image_path or "",
        "confidence_avg": confidence_avg,
        "status": status,
    }

    logs.append(log_entry)
    with open(log_file, "w", encoding="utf-8") as f:
        json.dump(logs, f, ensure_ascii=False, indent=2)

    return log_id