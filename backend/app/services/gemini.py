import json
import os
import re
import unicodedata
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class GeminiError(Exception):
    pass


DEFAULT_MODEL = "gemini-3.1-flash-lite"
BACKUP_MODEL = "gemini-flash-latest"


def read_key() -> str:
    key = "".join(
        char for char in os.getenv("GEMINI_API_KEY", "")
        if unicodedata.category(char) != "Cf"
    ).strip()
    if not key:
        raise GeminiError("Set GEMINI_API_KEY in the terminal running FastAPI.")
    if not re.fullmatch(r"[!-~]+", key):
        raise GeminiError("The Gemini key contains whitespace or hidden characters. Copy it again.")
    return key


def generate_text(instruction: str, context: dict, *, schema: dict | None = None) -> str:
    key = read_key()
    primary = os.getenv("GEMINI_MODEL", "").strip() or DEFAULT_MODEL
    models = list(dict.fromkeys([
        primary.removeprefix("models/"),
        DEFAULT_MODEL if primary.removeprefix("models/") != DEFAULT_MODEL else BACKUP_MODEL,
    ]))
    if not all(re.fullmatch(r"[A-Za-z0-9._-]+", model) for model in models):
        raise GeminiError("GEMINI_MODEL must contain a model ID like gemini-3.1-flash-lite.")

    body = {
        "system_instruction": {"parts": [{"text": instruction}]},
        "contents": [{"role": "user", "parts": [{"text": json.dumps(context)}]}],
    }
    if schema is not None:
        body["generationConfig"] = {
            "responseMimeType": "application/json",
            "responseJsonSchema": schema,
        }
    payload = json.dumps(body).encode("utf-8")

    for index, model in enumerate(models):
        request = Request(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            data=payload,
            headers={"Content-Type": "application/json", "x-goog-api-key": key},
            method="POST",
        )
        try:
            with urlopen(request, timeout=35) as response:
                result = json.load(response)
        except HTTPError as error:
            status = error.code
            try:
                detail = json.load(error).get("error", {})
                reason = detail.get("status", "")
                if any(
                    item.get("reason") == "API_KEY_INVALID"
                    for item in detail.get("details", []) if isinstance(item, dict)
                ):
                    reason = "API_KEY_INVALID"
            except (TypeError, AttributeError, ValueError):
                reason = ""
            error.close()
            if reason == "API_KEY_INVALID":
                raise GeminiError("Google rejected the Gemini key. Copy an active key from Google AI Studio.") from None
            if status in {404, 500, 502, 503, 504} and index + 1 < len(models):
                continue
            advice = {
                400: "Google rejected the request. Check the Gemini key, account region, and model settings.",
                401: "Check the Gemini API key.",
                403: "Check the key's project and API restrictions.",
                404: "Choose a text generation model available to your Gemini project.",
                429: "Check your Gemini quota before retrying.",
                503: "Gemini is temporarily busy. Try again in a moment.",
            }
            raise GeminiError(f"Gemini HTTP {status}. {advice.get(status, 'Try again later.')}") from None
        except (URLError, TimeoutError, ValueError):
            raise GeminiError("Could not read a response from Gemini. Check the backend connection.") from None

        try:
            parts = result["candidates"][0]["content"]["parts"]
            text = " ".join(
                part["text"].strip() for part in parts
                if part.get("text") and not part.get("thought")
            ).strip()
        except (KeyError, IndexError, TypeError, AttributeError):
            text = ""
        if text:
            return text
        raise GeminiError("Gemini returned no usable text. Try again with a different input.")

    raise GeminiError("Gemini could not complete the request.")
