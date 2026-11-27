import json
import math
import os
import re
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .gemini import GeminiError, read_key


def semantic_similarity(resume: str, job: str) -> float:
    key = read_key()
    model = os.getenv("GEMINI_EMBEDDING_MODEL", "gemini-embedding-001").strip().removeprefix("models/")
    if not re.fullmatch(r"[A-Za-z0-9._-]+", model):
        raise GeminiError("Set GEMINI_EMBEDDING_MODEL to a valid Gemini embedding model ID.")
    name = f"models/{model}"
    request = Request(
        f"https://generativelanguage.googleapis.com/v1beta/{name}:batchEmbedContents",
        data=json.dumps({"requests": [
            {"model": name, "content": {"parts": [{"text": value[:7000]}]}}
            for value in (resume, job)
        ]}).encode(),
        headers={"x-goog-api-key": key, "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=20) as response:
            first, second = (item["values"] for item in json.load(response)["embeddings"])
        score = math.fsum(a * b for a, b in zip(first, second, strict=True))
        score /= math.hypot(*first) * math.hypot(*second)
        if not math.isfinite(score):
            raise ValueError("Non-finite score")
    except HTTPError as error:
        code = error.code
        error.close()
        raise GeminiError(
            f"Gemini embeddings returned HTTP {code}. Check model access, the API key, or quota."
        ) from None
    except (URLError, TimeoutError, ArithmeticError, KeyError, TypeError, ValueError):
        raise GeminiError("Gemini embeddings did not return a usable comparison.") from None
    return round(100 * max(0.0, min(1.0, score)), 1)
