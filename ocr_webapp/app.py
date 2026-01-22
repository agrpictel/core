from __future__ import annotations

import io
import tempfile
from pathlib import Path

import ocrmypdf
from fastapi import FastAPI, File, Request, UploadFile
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pypdf import PdfReader, PdfWriter

MAX_PAGES_PER_CHUNK = 50

BASE_DIR = Path(__file__).resolve().parent
TEMPLATES = Jinja2Templates(directory=str(BASE_DIR / "templates"))

app = FastAPI(title="PDF OCR por bloques")
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")


def split_pdf(source_path: Path, output_dir: Path) -> list[Path]:
    reader = PdfReader(str(source_path))
    total_pages = len(reader.pages)
    chunks: list[Path] = []
    for start in range(0, total_pages, MAX_PAGES_PER_CHUNK):
        writer = PdfWriter()
        for page_index in range(start, min(start + MAX_PAGES_PER_CHUNK, total_pages)):
            writer.add_page(reader.pages[page_index])
        chunk_path = output_dir / f"chunk_{start + 1:04d}.pdf"
        with chunk_path.open("wb") as file_handle:
            writer.write(file_handle)
        chunks.append(chunk_path)
    return chunks


def ocr_chunk(source_path: Path, output_path: Path) -> None:
    ocrmypdf.ocr(
        str(source_path),
        str(output_path),
        skip_text=False,
        force_ocr=True,
        deskew=True,
        progress_bar=False,
        output_type="pdfa",
    )


def validate_ocr_text(ocr_pdf_path: Path) -> None:
    reader = PdfReader(str(ocr_pdf_path))
    for page_number, page in enumerate(reader.pages, start=1):
        text = page.extract_text()
        if text is None or not text.strip():
            raise ValueError(
                f"La página {page_number} del archivo {ocr_pdf_path.name} no tiene texto OCR."
            )


def merge_pdfs(pdf_paths: list[Path], output_path: Path) -> None:
    writer = PdfWriter()
    for pdf_path in pdf_paths:
        reader = PdfReader(str(pdf_path))
        for page in reader.pages:
            writer.add_page(page)
    with output_path.open("wb") as file_handle:
        writer.write(file_handle)


@app.get("/", response_class=HTMLResponse)
def index(request: Request) -> HTMLResponse:
    return TEMPLATES.TemplateResponse("index.html", {"request": request})


@app.post("/process")
async def process_pdf(file: UploadFile = File(...)) -> StreamingResponse:
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        return StreamingResponse(
            io.BytesIO(b"Solo se aceptan archivos PDF."),
            status_code=400,
            media_type="text/plain",
        )

    filename = Path(file.filename).stem
    output_filename = f"{filename}_ocr.pdf"

    with tempfile.TemporaryDirectory() as temp_dir:
        temp_path = Path(temp_dir)
        input_path = temp_path / "input.pdf"
        contents = await file.read()
        input_path.write_bytes(contents)

        chunk_dir = temp_path / "chunks"
        chunk_dir.mkdir()
        chunk_paths = split_pdf(input_path, chunk_dir)

        ocr_dir = temp_path / "ocr"
        ocr_dir.mkdir()
        ocr_paths: list[Path] = []

        for chunk_path in chunk_paths:
            ocr_output = ocr_dir / chunk_path.name
            ocr_chunk(chunk_path, ocr_output)
            validate_ocr_text(ocr_output)
            ocr_paths.append(ocr_output)

        merged_path = temp_path / output_filename
        merge_pdfs(ocr_paths, merged_path)

        output_bytes = merged_path.read_bytes()

    return StreamingResponse(
        io.BytesIO(output_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={output_filename}"},
    )
