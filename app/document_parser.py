from pathlib import Path
from io import BytesIO

from docx import Document
from pypdf import PdfReader

def extract_text(file_content: bytes, filename: str) -> str:
    extension = Path(filename).suffix.lower()

    if extension == ".pdf":
        reader = PdfReader(BytesIO(file_content))

        pages = [
            page.extract_text() or ""
            for page in reader.pages
        ]

        return "\n".join(pages)

    if extension == ".docx":
        document = Document(BytesIO(file_content))

        return "\n".join(
            paragraph.text
            for paragraph in document.paragraphs
        )

    raise ValueError("Unsupported file format")
