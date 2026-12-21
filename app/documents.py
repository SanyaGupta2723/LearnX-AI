import io
import os
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path
from pypdf import PdfReader
from docx import Document

MAX_UPLOAD = 10 * 1024 * 1024
MAX_TEXT = 180_000

def extract(data: bytes, extension: str) -> str:
    if extension == ".pdf":
        if not data.startswith(b"%PDF-"):
            raise ValueError("Invalid PDF file.")
        pdf = PdfReader(io.BytesIO(data))
        if pdf.is_encrypted:
            raise ValueError("Password-protected PDFs are not supported.")
        if len(pdf.pages)>150:
            raise ValueError("PDF must contain at most 150 pages.")
        text = "\n".join(p.extract_text() or "" for p in pdf.pages)
    elif extension == ".docx":
        if not zipfile.is_zipfile(io.BytesIO(data)):
            raise ValueError("Invalid DOCX file.")
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            if len(z.infolist())>2000 or sum(i.file_size for i in z.infolist())>40*1024*1024:
                raise ValueError("DOCX expands beyond the safe size limit.")
            if "word/document.xml" not in z.namelist():
                raise ValueError("Invalid DOCX document structure.")
        doc = Document(io.BytesIO(data))
        paragraphs = [p.text for p in doc.paragraphs]
        for table in doc.tables:
            paragraphs.extend(" | ".join(c.text for c in row.cells) for row in table.rows)
        text = "\n".join(paragraphs)
    elif extension == ".doc":
        if not data.startswith(bytes.fromhex("D0CF11E0A1B11AE1")):
            raise ValueError("Invalid legacy DOC file.")
        soffice = os.getenv("SOFFICE_PATH") or shutil.which("soffice") or shutil.which("libreoffice")
        if not soffice:
            raise ValueError("Legacy DOC requires LibreOffice. Install it or save the file as DOCX.")
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "source.doc"
            source.write_bytes(data)
            subprocess.run([soffice, "-env:UserInstallation="+(Path(tmp)/"profile").as_uri(),
                            "--headless","--convert-to","txt:Text","--outdir",tmp,str(source)],
                           check=True,timeout=30,capture_output=True)
            text = (Path(tmp)/"source.txt").read_text(encoding="utf-8",errors="replace")
    else:
        raise ValueError("Only PDF, DOCX and DOC are supported.")
    text = text.replace("\x00","").strip()
    if len(text)<40:
        raise ValueError("Not enough extractable text. Scanned PDFs need OCR first.")
    return text[:MAX_TEXT]
