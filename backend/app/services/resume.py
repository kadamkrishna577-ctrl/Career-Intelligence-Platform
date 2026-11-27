from io import BytesIO

from pypdf import PdfReader
from pypdf.errors import PdfReadError

MAX_RESUME_BYTES = 5 * 1024 * 1024


class ResumeError(Exception):
    def __init__(self, status_code: int, message: str):
        super().__init__(message)
        self.status_code = status_code


def extract_resume_text(contents: bytes) -> str:
    if len(contents) > MAX_RESUME_BYTES:
        raise ResumeError(413, "The résumé exceeds 5 MiB.")

    if not contents.startswith(b"%PDF-"):
        raise ResumeError(415, "Upload a PDF résumé.")

    try:
        reader = PdfReader(BytesIO(contents))

        if reader.is_encrypted:
            raise ResumeError(422, "Upload an unencrypted copy of the PDF.")

        text = "\n\n".join(page.extract_text() or "" for page in reader.pages)
    except PdfReadError as error:
        raise ResumeError(422, "The PDF could not be read.") from error

    text = text.strip()
    if not text:
        raise ResumeError(422, "No selectable text found. Try a text-based PDF.")

    return text
