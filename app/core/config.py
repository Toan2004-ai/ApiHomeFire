from pydantic import BaseModel
from pathlib import Path

class Settings(BaseModel):
    PROJECT_NAME: str = "Fire Detection API"
    MODEL_PATH: str = str(Path(__file__).resolve().parents[1] / "models" / "best_11n.pt")
    RESULTS_DIR: str = str(Path(__file__).resolve().parents[1] / "results")
    UPLOADS_DIR: str = str(Path(__file__).resolve().parents[1] / "uploads")
    EMAIL_LOG_FILE: str = str(Path(__file__).resolve().parents[2] / "email_logs.json")

settings = Settings()
