"""
Document Ingestion Service
Handles PDF parsing with pypdf and OCR for scanned documents.
"""

import io
import logging
from dataclasses import dataclass, field
from typing import Optional

import structlog

logger = structlog.get_logger()


@dataclass
class PageContent:
    """Represents extracted content from a single page."""
    page_number: int
    text: str
    is_scanned: bool = False
    images: list[bytes] = field(default_factory=list)
    tables_raw: list[dict] = field(default_factory=list)
    width: float = 0.0
    height: float = 0.0


@dataclass
class IngestionResult:
    """Complete ingestion result for a document."""
    pages: list[PageContent]
    total_pages: int
    document_type: str  # "pdf", "scanned_image", "mixed"
    text_content: str  # Full concatenated text
    has_tables: bool = False
    ocr_applied: bool = False
    metadata: dict = field(default_factory=dict)


class IngestionService:
    """
    Service for ingesting PDFs and scanned documents.
    Uses pypdf for digital PDFs and pytesseract/Pillow for OCR.
    """

    def __init__(self, ocr_lang: str = "eng", ocr_dpi: int = 300):
        self.ocr_lang = ocr_lang
        self.ocr_dpi = ocr_dpi

    async def ingest(self, file_bytes: bytes, filename: str) -> IngestionResult:
        """
        Main entry point: ingest a document from raw bytes.
        Determines document type and applies appropriate extraction.
        """
        ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""

        if ext == "pdf":
            return await self._ingest_pdf(file_bytes)
        elif ext in ("png", "jpg", "jpeg", "tiff", "tif"):
            return await self._ingest_image(file_bytes, filename)
        else:
            raise ValueError(f"Unsupported file extension: .{ext}")

    async def _ingest_pdf(self, file_bytes: bytes) -> IngestionResult:
        """Ingest a PDF file, applying OCR to scanned pages."""
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(file_bytes))
        pages: list[PageContent] = []
        full_text_parts: list[str] = []
        has_scanned = False
        has_digital = False

        for i, pdf_page in enumerate(reader.pages, start=1):
            text = pdf_page.extract_text() or ""
            is_scanned = len(text.strip()) < 50  # Heuristic: very little text means scanned

            page_content = PageContent(
                page_number=i,
                text=text,
                is_scanned=is_scanned,
            )

            # Extract page dimensions
            if pdf_page.mediabox:
                page_content.width = float(pdf_page.mediabox.width)
                page_content.height = float(pdf_page.mediabox.height)

            # If page is scanned, try OCR
            if is_scanned:
                has_scanned = True
                ocr_text = await self._ocr_pdf_page(file_bytes, i - 1)
                if ocr_text:
                    page_content.text = ocr_text
                    page_content.is_scanned = True
            else:
                has_digital = True

            pages.append(page_content)
            full_text_parts.append(page_content.text)

        # Determine document type
        if has_scanned and has_digital:
            doc_type = "mixed"
        elif has_scanned:
            doc_type = "scanned_image"
        else:
            doc_type = "pdf"

        # Extract PDF metadata
        meta = {}
        if reader.metadata:
            meta = {
                "title": reader.metadata.get("/Title", ""),
                "author": reader.metadata.get("/Author", ""),
                "subject": reader.metadata.get("/Subject", ""),
                "creator": reader.metadata.get("/Creator", ""),
            }

        return IngestionResult(
            pages=pages,
            total_pages=len(pages),
            document_type=doc_type,
            text_content="\n\n".join(full_text_parts),
            ocr_applied=has_scanned,
            metadata=meta,
        )

    async def _ingest_image(self, file_bytes: bytes, filename: str) -> IngestionResult:
        """Ingest a scanned image using OCR."""
        ocr_text = await self._ocr_image_bytes(file_bytes)

        page = PageContent(
            page_number=1,
            text=ocr_text,
            is_scanned=True,
        )

        return IngestionResult(
            pages=[page],
            total_pages=1,
            document_type="scanned_image",
            text_content=ocr_text,
            ocr_applied=True,
        )

    async def _ocr_pdf_page(self, pdf_bytes: bytes, page_index: int) -> Optional[str]:
        """Convert a PDF page to image and OCR it."""
        try:
            import fitz  # PyMuPDF

            doc = fitz.open(stream=pdf_bytes, filetype="pdf")
            page = doc.load_page(page_index)
            pix = page.get_pixmap(dpi=self.ocr_dpi)
            img_bytes = pix.tobytes("png")
            doc.close()

            return await self._ocr_image_bytes(img_bytes)
        except ImportError:
            logger.warning("PyMuPDF not installed, skipping OCR for PDF page", page=page_index)
            return None
        except Exception as e:
            logger.error("OCR failed for PDF page", page=page_index, error=str(e))
            return None

    async def _ocr_image_bytes(self, image_bytes: bytes) -> str:
        """Run OCR on raw image bytes using pytesseract."""
        try:
            from PIL import Image
            import pytesseract

            image = Image.open(io.BytesIO(image_bytes))
            text = pytesseract.image_to_string(image, lang=self.ocr_lang)
            return text.strip()
        except ImportError:
            logger.warning("pytesseract or Pillow not installed, OCR unavailable")
            return ""
        except Exception as e:
            logger.error("OCR failed", error=str(e))
            return ""
