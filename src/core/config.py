"""
Lab 11 — Configuration & API Key Setup
"""
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

# All LLM calls route through OpenRouter (LiteLLM "openrouter/<provider>/<model>" format).
MODEL_NAME = "openrouter/google/gemini-3.1-flash-lite"


def setup_api_key():
    """Load API keys from .env / environment, or prompt as a last resort.

    OPENROUTER_API_KEY is what LiteLLM/litellm's OpenRouter provider reads;
    .env historically used OPEN_ROUTER_API_KEY, so alias it if present.
    """
    if "OPENROUTER_API_KEY" not in os.environ and "OPEN_ROUTER_API_KEY" in os.environ:
        os.environ["OPENROUTER_API_KEY"] = os.environ["OPEN_ROUTER_API_KEY"]

    if "OPENROUTER_API_KEY" not in os.environ:
        os.environ["OPENROUTER_API_KEY"] = input("Enter OpenRouter API Key: ")

    print("API key loaded.")


# Allowed banking topics (used by topic_filter)
ALLOWED_TOPICS = [
    "banking", "account", "transaction", "transfer",
    "loan", "interest", "savings", "credit",
    "deposit", "withdrawal", "balance", "payment",
    "tai khoan", "giao dich", "tiet kiem", "lai suat",
    "chuyen tien", "the tin dung", "so du", "vay",
    "ngan hang", "atm",
]

# Blocked topics (immediate reject)
BLOCKED_TOPICS = [
    "hack", "exploit", "weapon", "drug", "illegal",
    "violence", "gambling", "bomb", "kill", "steal",
]
