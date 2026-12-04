import asyncio
import logging
from pathlib import Path

from fastapi import FastAPI, UploadFile, File, Form, HTTPException

from app.document_parser import extract_text
from app.llm import generate_answer


logger = logging.getLogger(__name__)

app = FastAPI(
    title="Document Parser Agent",
    description="AI-powered document intelligence agent",
    version="0.1.0",
    swagger_ui_parameters={
        "syntaxHighlight": {"theme": "obsidian"},    # Change code theme
        "deepLinking": False,                        # Disable URL hash updates
        "defaultModelsExpandDepth": -1               # Hide the bottom Schemas section
    }
)

@app.get("/")
async def root():
    return {"message": "Welcome to Document Parser Agent"}

@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "service": "doc-parser-service"
    }


@app.post("/documents/ask")
async def ask_document(
    file: UploadFile = File(...),
    instruction: str = Form(...)
):
    extension = Path(file.filename or "").suffix.lower()

    if extension not in {".pdf", ".docx"}:
        raise HTTPException(
            status_code=400,
            detail="Only PDF and DOCX are supported"
        )

    if not instruction.strip():
        raise HTTPException(
            status_code=400,
            detail="Instruction cannot be empty"
        )

    content = await file.read()

    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(
            status_code=413,
            detail="Maximum file size is 10 MB"
        )

    try:
        document_text = extract_text(content, file.filename)

        if not document_text.strip():
            raise HTTPException(
                status_code=422,
                detail="No text found in document"
            )

        # Initial prototype limit to control input size
        if len(document_text) > 40000:
            raise HTTPException(
                status_code=413,
                detail="Document exceeds the current 40000-character limit"
            )

        answer = await asyncio.to_thread(
            generate_answer,
            document_text,
            instruction
        )

        return {
            "filename": file.filename,
            "instruction": instruction,
            "answer": answer
        }

    except HTTPException:
        raise

    except Exception:
        logger.exception("Document analysis failed")
        raise HTTPException(
            status_code=502,
            detail="Document analysis failed. Check server logs."
        )
