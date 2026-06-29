"""
HEXA OS - Document Parser
================================
Read and extract text from PDF, DOCX,
XLSX, CSV, and other document formats.
"""

import asyncio
import os
from pathlib import Path
from typing import Optional
from datetime import datetime
from dataclasses import dataclass, field
from loguru import logger


@dataclass
class DocumentResult:
    """Parsed document result."""
    file_path: str = ""
    file_type: str = ""
    content: str = ""
    metadata: dict = field(default_factory=dict)
    page_count: int = 0
    word_count: int = 0

    def to_dict(self) -> dict:
        return {
            "file_path": self.file_path, "file_type": self.file_type,
            "content": self.content[:10000], "metadata": self.metadata,
            "page_count": self.page_count, "word_count": self.word_count,
        }


class DocumentParser:
    """Document parsing engine.

    Capabilities:
    - PDF text extraction
    - DOCX reading
    - XLSX/CSV reading
    - Image metadata
    - Document summarization
    - Batch processing
    """

    SUPPORTED = {".pdf", ".docx", ".doc", ".xlsx", ".xls", ".csv", ".txt", ".md", ".json", ".xml", ".html"}

    def __init__(self, db=None, config=None) -> None:
        self.db = db
        self.config = config
        self._initialized = False

    async def initialize(self) -> None:
        if self._initialized:
            return
        self._initialized = True
        logger.info("Document Parser initialized")

    async def parse(self, file_path: str) -> DocumentResult:
        """Parse a document and extract text."""
        path = Path(file_path)
        if not path.exists():
            return DocumentResult(file_path=file_path, content="[File not found]")

        ext = path.suffix.lower()
        result = DocumentResult(file_path=file_path, file_type=ext)

        try:
            if ext == ".pdf":
                result = await self._parse_pdf(file_path)
            elif ext in (".docx", ".doc"):
                result = await self._parse_docx(file_path)
            elif ext in (".xlsx", ".xls"):
                result = await self._parse_xlsx(file_path)
            elif ext == ".csv":
                result = await self._parse_csv(file_path)
            elif ext in (".txt", ".md", ".json", ".xml", ".html"):
                result = await self._parse_text(file_path)
            else:
                result.content = f"[Unsupported format: {ext}]"
        except Exception as e:
            result.content = f"[Error parsing file: {str(e)}]"

        result.word_count = len(result.content.split())
        return result

    async def _parse_pdf(self, file_path: str) -> DocumentResult:
        result = DocumentResult(file_path=file_path, file_type=".pdf")
        try:
            import PyPDF2
            with open(file_path, "rb") as f:
                reader = PyPDF2.PdfReader(f)
                result.page_count = len(reader.pages)
                text_parts = []
                for page in reader.pages:
                    text = page.extract_text()
                    if text:
                        text_parts.append(text)
                result.content = "\n\n".join(text_parts)
                result.metadata = reader.metadata or {}
        except ImportError:
            try:
                import subprocess
                cmd = f'py -c "import pdfplumber; pdf=pdfplumber.open(\'{file_path}\'); print(chr(10).join(p.extract_text() or \'\' for p in pdf.pages))"'
                proc = await asyncio.create_subprocess_shell(
                    cmd,
                    stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
                )
                stdout, _ = await proc.communicate()
                result.content = stdout.decode(errors="replace")
            except Exception:
                result.content = "[Install PyPDF2 for PDF support: pip install PyPDF2]"
        return result

    async def _parse_docx(self, file_path: str) -> DocumentResult:
        result = DocumentResult(file_path=file_path, file_type=".docx")
        try:
            from docx import Document
            doc = Document(file_path)
            result.content = "\n".join(p.text for p in doc.paragraphs if p.text)
            result.metadata = {p: doc.core_properties.__getattribute__(p) for p in ["author", "title", "subject"] if hasattr(doc.core_properties, p)}
        except ImportError:
            result.content = "[Install python-docx for DOCX support: pip install python-docx]"
        return result

    async def _parse_xlsx(self, file_path: str) -> DocumentResult:
        result = DocumentResult(file_path=file_path, file_type=".xlsx")
        try:
            from openpyxl import load_workbook
            wb = load_workbook(file_path, read_only=True)
            text_parts = []
            for sheet in wb.sheetnames:
                ws = wb[sheet]
                text_parts.append(f"=== Sheet: {sheet} ===")
                for row in ws.iter_rows(values_only=True):
                    row_text = " | ".join(str(c) for c in row if c is not None)
                    if row_text.strip():
                        text_parts.append(row_text)
            result.content = "\n".join(text_parts)
        except ImportError:
            result.content = "[Install openpyxl for XLSX support: pip install openpyxl]"
        return result

    async def _parse_csv(self, file_path: str) -> DocumentResult:
        result = DocumentResult(file_path=file_path, file_type=".csv")
        try:
            import csv
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                reader = csv.reader(f)
                rows = [", ".join(row) for row in reader]
            result.content = "\n".join(rows[:500])
        except Exception as e:
            result.content = f"[CSV parse error: {e}]"
        return result

    async def _parse_text(self, file_path: str) -> DocumentResult:
        result = DocumentResult(file_path=file_path, file_type=Path(file_path).suffix)
        try:
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                result.content = f.read(100000)
        except Exception as e:
            result.content = f"[Read error: {e}]"
        return result

    async def batch_parse(self, file_paths: list[str]) -> list[DocumentResult]:
        results = []
        for path in file_paths:
            result = await self.parse(path)
            results.append(result)
        return results

    def get_status(self) -> dict:
        return {"initialized": self._initialized, "supported_formats": list(self.SUPPORTED)}
