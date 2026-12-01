"""Application configuration settings."""

import os
from pathlib import Path
from pydantic import BaseModel

# Chargement automatique des variables d'environnement depuis backend/.env ou racine
for env_candidate in [
    Path(__file__).resolve().parent.parent.parent / ".env",
    Path.cwd() / "backend" / ".env",
    Path.cwd() / ".env",
]:
    if env_candidate.exists():
        try:
            with open(env_candidate, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#") and "=" in line:
                        k, v = line.split("=", 1)
                        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
        except Exception:
            pass
        break


class Settings(BaseModel):
    PROJECT_NAME: str = os.getenv("PROJECT_NAME", "TMS EXPRESS")
    VERSION: str = os.getenv("APP_VERSION", "5.0.0")
    API_V1_STR: str = "/api/v1"

    # Entreprise / Identité légale par défaut (surchargeable via DB ou .env)
    COMPANY_NAME: str = os.getenv("COMPANY_NAME", "RASOLONJATOVO TSIORY MANANTSOA TEDD (ARIA BOX)")
    COMPANY_NIF: str = os.getenv("COMPANY_NIF", "6005585688")
    COMPANY_STAT: str = os.getenv("COMPANY_STAT", "47110112021004864")
    COMPANY_RCS: str = os.getenv("COMPANY_RCS", "RCS Antananarivo 2026")
    COMPANY_CIF: str = os.getenv("COMPANY_CIF", "0141713 / DGI - N")
    COMPANY_ADDRESS: str = os.getenv("COMPANY_ADDRESS", "Lot II T 70 B Ampandrana Atsinanana, Antananarivo 101")
    COMPANY_PHONE: str = os.getenv("COMPANY_PHONE", "+261 34 00 000 00")
    COMPANY_EMAIL: str = os.getenv("COMPANY_EMAIL", "contact@ariabox.mg")
    COMPANY_WEBSITE: str = os.getenv("COMPANY_WEBSITE", "www.ariabox.mg")
    
    # Database
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        "postgresql+psycopg://postgres:root@localhost:5432/tms_express_db"
    )
    
    # Timezone & Locale
    TIMEZONE: str = os.getenv("TIMEZONE", "Indian/Antananarivo")  # GMT+3
    CURRENCY: str = os.getenv("CURRENCY", "MGA")
    
    # Security
    SECRET_KEY: str = os.getenv("SECRET_KEY", "super-secret-tms-express-key-2026")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 24 hours

    # AI Vision & OCR (Gemini)
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-1.5-flash")


settings = Settings()
