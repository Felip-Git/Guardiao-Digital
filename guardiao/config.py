
import os
from pathlib import Path

from dotenv import load_dotenv

RAIZ = Path(__file__).parent
load_dotenv(RAIZ / ".env")

LLM_PROVIDER = os.getenv("LLM_PROVIDER", "nenhum").strip().lower()
LLM_MODEL = os.getenv("LLM_MODEL", "").strip()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")

MODELOS_PADRAO = {
    "gemini": "gemini-2.5-flash",
    "openai": "gpt-4o-mini",
    "anthropic": "claude-haiku-4-5",
}

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "")
ADMIN_CHAT_ID = os.getenv("ADMIN_CHAT_ID", "")

N8N_WEBHOOK_URL = os.getenv("N8N_WEBHOOK_URL", "").strip()

ALERTAS_PREVENTIVOS = os.getenv("ALERTAS_PREVENTIVOS", "1") == "1"

DB_PATH = os.getenv("DB_PATH", str(RAIZ / "dados" / "guardiao.db"))
GUARDAR_TEXTO = os.getenv("GUARDAR_TEXTO", "0") == "1"
SALT = os.getenv("SALT", "troque-este-valor")


def modelo_ativo() -> str:
    return LLM_MODEL or MODELOS_PADRAO.get(LLM_PROVIDER, "")


def llm_configurado() -> bool:
    chave = {
        "gemini": GEMINI_API_KEY,
        "openai": OPENAI_API_KEY,
        "anthropic": ANTHROPIC_API_KEY,
    }.get(LLM_PROVIDER, "")
    return bool(chave)
