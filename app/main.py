from fastapi import FastAPI, UploadFile, File, HTTPException

from app.document_parser import extract_text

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


@app.post("/documents/extract")
async def upload_document(file: UploadFile = File(...)):

    allowed_extensions = {".pdf", ".docx"}

    from pathlib import Path

    extension = Path(file.filename or "").suffix.lower()

    if extension not in allowed_extensions:
        raise HTTPException(
            status_code=400,
            detail="Only PDF and DOCX files are supported"
        )

    content = await file.read()

    if not content:
        raise HTTPException(
            status_code=400,
            detail="Uploaded file is empty"
        )

    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(
            status_code=413,
            detail="Maximum file size is 10 MB"
        )

    try:
        extracted_text = extract_text(content, file.filename)

        return {
            "filename": file.filename,
            "character_count": len(extracted_text),
            "extracted_text": extracted_text
        }

    except Exception as exc:
        raise HTTPException(
            status_code=422,
            detail=f"Document extraction failed: {str(exc)}"
        )
