from fastapi import FastAPI, Request, Form, HTTPException, File, UploadFile
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from typing import Dict
import io
import uuid
import os

from parser import parse_reservations_to_text, parse_raw_input
from pdf_generator import build_pdf
from image_processor import extract_text_from_image

app = FastAPI(title="Fiche Cuisine Web")

# Static files and templates
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

# In-memory cache for generated PDFs (token -> bytes)
_pdf_cache: Dict[str, bytes] = {}


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse(
        "index.html",
        {
            "request": request,
            "raw_text": "",
            "result_text": None,
            "token": None,
        },
    )


@app.post("/generate", response_class=HTMLResponse)
async def generate(request: Request, raw_text: str = Form(...)):
    try:
        reservations, header_date = parse_raw_input(raw_text)
        result_text = parse_reservations_to_text(reservations, header_date)
        
        # Log the formatted text
        print("Formatted Text:", result_text)
        
        pdf_bytes = build_pdf(reservations, header_date)
        token = str(uuid.uuid4())
        _pdf_cache[token] = pdf_bytes
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Erreur lors du traitement: {e}")

    return templates.TemplateResponse(
        "index.html",
        {
            "request": request,
            "raw_text": raw_text,
            "result_text": result_text,
            "token": token,
        },
    )


@app.get("/download-pdf")
async def download_pdf(token: str):
    if token not in _pdf_cache:
        raise HTTPException(status_code=404, detail="PDF introuvable ou expiré")
    pdf_bytes = _pdf_cache.pop(token)
    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={
            "Content-Disposition": 'attachment; filename="fiche_cuisine.pdf"'
        },
    )


@app.post("/upload-image")
async def upload_image(request: Request, file: UploadFile = File(...)):
    # Create the temp directory if it doesn't exist
    os.makedirs("temp", exist_ok=True)

    # Save the file temporarily
    file_location = f"temp/{file.filename}"
    contents = await file.read()
    with open(file_location, "wb+") as file_object:
        file_object.write(contents)

    # Extract text from the image
    extracted_text = extract_text_from_image(file_location)

    # Process the extracted text to structured result and PDF
    try:
        reservations, header_date = parse_raw_input(extracted_text)
        result_text = parse_reservations_to_text(reservations, header_date)
        # Optional log
        print("Formatted Text (from image):", result_text)
        pdf_bytes = build_pdf(reservations, header_date)
        token = str(uuid.uuid4())
        _pdf_cache[token] = pdf_bytes
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Erreur lors du traitement de l'image: {e}")

    # Render the same template with preview and download link
    return templates.TemplateResponse(
        "index.html",
        {
            "request": request,
            "raw_text": extracted_text,
            "result_text": result_text,
            "token": token,
        },
    )
