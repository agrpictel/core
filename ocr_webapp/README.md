# OCR Web App

Aplicación web en FastAPI para subir un PDF, dividirlo en bloques de hasta 50 páginas, aplicar OCR con `ocrmypdf`, validar el texto y descargar el archivo final con el sufijo `_ocr`.

## Requisitos

- Python 3.11+
- Tesseract OCR instalado
- Ghostscript (requerido por `ocrmypdf`)

Instala dependencias de Python:

```bash
pip install fastapi uvicorn pypdf ocrmypdf python-multipart
```

## Ejecutar en local

```bash
uvicorn app:app --reload --port 8000
```

Luego abre `http://localhost:8000`.
