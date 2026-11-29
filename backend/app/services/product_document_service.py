"""Official Product Document Collection, Checksum, Validation & PDF Parsing Service.

Supports:
- Local official insurer PDF ingestion from `data/product_pdfs/` (preserving original file + filename)
- Manual upload of official insurer PDFs by an administrator
- Downloading official insurer PDFs from approved domains ONLY (when explicitly triggered)
- SHA-256 checksum computation & duplicate detection
- Page-indexed text and table extraction using PyMuPDF + pdfplumber (exact 1-based page numbers)
"""

from __future__ import annotations

import hashlib
import logging
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

import pdfplumber
import requests
from pypdf import PdfReader

try:
    import pymupdf
except ImportError:
    pymupdf = None

from app.config.settings import get_settings
from app.database.product_db import get_product_db

logger = logging.getLogger(__name__)


class DocumentIngestionError(RuntimeError):
    """Raised when downloading, validating, or reading an official product PDF fails."""


class ProductDocumentService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.db = get_product_db()
        self.docs_dir = Path(self.settings.local_storage_dir) / "product_documents"
        self.docs_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def compute_sha256(data: bytes) -> str:
        return hashlib.sha256(data).hexdigest()

    @staticmethod
    def sanitize_filename(name: str) -> str:
        base = Path(name).name
        cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", base).strip("_")
        if not cleaned.lower().endswith(".pdf"):
            cleaned += ".pdf"
        return cleaned[:120]

    def validate_official_url(self, url: str, allowed_domains: List[str]) -> str:
        parsed = urlparse(url.strip())
        if parsed.scheme not in ("https", "http"):
            raise DocumentIngestionError("Official document URL must use https:// or http://.")
        host = (parsed.hostname or "").lower()
        if not host:
            raise DocumentIngestionError("Invalid official document URL.")

        if allowed_domains:
            allowed = any(
                host == dom.lower() or host.endswith("." + dom.lower().lstrip("www."))
                for dom in allowed_domains
            )
            if not allowed:
                raise DocumentIngestionError(
                    f"Domain '{host}' is not in the approved official insurer domains ({', '.join(allowed_domains)})."
                )
        return url.strip()

    @staticmethod
    def validate_pdf_bytes(data: bytes) -> int:
        if not data or len(data) < 256:
            raise DocumentIngestionError("Uploaded or downloaded file is empty or too small to be a valid PDF.")
        if not data[:16].lstrip().startswith(b"%PDF-"):
            raise DocumentIngestionError("File is not a valid PDF document (missing %PDF- header).")
        if pymupdf is not None:
            try:
                doc = pymupdf.open(stream=data, filetype="pdf")
                count = len(doc)
                doc.close()
                return count
            except Exception:
                pass
        try:
            import io

            reader = PdfReader(io.BytesIO(data))
            return len(reader.pages)
        except Exception as exc:
            raise DocumentIngestionError(f"Could not parse PDF document: {exc}") from exc

    def ingest_local_pdf(
        self,
        product_version_id: str,
        file_path: Path,
        document_type: str = "brochure",
        document_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Ingest a supplied local official PDF directly from disk without network calls."""
        if not file_path.exists() or not file_path.is_file():
            raise DocumentIngestionError(f"Local PDF file not found: {file_path}")
        version = self.db.get_version(product_version_id)
        if not version:
            raise DocumentIngestionError("Product version not found.")

        pdf_bytes = file_path.read_bytes()
        return self._store_document(
            product_version_id=product_version_id,
            pdf_bytes=pdf_bytes,
            document_name=document_name or file_path.name,
            document_type=document_type,
            source_url=f"local://{file_path.name}",
        )

    def ingest_from_url(
        self,
        product_version_id: str,
        source_url: str,
        document_type: str = "brochure",
        document_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        version = self.db.get_version(product_version_id)
        if not version:
            raise DocumentIngestionError("Product version not found.")
        product = self.db.get_product_summary(version["product_id"])
        if not product:
            raise DocumentIngestionError("Associated insurance product not found.")
        insurer = self.db.get_insurer(product["insurer_id"])
        allowed_domains = (insurer or {}).get("allowed_domains") or []

        validated_url = self.validate_official_url(source_url, allowed_domains)

        try:
            resp = requests.get(
                validated_url,
                timeout=45,
                headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"},
            )
        except requests.RequestException as exc:
            raise DocumentIngestionError(f"Failed to download official PDF from {validated_url}: {exc}") from exc

        if resp.status_code != 200:
            raise DocumentIngestionError(
                f"Official source returned HTTP {resp.status_code} for {validated_url}."
            )

        pdf_bytes = resp.content
        inferred_name = document_name or Path(urlparse(validated_url).path).name or "official_document.pdf"
        return self._store_document(
            product_version_id=product_version_id,
            pdf_bytes=pdf_bytes,
            document_name=inferred_name,
            document_type=document_type,
            source_url=validated_url,
        )

    def ingest_uploaded_pdf(
        self,
        product_version_id: str,
        pdf_bytes: bytes,
        filename: str,
        document_type: str = "brochure",
        source_url: Optional[str] = None,
    ) -> Dict[str, Any]:
        version = self.db.get_version(product_version_id)
        if not version:
            raise DocumentIngestionError("Product version not found.")

        if source_url and source_url.strip():
            product = self.db.get_product_summary(version["product_id"])
            insurer = self.db.get_insurer(product["insurer_id"]) if product else None
            allowed_domains = (insurer or {}).get("allowed_domains") or []
            source_url = self.validate_official_url(source_url, allowed_domains)
        else:
            source_url = None

        return self._store_document(
            product_version_id=product_version_id,
            pdf_bytes=pdf_bytes,
            document_name=filename or "uploaded_document.pdf",
            document_type=document_type,
            source_url=source_url,
        )

    def _store_document(
        self,
        product_version_id: str,
        pdf_bytes: bytes,
        document_name: str,
        document_type: str,
        source_url: Optional[str],
    ) -> Dict[str, Any]:
        page_count = self.validate_pdf_bytes(pdf_bytes)
        checksum = self.compute_sha256(pdf_bytes)

        existing = self.db.find_document_by_checksum(product_version_id, checksum)
        if existing:
            doc = self.db.get_document(existing["id"]) or existing
            return {**doc, "is_duplicate": True}

        safe_name = self.sanitize_filename(document_name)
        target_dir = self.docs_dir / product_version_id
        target_dir.mkdir(parents=True, exist_ok=True)
        local_path = target_dir / f"{checksum[:12]}_{safe_name}"
        local_path.write_bytes(pdf_bytes)

        doc = self.db.create_document(
            product_version_id=product_version_id,
            document_name=document_name.strip() or safe_name,
            document_type=document_type,
            source_url=source_url,
            local_storage_path=str(local_path),
            checksum=checksum,
            page_count=page_count,
        )
        return {**doc, "is_duplicate": False}

    def load_document_bytes(self, document_id: str) -> Tuple[bytes, Dict[str, Any]]:
        doc = self.db.get_document(document_id)
        if not doc:
            raise DocumentIngestionError("Product document not found.")
        path = Path(doc["local_storage_path"])
        if not path.exists():
            raise DocumentIngestionError("Original PDF file could not be located on disk.")
        return path.read_bytes(), doc

    def extract_pages_with_tables(self, pdf_path: Path, max_pages: int = 45) -> List[Dict[str, Any]]:
        """Extract layout-aware text + tables per 1-based page using BOTH PyMuPDF and pdfplumber."""
        pages_out: List[Dict[str, Any]] = []
        fitz_texts: Dict[int, str] = {}
        if pymupdf is not None:
            try:
                with pymupdf.open(str(pdf_path)) as mdoc:
                    for idx in range(min(len(mdoc), max_pages)):
                        page = mdoc[idx]
                        # sort=True preserves natural reading order across multi-column brochures
                        fitz_texts[idx + 1] = (page.get_text("text", sort=True) or "").strip()
            except Exception as exc:
                logger.warning("PyMuPDF text extraction warning on %s: %s", pdf_path.name, exc)

        plumber_tables: Dict[int, List[str]] = {}
        plumber_texts: Dict[int, str] = {}
        try:
            with pdfplumber.open(str(pdf_path)) as pdf:
                limit = min(len(pdf.pages), max_pages)
                for idx in range(limit):
                    page = pdf.pages[idx]
                    pnum = idx + 1
                    plumber_texts[pnum] = (page.extract_text() or "").strip()
                    t_blocks: List[str] = []
                    try:
                        tables = page.extract_tables() or []
                        for t_idx, tbl in enumerate(tables[:6], start=1):
                            clean_rows = []
                            for row in tbl[:40]:
                                if not row:
                                    continue
                                cells = [" ".join((c or "").split()) for c in row]
                                if any(cells):
                                    clean_rows.append(" | ".join(cells))
                            if clean_rows:
                                t_blocks.append(f"[Table {t_idx}]\n" + "\n".join(clean_rows))
                    except Exception:
                        pass
                    if t_blocks:
                        plumber_tables[pnum] = t_blocks
        except Exception as exc:
            logger.warning("pdfplumber failed on %s (%s); using PyMuPDF/pypdf output.", pdf_path.name, exc)

        all_page_nums = sorted(set(fitz_texts.keys()) | set(plumber_texts.keys()))
        if not all_page_nums:
            reader = PdfReader(str(pdf_path))
            for idx, page in enumerate(reader.pages[:max_pages], start=1):
                txt = (page.extract_text() or "").strip()
                if txt:
                    pages_out.append({"page": idx, "content": txt})
            return pages_out

        for pnum in all_page_nums:
            ft = fitz_texts.get(pnum, "")
            pt = plumber_texts.get(pnum, "")
            # Prefer whichever captured more complete text (PyMuPDF sort=True is usually superior for columns)
            primary_text = ft if len(ft) >= len(pt) * 0.9 else pt
            tables = plumber_tables.get(pnum, [])
            combined = primary_text
            if tables:
                combined = (primary_text + "\n\n" + "\n\n".join(tables)).strip()
            pages_out.append({"page": pnum, "content": combined})

        return pages_out
