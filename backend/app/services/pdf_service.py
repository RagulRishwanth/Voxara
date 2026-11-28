"""ReportLab Dual-PDF Report Generator for Voxara / BELIEF.

Generates two distinct, professionally designed business documents from a single
Gemini meeting analysis (ZERO additional LLM calls):

1. Agent Report (report_type="agent"):
   - Title: BELIEF — CUSTOMER MEETING INTELLIGENCE REPORT
   - Filename: CustomerName_Meeting_XX.pdf
   - Complete internal intelligence: executive summary, lead assessment, profile,
     requirements, preferences/concerns/objections, 2-column evidence table,
     meeting minutes, action plan, WhatsApp follow-up draft, and full Product Discussion
     (Official Product Facts 2-column table + Customer Statements & Feature-Level Reactions
     + AI-Generated Interpretation & Recommended Follow-up).

2. Customer Report (report_type="customer"):
   - Title: BELIEF — PERSONALIZED INSURANCE CONSULTATION SUMMARY
   - Filename: CustomerName_Meeting_XX_Customer.pdf
   - Standalone customer-facing consultation summary: light-blue executive aesthetic,
     consultation overview, customer profile & requirements, preferences & concerns,
     2-column evidence table, customer-appropriate discussion summary & next steps,
     and clean Product Discussion (Official Product Facts 2-column table only).
   - Strictly excludes: lead assessment, internal priorities/recommendations,
     WhatsApp draft, customer statements/feature reactions, transcript evidence,
     AI interpretations, and source document filenames/pages.

Both PDFs:
- Remove the Conversation Transcript section completely (transcripts remain in the app DB).
- Start EVERY major numbered section (01–05) on a fresh page via explicit PageBreak().
- Use Unicode Tamil + English rendering with visual Tamil vowel-sign shaping.
"""

from __future__ import annotations

import io
import logging
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    HRFlowable,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.config.settings import BACKEND_DIR
from app.database.product_db import get_product_db
from app.database.supabase import get_db_repository
from app.schemas.intelligence import CustomerIntelligenceSchema
from app.services.storage_service import StorageService
from app.utils.validation import (
    APPROVAL_STATUS_LABELS,
    EVIDENCE_CLASSIFICATION_LABELS,
    build_report_filename,
    format_inr,
    format_meeting_number,
    mask_email,
    mask_phone,
)

logger = logging.getLogger(__name__)


class PDFGenerationError(RuntimeError):
    """Raised when PDF generation fails."""


# Color Palette — Voxara / BELIEF Executive Design System
NAVY = colors.HexColor("#0C1A2E")
NAVY_LIGHT = colors.HexColor("#1B2D48")
INDIGO = colors.HexColor("#2C5AA0")
ACCENT = colors.HexColor("#2C88D9")
ACCENT_LIGHT = colors.HexColor("#5BB8F2")
ACCENT_SOFT = colors.HexColor("#E3F2FD")
SKY_KICKER = colors.HexColor("#9ADBFB")
BG_SOFT = colors.HexColor("#F4F8FD")
BORDER = colors.HexColor("#DCE8F5")
TEXT_DARK = colors.HexColor("#0C1A2E")
TEXT_MUTED = colors.HexColor("#526580")
TEXT_LIGHT = colors.HexColor("#6B7B93")
GREEN = colors.HexColor("#1FA974")
GREEN_BG = colors.HexColor("#E0F6EC")
AMBER = colors.HexColor("#C77807")
AMBER_BG = colors.HexColor("#FFF3DC")
RED = colors.HexColor("#B91C1C")
RED_BG = colors.HexColor("#FEE2E2")
WHITE = colors.white

AGENT_REPORT_TITLE_SUFFIX = "CUSTOMER MEETING INTELLIGENCE REPORT"
CUSTOMER_REPORT_TITLE_SUFFIX = "PERSONALIZED INSURANCE CONSULTATION SUMMARY"

# Frame-safe content width for A4 (210mm - 32mm margins = 178mm; inner frame = 173.76mm -> 172mm safe)
CONTENT_WIDTH = 172 * mm

_FONTS_REGISTERED = False
_FONT_REGULAR = "Helvetica"
_FONT_BOLD = "Helvetica-Bold"
_FONT_TAMIL = "Helvetica"


def _register_unicode_fonts() -> Tuple[str, str, str]:
    """Register full Latin + Unicode fonts and a separate Tamil font for Linux/Docker & Windows.

    IMPORTANT: NotoSansTamil-Regular.ttf contains Tamil + digits/punctuation ONLY (no Latin A-Z glyphs).
    On Linux/Docker we therefore register NotoSans-Regular/Bold (or DejaVuSans) as the primary font
    and NotoSansTamil (or Lohit-Tamil) strictly for inline Tamil Unicode runs.
    """
    global _FONTS_REGISTERED, _FONT_REGULAR, _FONT_BOLD, _FONT_TAMIL
    if _FONTS_REGISTERED:
        return _FONT_REGULAR, _FONT_BOLD, _FONT_TAMIL

    bundled_dir = BACKEND_DIR / "fonts"

    # 1. Windows unified Latin + Tamil font (Nirmala UI)
    win_nirmala = Path("C:/Windows/Fonts/Nirmala.ttc")
    if win_nirmala.exists():
        try:
            pdfmetrics.registerFont(TTFont("VoxaraUnicode", str(win_nirmala), subfontIndex=0))
            _FONT_REGULAR = "VoxaraUnicode"
            _FONT_TAMIL = "VoxaraUnicode"
            try:
                pdfmetrics.registerFont(TTFont("VoxaraUnicodeBold", str(win_nirmala), subfontIndex=1))
                _FONT_BOLD = "VoxaraUnicodeBold"
            except Exception:
                _FONT_BOLD = "VoxaraUnicode"
            pdfmetrics.registerFontFamily(
                "VoxaraUnicode",
                normal=_FONT_REGULAR,
                bold=_FONT_BOLD,
                italic=_FONT_REGULAR,
                boldItalic=_FONT_BOLD,
            )
            logger.info("Registered unified Latin+Tamil font from %s", win_nirmala)
            _FONTS_REGISTERED = True
            return _FONT_REGULAR, _FONT_BOLD, _FONT_TAMIL
        except Exception as exc:
            logger.warning("Could not load %s: %s", win_nirmala, exc)

    # 2. Linux / Docker primary Latin + Unicode font (Noto Sans or DejaVu Sans)
    latin_candidates = [
        (
            Path("/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf"),
            Path("/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf"),
        ),
        (
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        ),
    ]
    for reg_path, bold_path in latin_candidates:
        if not reg_path.exists():
            continue
        try:
            pdfmetrics.registerFont(TTFont("VoxaraSans", str(reg_path)))
            _FONT_REGULAR = "VoxaraSans"
            if bold_path.exists():
                pdfmetrics.registerFont(TTFont("VoxaraSansBold", str(bold_path)))
                _FONT_BOLD = "VoxaraSansBold"
            else:
                _FONT_BOLD = "VoxaraSans"
            pdfmetrics.registerFontFamily(
                "VoxaraSans",
                normal=_FONT_REGULAR,
                bold=_FONT_BOLD,
                italic=_FONT_REGULAR,
                boldItalic=_FONT_BOLD,
            )
            logger.info("Registered PDF Latin/Unicode font from %s", reg_path)
            break
        except Exception as exc:
            logger.warning("Could not load Latin font %s: %s", reg_path, exc)

    # 3. Dedicated Tamil script font for inline Tamil runs inside Linux/Docker
    tamil_candidates = [
        bundled_dir / "NotoSansTamil-Regular.ttf",
        Path("/usr/share/fonts/truetype/noto/NotoSansTamil-Regular.ttf"),
        Path("/usr/share/fonts/truetype/lohit-tamil/Lohit-Tamil.ttf"),
    ]
    _FONT_TAMIL = _FONT_REGULAR
    for tamil_path in tamil_candidates:
        if not tamil_path.exists():
            continue
        try:
            pdfmetrics.registerFont(TTFont("VoxaraTamil", str(tamil_path)))
            _FONT_TAMIL = "VoxaraTamil"
            logger.info("Registered PDF Tamil font from %s", tamil_path)
            break
        except Exception as exc:
            logger.warning("Could not load Tamil font %s: %s", tamil_path, exc)

    _FONTS_REGISTERED = True
    return _FONT_REGULAR, _FONT_BOLD, _FONT_TAMIL


def _shape_tamil_visual(text: str) -> str:
    """Reorder Tamil pre-base and two-part vowel signs for crisp visual rendering in ReportLab."""
    left_matras = {"\u0bc6", "\u0bc7", "\u0bc8"}
    split_matras = {
        "\u0bca": ("\u0bc6", "\u0bbe"),
        "\u0bcb": ("\u0bc7", "\u0bbe"),
        "\u0bcc": ("\u0bc6", "\u0bd7"),
    }
    out: List[str] = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if "\u0b95" <= ch <= "\u0bb9" and i + 1 < n:
            nxt = text[i + 1]
            if nxt in left_matras:
                out.append(nxt)
                out.append(ch)
                i += 2
                continue
            if nxt in split_matras:
                pre, post = split_matras[nxt]
                out.append(pre)
                out.append(ch)
                out.append(post)
                i += 2
                continue
        out.append(ch)
        i += 1
    return "".join(out)


def _chunk_long_text(text: str, max_chars: int = 460) -> List[str]:
    """Split long text blocks into page-safe chunks so ReportLab tables always split cleanly."""
    cleaned = (text or "").strip()
    if not cleaned:
        return ["Not available."]

    chunks: List[str] = []
    for raw_para in cleaned.splitlines():
        para = raw_para.strip()
        if not para:
            continue
        if len(para) <= max_chars:
            chunks.append(para)
            continue

        remaining = para
        while len(remaining) > max_chars:
            window = remaining[:max_chars]
            split_at = -1
            for sep in (". ", "? ", "! ", "। ", "; ", ", "):
                pos = window.rfind(sep)
                if pos >= max_chars // 2:
                    split_at = pos + len(sep)
                    break
            if split_at == -1:
                pos = window.rfind(" ")
                split_at = pos + 1 if pos > max_chars // 3 else max_chars
            part = remaining[:split_at].strip()
            if part:
                chunks.append(part)
            remaining = remaining[split_at:].strip()
        if remaining:
            chunks.append(remaining)

    return chunks or ["Not available."]


_TAMIL_RUN_RE = re.compile(r"([\u0b80-\u0bff]+)")


def _esc(val: Optional[Any], fallback: str = "Not provided", shape_tamil: bool = True) -> str:
    if val is None:
        return escape(fallback)
    text = str(val).strip()
    if not text:
        return escape(fallback)
    has_tamil = any("\u0b80" <= c <= "\u0bff" for c in text)
    if shape_tamil and has_tamil:
        text = _shape_tamil_visual(text)
    escaped = escape(text).replace("\n", "<br/>")
    if has_tamil and _FONT_TAMIL != _FONT_REGULAR:
        escaped = _TAMIL_RUN_RE.sub(rf'<font name="{_FONT_TAMIL}">\1</font>', escaped)
    return escaped


def _format_date(iso_str: Optional[str]) -> str:
    if not iso_str:
        return datetime.now().strftime("%d %B %Y")
    try:
        dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
        return dt.strftime("%d %B %Y, %I:%M %p")
    except Exception:
        return str(iso_str)


def _format_date_day(iso_str: Optional[str]) -> str:
    if not iso_str:
        return datetime.now().strftime("%d %B %Y")
    try:
        dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
        return dt.strftime("%d %B %Y")
    except Exception:
        return str(iso_str)


def _format_duration(seconds: Optional[int]) -> str:
    if not seconds:
        return "Not recorded"
    mins, secs = divmod(int(seconds), 60)
    if mins == 0:
        return f"{secs}s"
    return f"{mins}m {secs:02d}s"


def _intent_colors(level: Optional[str]) -> Tuple[colors.Color, colors.Color]:
    lvl = (level or "low").lower()
    if lvl == "high":
        return GREEN, GREEN_BG
    if lvl == "medium":
        return AMBER, AMBER_BG
    return RED, RED_BG


def _format_evidence_field(field_name: str) -> str:
    """Format dot-path field names cleanly (e.g. 'customer_profile.age' -> 'Customer profile › age')."""
    cleaned = (field_name or "").replace(".", " › ").replace("_", " ").strip()
    if not cleaned:
        return "Consultation detail"
    return cleaned[0].upper() + cleaned[1:]


class _NumberedCanvas:
    """Factory creating ReportLab Canvas subclass with branded header & dynamically calculated page counts."""

    @staticmethod
    def build(
        regular_font: str,
        bold_font: str,
        header_title: str,
        header_right_label: str,
        footer_left_label: str,
        is_customer: bool = False,
    ):
        from reportlab.pdfgen import canvas as rl_canvas

        class VoxaraCanvas(rl_canvas.Canvas):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                self._saved_page_states = []

            def showPage(self):
                self._saved_page_states.append(dict(self.__dict__))
                self._startPage()

            def save(self):
                total_pages = len(self._saved_page_states)
                for page_num, state in enumerate(self._saved_page_states, start=1):
                    self.__dict__.update(state)
                    self._draw_chrome(page_num, total_pages)
                    super().showPage()
                super().save()

            def _draw_chrome(self, page_num: int, total_pages: int):
                width, height = A4
                self.saveState()
                if page_num > 1:
                    # Subtle top accent bar for Customer PDF; crisp Navy/Blue bar for Agent PDF
                    self.setFillColor(ACCENT if is_customer else NAVY)
                    self.rect(0, height - 2.2 * mm, width, 2.2 * mm, stroke=0, fill=1)

                    self.setFillColor(ACCENT if is_customer else NAVY)
                    self.setFont(bold_font, 8.2)
                    self.drawString(16 * mm, height - 11.5 * mm, "VOXARA")
                    self.setFillColor(ACCENT_LIGHT if is_customer else ACCENT)
                    self.drawString(31.5 * mm, height - 11.5 * mm, "|")
                    self.setFillColor(TEXT_MUTED)
                    self.setFont(regular_font, 7.8)
                    self.drawString(35 * mm, height - 11.5 * mm, header_title)
                    self.drawRightString(width - 16 * mm, height - 11.5 * mm, header_right_label[:42])
                    self.setStrokeColor(BORDER)
                    self.setLineWidth(0.6)
                    self.line(16 * mm, height - 14.5 * mm, width - 16 * mm, height - 14.5 * mm)

                # Consistent Footer on EVERY page
                self.setStrokeColor(BORDER)
                self.setLineWidth(0.6)
                self.line(16 * mm, 14.5 * mm, width - 16 * mm, 14.5 * mm)
                self.setFont(regular_font, 7.8)
                self.setFillColor(TEXT_LIGHT)
                self.drawString(16 * mm, 9.5 * mm, footer_left_label)
                self.drawRightString(width - 16 * mm, 9.5 * mm, f"Page {page_num} of {total_pages}")
                self.restoreState()

        return VoxaraCanvas


class PDFService:
    def __init__(self) -> None:
        self.db = get_db_repository()
        self.storage = StorageService()

    def build_pdf_bytes(
        self,
        customer: Dict[str, Any],
        meeting: Dict[str, Any],
        intelligence_data: Dict[str, Any],
        transcript: Optional[Dict[str, Any]] = None,
        agent_details: Optional[Dict[str, Any]] = None,
        agent_approved: bool = False,
        approval_status: Optional[str] = None,
        privacy_mode: str = "internal",
        product_mentions: Optional[List[Dict[str, Any]]] = None,
        official_product_records: Optional[List[Dict[str, Any]]] = None,
        report_type: str = "agent",
    ) -> bytes:
        """Render either the Agent Report or Customer Report from the same structured meeting data.

        ZERO LLM calls are made here. Both PDFs enforce:
        - Explicit PageBreak() before every major numbered section (01–05).
        - Two-column Supporting Transcript Evidence table (Extracted Field | Evidence Classification).
        - Section 05 titled 'PRODUCT DISCUSSION' with two-column Official Product Facts (Category | Policy Details).
        - Complete removal of the Conversation Transcript section.
        """
        try:
            intel = CustomerIntelligenceSchema.model_validate(intelligence_data)
        except Exception as exc:
            raise PDFGenerationError(f"Cannot generate PDF from invalid intelligence data: {exc}") from exc

        is_customer = report_type == "customer"
        reg_font, bold_font, tamil_font = _register_unicode_fonts()
        styles = self._build_styles(reg_font, bold_font, tamil_font)

        customer_name = customer.get("name") or intel.customer_profile.name or "Valued Customer"
        meeting_num = int(meeting.get("meeting_number") or 1)
        meeting_num_str = format_meeting_number(meeting_num)
        meeting_label = f"Meeting {meeting_num_str}"
        insurance_category = intel.insurance_requirements.insurance_type or "Insurance Advisory"
        meeting_date_str = _format_date_day(meeting.get("meeting_date")) if is_customer else _format_date(meeting.get("meeting_date"))
        duration_str = _format_duration(meeting.get("duration_seconds"))
        budget_str = format_inr(intel.insurance_requirements.annual_budget_inr)
        intent_level = (intel.buying_intent.level or "low").upper()
        priority_level = (intel.recommended_next_action.priority or "medium").upper()
        intent_fg, intent_bg = _intent_colors(intel.buying_intent.level)
        prio_fg, prio_bg = _intent_colors(intel.recommended_next_action.priority)

        eff_approval_key = approval_status or ("approved" if agent_approved else "pending_advisor_review")
        approval_label = APPROVAL_STATUS_LABELS.get(eff_approval_key, "Pending Advisor Review")
        is_shareable = privacy_mode == "shareable"

        raw_phone = customer.get("phone")
        raw_email = customer.get("email")
        display_phone = mask_phone(raw_phone) if is_shareable else (raw_phone or "Not provided")
        display_email = mask_email(raw_email) if is_shareable else (raw_email or "Not provided")

        agent_name = (agent_details or {}).get("agent_name") or "Assigned Insurance Advisor"
        agency_name = ((agent_details or {}).get("agency_name") or "").strip() or "Insurance Advisory"
        agency_upper = agency_name.upper()
        agent_phone = (agent_details or {}).get("agent_phone")
        agent_email = (agent_details or {}).get("agent_email")
        agent_contact = "  |  ".join([x for x in [agent_phone, agent_email] if x]) or "Available on request"

        agent_report_title = f"{agency_upper} — {AGENT_REPORT_TITLE_SUFFIX}"
        customer_report_title = f"{agency_upper} — {CUSTOMER_REPORT_TITLE_SUFFIX}"
        doc_title = customer_report_title if is_customer else agent_report_title
        header_title = (
            f"{agency_upper} — CONSULTATION SUMMARY"
            if is_customer
            else f"{agency_upper} — AGENT INTELLIGENCE REPORT"
        )
        footer_left = (
            f"Voxara  •  {agency_name}  •  Personalized Consultation Summary"
            if is_customer
            else f"Voxara  •  {agency_name}  •  Internal Agent Report  •  Status: {approval_label}"
        )

        buffer = io.BytesIO()
        doc = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            leftMargin=16 * mm,
            rightMargin=16 * mm,
            topMargin=20 * mm,
            bottomMargin=20 * mm,
            title=doc_title,
            author="Voxara",
            subject=f"{customer_name} — {meeting_label}",
        )

        story: List[Any] = []

        # =====================================================================
        # COVER PAGE (PAGE 1 — SEPARATE COVER)
        # =====================================================================
        if is_customer:
            story.extend(
                self._build_customer_cover(
                    customer_name=customer_name,
                    meeting_label=meeting_label,
                    meeting_title=meeting.get("title") or "Insurance Consultation",
                    meeting_date_str=meeting_date_str,
                    insurance_category=insurance_category,
                    agent_name=agent_name,
                    agency_name=agency_name,
                    agent_contact=agent_contact,
                    styles=styles,
                )
            )
        else:
            story.extend(
                self._build_agent_cover(
                    report_title=agent_report_title,
                    customer_name=customer_name,
                    meeting_label=meeting_label,
                    meeting_title=meeting.get("title") or "Insurance Consultation",
                    meeting_date_str=meeting_date_str,
                    insurance_category=insurance_category,
                    duration_str=duration_str,
                    intent_level=intent_level,
                    intent_fg=intent_fg,
                    agent_name=agent_name,
                    agency_name=agency_name,
                    agent_contact=agent_contact,
                    approval_label=approval_label,
                    is_shareable=is_shareable,
                    styles=styles,
                )
            )

        # =====================================================================
        # SECTION 01 — STARTS ON A NEW PAGE
        # =====================================================================
        story.append(PageBreak())
        if is_customer:
            story.extend(
                self._build_section_01_customer(
                    customer_name=customer_name,
                    meeting_label=meeting_label,
                    intel=intel,
                    budget_str=budget_str,
                    styles=styles,
                )
            )
        else:
            story.extend(
                self._build_section_01_agent(
                    customer_name=customer_name,
                    meeting_label=meeting_label,
                    intel=intel,
                    budget_str=budget_str,
                    intent_level=intent_level,
                    priority_level=priority_level,
                    intent_fg=intent_fg,
                    intent_bg=intent_bg,
                    prio_fg=prio_fg,
                    prio_bg=prio_bg,
                    styles=styles,
                )
            )

        # =====================================================================
        # SECTION 02 — CUSTOMER PROFILE & INSURANCE REQUIREMENTS (NEW PAGE)
        # =====================================================================
        story.append(PageBreak())
        story.extend(
            self._build_section_02(
                customer=customer,
                intel=intel,
                display_phone=display_phone,
                display_email=display_email,
                budget_str=budget_str,
                is_customer=is_customer,
                is_shareable=is_shareable,
                styles=styles,
            )
        )

        # =====================================================================
        # SECTION 03 — CUSTOMER INTELLIGENCE & EVIDENCE (NEW PAGE)
        # Two-column Supporting Transcript Evidence table in BOTH PDFs
        # =====================================================================
        story.append(PageBreak())
        story.extend(
            self._build_section_03(
                intel=intel,
                is_customer=is_customer,
                styles=styles,
            )
        )

        # =====================================================================
        # SECTION 04 — MEETING MINUTES & NEXT STEPS (NEW PAGE)
        # Agent PDF retains WhatsApp Draft & internal plan; Customer PDF excludes them
        # =====================================================================
        story.append(PageBreak())
        if is_customer:
            story.extend(
                self._build_section_04_customer(
                    intel=intel,
                    budget_str=budget_str,
                    product_mentions=product_mentions or [],
                    styles=styles,
                )
            )
        else:
            story.extend(
                self._build_section_04_agent(
                    intel=intel,
                    budget_str=budget_str,
                    priority_level=priority_level,
                    styles=styles,
                )
            )

        # =====================================================================
        # SECTION 05 — PRODUCT DISCUSSION (NEW PAGE)
        # Renamed heading, 'Official Product Facts', 2-column Category | Policy Details
        # Customer PDF excludes reactions, transcript excerpts & AI interpretations
        # =====================================================================
        story.append(PageBreak())
        story.extend(
            self._build_section_05_product_discussion(
                product_mentions=product_mentions or [],
                official_product_records=official_product_records or [],
                is_customer=is_customer,
                styles=styles,
            )
        )

        # NOTE (Part 5): Section 06 (Conversation Transcript) is deliberately omitted from BOTH PDFs.
        # Full transcripts remain preserved in the database and accessible in the Voxara web app.

        try:
            doc.build(
                story,
                canvasmaker=_NumberedCanvas.build(
                    regular_font=reg_font,
                    bold_font=bold_font,
                    header_title=header_title,
                    header_right_label=f"{customer_name} — {meeting_label}",
                    footer_left_label=footer_left,
                    is_customer=is_customer,
                ),
            )
            return buffer.getvalue()
        except Exception as exc:
            raise PDFGenerationError(f"ReportLab failed while building {report_type} PDF: {exc}") from exc

    # =========================================================================
    # STORAGE & DUAL-GENERATION ORCHESTRATION (ZERO EXTRA LLM CALLS)
    # =========================================================================
    def _load_meeting_context(self, meeting_id: str) -> Tuple[Dict[str, Any], Dict[str, Any], Dict[str, Any], Optional[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
        meeting = self.db.get_meeting(meeting_id)
        if not meeting:
            raise PDFGenerationError("Meeting not found.")

        customer = self.db.get_customer(meeting["customer_id"])
        if not customer:
            raise PDFGenerationError("Associated customer not found.")

        intel_row = self.db.get_intelligence(meeting_id)
        if not intel_row or not intel_row.get("structured_json"):
            raise PDFGenerationError(
                "Meeting intelligence is not available yet. Run AI analysis before generating the PDF report."
            )

        transcript_row = self.db.get_transcript(meeting_id)
        pdb = get_product_db()
        product_mentions = pdb.get_meeting_product_analysis(meeting_id)
        official_records: List[Dict[str, Any]] = []
        seen_pids = set()
        for m in product_mentions:
            pid = m["product_id"]
            if pid in seen_pids:
                continue
            seen_pids.add(pid)
            rec = pdb.assemble_complete_product_record(
                pid, version_id=m.get("product_version_id"), require_approved=False
            )
            if rec:
                official_records.append(rec)

        return meeting, customer, intel_row, transcript_row, product_mentions, official_records

    def generate_and_store_report(
        self,
        meeting_id: str,
        agent_details: Optional[Dict[str, Any]] = None,
        privacy_mode: Optional[str] = None,
        report_type: str = "agent",
    ) -> Dict[str, Any]:
        """Generate and store either the Agent PDF or the Customer PDF for a meeting."""
        eff_type = "customer" if report_type == "customer" else "agent"
        eff_privacy = privacy_mode or ("shareable" if eff_type == "customer" else "internal")

        meeting, customer, intel_row, transcript_row, product_mentions, official_records = self._load_meeting_context(meeting_id)
        # Resolve the meeting owner's advisor profile automatically if agent_details is missing/partial
        resolved_agent = dict(agent_details or {})
        if meeting.get("agent_id") and (not resolved_agent.get("agency_name") or not resolved_agent.get("agent_name")):
            dev_user = self.db.get_dev_user_by_id(meeting["agent_id"]) if hasattr(self.db, "get_dev_user_by_id") else None
            if dev_user:
                resolved_agent.setdefault("agent_name", dev_user.get("full_name"))
                resolved_agent.setdefault("agency_name", dev_user.get("agency_name"))
                resolved_agent.setdefault("agent_phone", dev_user.get("phone"))
                resolved_agent.setdefault("agent_email", dev_user.get("email"))
        meeting_num = int(meeting.get("meeting_number") or 1)
        approval_status = intel_row.get("approval_status") or (
            "approved" if intel_row.get("agent_approved") else "pending_advisor_review"
        )
        filename = build_report_filename(customer.get("name"), meeting_num, report_type=eff_type)

        pdf_bytes = self.build_pdf_bytes(
            customer=customer,
            meeting=meeting,
            intelligence_data=intel_row["structured_json"],
            transcript=transcript_row,
            agent_details=resolved_agent,
            agent_approved=bool(intel_row.get("agent_approved")),
            approval_status=approval_status,
            privacy_mode=eff_privacy,
            product_mentions=product_mentions,
            official_product_records=official_records,
            report_type=eff_type,
        )

        # Distinct storage path per (meeting_id, report_type, privacy_mode)
        storage_path = self.storage.save_report_pdf(meeting_id, f"{eff_type}_{eff_privacy}", pdf_bytes)
        report_row = self.db.upsert_meeting_report(
            meeting_id=meeting_id,
            customer_id=meeting["customer_id"],
            meeting_number=meeting_num,
            filename=filename,
            storage_path=storage_path,
            approval_status=approval_status,
            privacy_mode=eff_privacy,
            file_size_bytes=len(pdf_bytes),
            status="ready",
            report_type=eff_type,
        )
        return report_row

    def generate_both_reports(
        self,
        meeting_id: str,
        agent_details: Optional[Dict[str, Any]] = None,
        agent_privacy_mode: str = "internal",
        customer_privacy_mode: str = "shareable",
    ) -> Dict[str, Any]:
        """Generate BOTH Agent PDF and Customer PDF from the same structured meeting analysis.

        Fault-isolated: if one PDF fails, the other successful report is still persisted and returned.
        """
        result: Dict[str, Any] = {
            "agent_report": None,
            "customer_report": None,
            "errors": {},
        }

        try:
            result["agent_report"] = self.generate_and_store_report(
                meeting_id=meeting_id,
                agent_details=agent_details,
                privacy_mode=agent_privacy_mode,
                report_type="agent",
            )
        except Exception as exc:
            logger.error("Agent PDF generation failed for meeting %s: %s", meeting_id, exc)
            result["errors"]["agent"] = str(exc)

        try:
            result["customer_report"] = self.generate_and_store_report(
                meeting_id=meeting_id,
                agent_details=agent_details,
                privacy_mode=customer_privacy_mode,
                report_type="customer",
            )
        except Exception as exc:
            logger.error("Customer PDF generation failed for meeting %s: %s", meeting_id, exc)
            result["errors"]["customer"] = str(exc)

        return result

    # =========================================================================
    # COVER PAGES
    # =========================================================================
    def _build_agent_cover(
        self,
        report_title: str,
        customer_name: str,
        meeting_label: str,
        meeting_title: str,
        meeting_date_str: str,
        insurance_category: str,
        duration_str: str,
        intent_level: str,
        intent_fg: colors.Color,
        agent_name: str,
        agency_name: str,
        agent_contact: str,
        approval_label: str,
        is_shareable: bool,
        styles: Dict[str, ParagraphStyle],
    ) -> List[Any]:
        hero_tbl = Table(
            [
                [Paragraph(f"VOXARA  •  INTERNAL AGENT INTELLIGENCE  •  {meeting_label.upper()}", styles["cover_kicker"])],
                [Paragraph(_esc(report_title), styles["cover_title"])],
                [Paragraph(f"{_esc(customer_name)}  —  {meeting_label}  •  {_esc(meeting_title)}", styles["cover_subtitle"])],
            ],
            colWidths=[CONTENT_WIDTH],
        )
        hero_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), NAVY),
                    ("LINEBELOW", (0, -1), (-1, -1), 4, ACCENT),
                    ("TOPPADDING", (0, 0), (-1, 0), 22),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
                    ("TOPPADDING", (0, 1), (-1, 1), 2),
                    ("BOTTOMPADDING", (0, 1), (-1, 1), 8),
                    ("TOPPADDING", (0, 2), (-1, 2), 0),
                    ("BOTTOMPADDING", (0, 2), (-1, 2), 22),
                    ("LEFTPADDING", (0, 0), (-1, -1), 16),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 16),
                ]
            )
        )

        cover_rows = [
            [Paragraph("CUSTOMER NAME", styles["meta_label"]), Paragraph(_esc(customer_name), styles["meta_value_lg"])],
            [Paragraph("MEETING NUMBER", styles["meta_label"]), Paragraph(f"<b>{meeting_label}</b>", styles["meta_value"])],
            [Paragraph("MEETING TITLE", styles["meta_label"]), Paragraph(_esc(meeting_title), styles["meta_value"])],
            [Paragraph("MEETING DATE", styles["meta_label"]), Paragraph(_esc(meeting_date_str), styles["meta_value"])],
            [Paragraph("INSURANCE CATEGORY", styles["meta_label"]), Paragraph(_esc(insurance_category), styles["meta_value"])],
            [Paragraph("RECORDING DURATION", styles["meta_label"]), Paragraph(_esc(duration_str), styles["meta_value"])],
            [Paragraph("BUYING INTENT", styles["meta_label"]), Paragraph(f'<font color="{intent_fg.hexval()}"><b>{intent_level}</b></font>', styles["meta_value"])],
            [Paragraph("INSURANCE ADVISOR", styles["meta_label"]), Paragraph(_esc(f"{agent_name} ({agency_name})"), styles["meta_value"])],
            [Paragraph("ADVISOR CONTACT", styles["meta_label"]), Paragraph(_esc(agent_contact), styles["meta_value"])],
            [Paragraph("APPROVAL STATUS", styles["meta_label"]), Paragraph(f"<b>{escape(approval_label)}</b>", styles["meta_value"])],
            [
                Paragraph("DOCUMENT AUDIENCE", styles["meta_label"]),
                Paragraph(
                    "Internal Agent Report (Contact Masked)" if is_shareable else "Internal Agent Report — Confidential Advisory Copy",
                    styles["meta_value"],
                ),
            ],
        ]
        cover_tbl = Table(cover_rows, colWidths=[48 * mm, 124 * mm])
        cover_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), BG_SOFT),
                    ("BOX", (0, 0), (-1, -1), 0.75, BORDER),
                    ("LINEBELOW", (0, 0), (-1, -2), 0.5, BORDER),
                    ("TOPPADDING", (0, 0), (-1, -1), 7),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                    ("LEFTPADDING", (0, 0), (-1, -1), 11),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 11),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ]
            )
        )

        notice = (
            "This internal intelligence document is prepared exclusively for advisor review. "
            "All insights are grounded in this consultation and official policy references. "
            f"Current approval status: {approval_label}. Do not share this internal copy directly with the customer — use the Customer Consultation Summary PDF instead."
        )
        return [
            hero_tbl,
            Spacer(1, 9 * mm),
            cover_tbl,
            Spacer(1, 9 * mm),
            self._callout_box("INTERNAL GOVERNANCE & ADVISORY NOTICE", notice, styles, accent=ACCENT),
        ]

    def _build_customer_cover(
        self,
        customer_name: str,
        meeting_label: str,
        meeting_title: str,
        meeting_date_str: str,
        insurance_category: str,
        agent_name: str,
        agency_name: str,
        agent_contact: str,
        styles: Dict[str, ParagraphStyle],
    ) -> List[Any]:
        """Clean, inviting light-blue executive cover tailored for customers."""
        hero_tbl = Table(
            [
                [Paragraph(f"VOXARA  •  {_esc(agency_name.upper())}", styles["cust_cover_kicker"])],
                [Paragraph("Personalized Insurance Consultation Summary", styles["cust_cover_title"])],
                [Paragraph(f"Prepared exclusively for <b>{_esc(customer_name)}</b>  •  {meeting_label}", styles["cust_cover_subtitle"])],
            ],
            colWidths=[CONTENT_WIDTH],
        )
        hero_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), ACCENT_SOFT),
                    ("LINEABOVE", (0, 0), (-1, 0), 4, ACCENT),
                    ("BOX", (0, 0), (-1, -1), 0.75, BORDER),
                    ("TOPPADDING", (0, 0), (-1, 0), 24),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
                    ("TOPPADDING", (0, 1), (-1, 1), 2),
                    ("BOTTOMPADDING", (0, 1), (-1, 1), 8),
                    ("TOPPADDING", (0, 2), (-1, 2), 0),
                    ("BOTTOMPADDING", (0, 2), (-1, 2), 24),
                    ("LEFTPADDING", (0, 0), (-1, -1), 18),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 18),
                ]
            )
        )

        meta_rows = [
            [Paragraph("PREPARED FOR", styles["meta_label"]), Paragraph(_esc(customer_name), styles["meta_value_lg"])],
            [Paragraph("CONSULTATION REFERENCE", styles["meta_label"]), Paragraph(f"<b>{meeting_label}</b> — {_esc(meeting_title)}", styles["meta_value"])],
            [Paragraph("CONSULTATION DATE", styles["meta_label"]), Paragraph(_esc(meeting_date_str), styles["meta_value"])],
            [Paragraph("INSURANCE FOCUS", styles["meta_label"]), Paragraph(_esc(insurance_category), styles["meta_value"])],
            [Paragraph("YOUR ADVISOR", styles["meta_label"]), Paragraph(_esc(f"{agent_name} — {agency_name}"), styles["meta_value"])],
            [Paragraph("ADVISOR CONTACT", styles["meta_label"]), Paragraph(_esc(agent_contact), styles["meta_value"])],
        ]
        meta_tbl = Table(meta_rows, colWidths=[48 * mm, 124 * mm])
        meta_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), WHITE),
                    ("BOX", (0, 0), (-1, -1), 0.75, BORDER),
                    ("LINEBELOW", (0, 0), (-1, -2), 0.5, BORDER),
                    ("TOPPADDING", (0, 0), (-1, -1), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
                    ("LEFTPADDING", (0, 0), (-1, -1), 12),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 12),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ]
            )
        )

        welcome_note = (
            f"Thank you for taking the time to discuss your family's insurance priorities with {agent_name}. "
            "This summary captures your stated requirements, the insurance plans we reviewed together, key policy benefits, "
            "and the next steps toward preparing an official personalized quotation for your review."
        )

        return [
            hero_tbl,
            Spacer(1, 10 * mm),
            meta_tbl,
            Spacer(1, 10 * mm),
            self._callout_box("ABOUT THIS CONSULTATION SUMMARY", welcome_note, styles, accent=ACCENT),
        ]

    # =========================================================================
    # SECTION 01 — EXECUTIVE SUMMARY / CONSULTATION OVERVIEW
    # =========================================================================
    def _build_section_01_agent(
        self,
        customer_name: str,
        meeting_label: str,
        intel: CustomerIntelligenceSchema,
        budget_str: str,
        intent_level: str,
        priority_level: str,
        intent_fg: colors.Color,
        intent_bg: colors.Color,
        prio_fg: colors.Color,
        prio_bg: colors.Color,
        styles: Dict[str, ParagraphStyle],
    ) -> List[Any]:
        kpi_data = [
            [
                Paragraph("INSURANCE NEED", styles["kpi_label"]),
                Paragraph("ANNUAL BUDGET", styles["kpi_label"]),
                Paragraph("BUYING INTENT", styles["kpi_label"]),
                Paragraph("ACTION PRIORITY", styles["kpi_label"]),
            ],
            [
                Paragraph(_esc(intel.insurance_requirements.insurance_type, "Not specified"), styles["kpi_value"]),
                Paragraph(_esc(budget_str), styles["kpi_value"]),
                Paragraph(f'<font color="{intent_fg.hexval()}"><b>{intent_level}</b></font>', styles["kpi_value"]),
                Paragraph(f'<font color="{prio_fg.hexval()}"><b>{priority_level}</b></font>', styles["kpi_value"]),
            ],
        ]
        kpi_tbl = Table(kpi_data, colWidths=[46 * mm, 42 * mm, 42 * mm, 42 * mm])
        kpi_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                    ("BACKGROUND", (0, 1), (1, 1), BG_SOFT),
                    ("BACKGROUND", (2, 1), (2, 1), intent_bg),
                    ("BACKGROUND", (3, 1), (3, 1), prio_bg),
                    ("BOX", (0, 0), (-1, -1), 0.75, BORDER),
                    ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER),
                    ("TOPPADDING", (0, 0), (-1, -1), 7),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 7.5),
                    ("LEFTPADDING", (0, 0), (-1, -1), 8),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ]
            )
        )

        lead_assessment = (
            f"<b>Lead Qualification ({intent_level} Intent):</b> "
            f"{_esc(intel.buying_intent.reason, 'Based on explicit discussion during this meeting.')}"
        )
        return [
            KeepTogether(
                [
                    *self._section_header(
                        "01",
                        "EXECUTIVE SUMMARY & LEAD ASSESSMENT",
                        f"Commercial overview for {customer_name} — {meeting_label}",
                        styles,
                        is_customer=False,
                    ),
                    kpi_tbl,
                ]
            ),
            Spacer(1, 6 * mm),
            Paragraph("Meeting Overview", styles["sub_heading"]),
            Paragraph(_esc(intel.meeting_summary, "No meeting summary available."), styles["tamil_body"]),
            Spacer(1, 5 * mm),
            self._callout_box("LEAD ASSESSMENT", lead_assessment, styles, accent=intent_fg, is_html=True),
        ]

    def _build_section_01_customer(
        self,
        customer_name: str,
        meeting_label: str,
        intel: CustomerIntelligenceSchema,
        budget_str: str,
        styles: Dict[str, ParagraphStyle],
    ) -> List[Any]:
        """Customer-facing overview: NO lead assessment, NO buying intent, NO action priority."""
        kpi_data = [
            [
                Paragraph("INSURANCE FOCUS", styles["cust_kpi_label"]),
                Paragraph("DISCUSSED COVERAGE", styles["cust_kpi_label"]),
                Paragraph("INDICATIVE ANNUAL BUDGET", styles["cust_kpi_label"]),
            ],
            [
                Paragraph(_esc(intel.insurance_requirements.insurance_type, "Health Insurance"), styles["kpi_value"]),
                Paragraph(_esc(intel.insurance_requirements.coverage_requirement, "To be finalized"), styles["kpi_value"]),
                Paragraph(_esc(budget_str), styles["kpi_value"]),
            ],
        ]
        kpi_tbl = Table(kpi_data, colWidths=[60 * mm, 58 * mm, 54 * mm])
        kpi_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), ACCENT_SOFT),
                    ("BACKGROUND", (0, 1), (-1, 1), WHITE),
                    ("BOX", (0, 0), (-1, -1), 0.75, BORDER),
                    ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER),
                    ("TOPPADDING", (0, 0), (-1, -1), 8),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                    ("LEFTPADDING", (0, 0), (-1, -1), 10),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ]
            )
        )

        return [
            KeepTogether(
                [
                    *self._section_header(
                        "01",
                        "CONSULTATION OVERVIEW",
                        f"Summary of our discussion for {customer_name} — {meeting_label}",
                        styles,
                        is_customer=True,
                    ),
                    kpi_tbl,
                ]
            ),
            Spacer(1, 6 * mm),
            Paragraph("Consultation Summary", styles["sub_heading"]),
            Paragraph(_esc(intel.meeting_summary, "Summary of your insurance consultation."), styles["tamil_body"]),
            Spacer(1, 6 * mm),
            self._callout_box(
                "IMPORTANT NOTE ON QUOTATIONS & POLICY TERMS",
                "This document summarizes the key topics and insurance plans we discussed. "
                "Final premiums, eligibility, and policy terms are confirmed through an official personalized quotation "
                "and policy wording issued by the insurer.",
                styles,
                accent=ACCENT,
            ),
        ]

    # =========================================================================
    # SECTION 02 — CUSTOMER PROFILE & INSURANCE REQUIREMENTS
    # =========================================================================
    def _build_section_02(
        self,
        customer: Dict[str, Any],
        intel: CustomerIntelligenceSchema,
        display_phone: str,
        display_email: str,
        budget_str: str,
        is_customer: bool,
        is_shareable: bool,
        styles: Dict[str, ParagraphStyle],
    ) -> List[Any]:
        eff_name = customer.get("name") or intel.customer_profile.name
        eff_age = customer.get("age") if customer.get("age") is not None else intel.customer_profile.age
        eff_family = customer.get("family_size") if customer.get("family_size") is not None else intel.customer_profile.family_size
        eff_location = customer.get("location") or intel.customer_profile.location

        profile_rows = [
            ["Full Name", _esc(eff_name)],
            [
                "Age / Family Size",
                _esc(f"{eff_age} yrs" if eff_age is not None else "Not provided")
                + "  |  "
                + _esc(f"{eff_family} members" if eff_family is not None else "Not provided"),
            ],
            ["Location", _esc(eff_location)],
            ["Phone Number", _esc(display_phone)],
            ["Email Address", _esc(display_email)],
        ]
        # Internal advisor notes ONLY appear in internal Agent PDF
        if not is_customer and not is_shareable and customer.get("notes"):
            profile_rows.append(["Advisor Notes", _esc(customer.get("notes"))])

        features_text = (
            ", ".join(intel.insurance_requirements.preferred_policy_features)
            if intel.insurance_requirements.preferred_policy_features
            else "Not specified"
        )
        insurance_rows = [
            ["Insurance Type", _esc(intel.insurance_requirements.insurance_type)],
            ["Coverage Requirement", _esc(intel.insurance_requirements.coverage_requirement)],
            ["Annual Budget (INR)", _esc(budget_str)],
            ["Waiting Period Preference", _esc(intel.insurance_requirements.waiting_period_preference)],
            ["Preferred Policy Features", _esc(features_text)],
        ]

        return [
            KeepTogether(
                [
                    *self._section_header(
                        "02",
                        "CUSTOMER PROFILE & REQUIREMENTS",
                        "Your profile details and stated coverage criteria"
                        if is_customer
                        else "Demographic details & stated coverage criteria",
                        styles,
                        is_customer=is_customer,
                    ),
                    Paragraph("Customer Details", styles["sub_heading"]),
                    self._kv_table(profile_rows, styles),
                ]
            ),
            Spacer(1, 6 * mm),
            KeepTogether(
                [
                    Paragraph("Stated Insurance Requirements", styles["sub_heading"]),
                    self._kv_table(insurance_rows, styles),
                ]
            ),
        ]

    # =========================================================================
    # SECTION 03 — CUSTOMER INTELLIGENCE & EVIDENCE (2-COLUMN EVIDENCE TABLE)
    # =========================================================================
    def _build_section_03(
        self,
        intel: CustomerIntelligenceSchema,
        is_customer: bool,
        styles: Dict[str, ParagraphStyle],
    ) -> List[Any]:
        flow: List[Any] = [
            KeepTogether(
                [
                    *self._section_header(
                        "03",
                        "CUSTOMER PREFERENCES & KEY DETAILS" if is_customer else "CUSTOMER INTELLIGENCE & EVIDENCE",
                        "Your priorities, concerns, and confirmed consultation details"
                        if is_customer
                        else "Preferences, concerns, objections & evidence classification",
                        styles,
                        is_customer=is_customer,
                    ),
                    Paragraph("Your Stated Preferences" if is_customer else "Customer Preferences", styles["sub_heading"]),
                    *self._bullet_list(
                        intel.customer_preferences,
                        "No specific policy preferences were recorded during this discussion.",
                        styles,
                    ),
                ]
            ),
            Spacer(1, 3.5 * mm),
            Paragraph("Key Concerns Discussed" if is_customer else "Customer Concerns", styles["sub_heading"]),
            *self._bullet_list(
                intel.customer_concerns,
                "No specific concerns were raised during this discussion.",
                styles,
            ),
        ]

        # Objections are internal sales intelligence — retained in Agent PDF only
        if not is_customer:
            flow.append(Spacer(1, 3.5 * mm))
            flow.append(Paragraph("Objections Expressed", styles["sub_heading"]))
            flow.extend(
                self._bullet_list(
                    intel.objections,
                    "No explicit objections were expressed by the customer.",
                    styles,
                )
            )

        # PART 2: Two-column Supporting Transcript Evidence table in BOTH PDFs
        # Exact column names: "Extracted Field" | "Evidence Classification"
        # "Verbatim Transcript Excerpt" column is REMOVED from BOTH PDFs.
        if intel.evidence:
            ev_rows = [
                [
                    Paragraph("<b>Extracted Field</b>", styles["table_header"]),
                    Paragraph("<b>Evidence Classification</b>", styles["table_header"]),
                ]
            ]
            for ev in intel.evidence[:16]:
                if is_customer and "buying_intent" in (ev.field or "").lower():
                    continue
                cls_label = EVIDENCE_CLASSIFICATION_LABELS.get(ev.classification, "Explicitly stated")
                ev_rows.append(
                    [
                        Paragraph(_esc(_format_evidence_field(ev.field)), styles["table_cell"]),
                        Paragraph(_esc(cls_label), styles["table_cell"]),
                    ]
                )

            if len(ev_rows) > 1:
                ev_tbl = Table(ev_rows, colWidths=[106 * mm, 66 * mm], repeatRows=1, splitByRow=1)
                ev_tbl.setStyle(
                    TableStyle(
                        [
                            ("BACKGROUND", (0, 0), (-1, 0), ACCENT if is_customer else NAVY),
                            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, BG_SOFT]),
                            ("BOX", (0, 0), (-1, -1), 0.6, BORDER),
                            ("INNERGRID", (0, 0), (-1, -1), 0.4, BORDER),
                            ("TOPPADDING", (0, 0), (-1, -1), 6),
                            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                            ("LEFTPADDING", (0, 0), (-1, -1), 8),
                            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                            ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ]
                    )
                )
                flow.append(Spacer(1, 5 * mm))
                flow.append(
                    Paragraph(
                        "Confirmed Consultation Details" if is_customer else "Supporting Transcript Evidence",
                        styles["sub_heading"],
                    )
                )
                flow.append(ev_tbl)

        return flow

    # =========================================================================
    # SECTION 04 — MEETING MINUTES & NEXT STEPS
    # =========================================================================
    def _build_section_04_agent(
        self,
        intel: CustomerIntelligenceSchema,
        budget_str: str,
        priority_level: str,
        styles: Dict[str, ParagraphStyle],
    ) -> List[Any]:
        discussion_points = self._resolve_discussion_points(intel, budget_str)
        open_items = list(dict.fromkeys(intel.unresolved_questions + intel.requires_agent_confirmation))

        action_rows = [
            ["Recommended Action", _esc(intel.recommended_next_action.action)],
            ["Strategic Reason", _esc(intel.recommended_next_action.reason)],
            ["Priority Level", f"<b>{priority_level}</b>"],
            [
                "Follow-up Timeline",
                _esc(
                    intel.recommended_next_action.suggested_follow_up_timeline,
                    "Not explicitly agreed in conversation (to be scheduled by advisor)",
                ),
            ],
        ]

        return [
            KeepTogether(
                [
                    *self._section_header(
                        "04",
                        "MEETING MINUTES & RECOMMENDED NEXT STEPS",
                        "Discussion takeaways, missing discovery items & advisor action plan",
                        styles,
                        is_customer=False,
                    ),
                    Paragraph("Important Discussion Points", styles["sub_heading"]),
                    *self._bullet_list(discussion_points, "Captured in the executive summary.", styles),
                ]
            ),
            Spacer(1, 4 * mm),
            KeepTogether(
                [
                    Paragraph("Action Plan", styles["sub_heading"]),
                    self._kv_table(action_rows, styles),
                ]
            ),
            Spacer(1, 5 * mm),
            Paragraph("Missing Information to Collect Next", styles["sub_heading"]),
            *self._bullet_list(
                intel.missing_information,
                "All core discovery fields were captured in this meeting.",
                styles,
            ),
            Spacer(1, 3.5 * mm),
            Paragraph("Items Requiring Advisor Confirmation", styles["sub_heading"]),
            *self._bullet_list(open_items, "No unresolved items flagged.", styles),
            Spacer(1, 4.5 * mm),
            Paragraph("WhatsApp Follow-up Draft", styles["sub_heading"]),
            self._callout_box(
                "ADVISOR REVIEW REQUIRED BEFORE SENDING",
                intel.whatsapp_follow_up.message or "No WhatsApp follow-up message generated.",
                styles,
                accent=GREEN,
            ),
        ]

    def _build_section_04_customer(
        self,
        intel: CustomerIntelligenceSchema,
        budget_str: str,
        product_mentions: List[Dict[str, Any]],
        styles: Dict[str, ParagraphStyle],
    ) -> List[Any]:
        """Customer-appropriate discussion summary & next steps.

        Strictly removes: WhatsApp Follow-up Draft, Strategic Reason, Priority Level,
        internal advisor-only recommendations, and internal confirmation flags.
        """
        discussion_points = self._resolve_discussion_points(intel, budget_str)
        product_names = [m.get("product_name") for m in product_mentions if m.get("product_name")]

        next_step_rows: List[List[str]] = []
        if product_names:
            next_step_rows.append(
                [
                    "Quotations & Comparisons",
                    _esc(f"Personalized official quotation and benefit comparison to be prepared for: {', '.join(product_names)}."),
                ]
            )
        else:
            next_step_rows.append(
                [
                    "Quotations & Comparisons",
                    _esc("Suitable policy options and official quotations will be prepared based on your requirements."),
                ]
            )

        next_step_rows.append(
            [
                "Quotation Status",
                _esc("Pending official personalized quotation (final premium depends on exact age, member details, and medical underwriting)."),
            ]
        )

        if intel.recommended_next_action.suggested_follow_up_timeline:
            next_step_rows.append(
                [
                    "Proposed Follow-up",
                    _esc(intel.recommended_next_action.suggested_follow_up_timeline),
                ]
            )

        flow: List[Any] = [
            KeepTogether(
                [
                    *self._section_header(
                        "04",
                        "DISCUSSION SUMMARY & NEXT STEPS",
                        "Key takeaways from our conversation and what happens next",
                        styles,
                        is_customer=True,
                    ),
                    Paragraph("Key Discussion Points", styles["sub_heading"]),
                    *self._bullet_list(discussion_points, "Captured in the consultation overview.", styles),
                ]
            ),
            Spacer(1, 5 * mm),
            KeepTogether(
                [
                    Paragraph("Your Next Steps & Quotation Status", styles["sub_heading"]),
                    self._kv_table(next_step_rows, styles),
                ]
            ),
        ]

        if intel.missing_information:
            flow.append(Spacer(1, 5 * mm))
            flow.append(Paragraph("Information Needed to Finalize Your Quotation", styles["sub_heading"]))
            flow.extend(
                self._bullet_list(
                    intel.missing_information,
                    "No additional information is pending at this stage.",
                    styles,
                )
            )

        return flow

    def _resolve_discussion_points(self, intel: CustomerIntelligenceSchema, budget_str: str) -> List[str]:
        if intel.key_discussion_points:
            return intel.key_discussion_points
        return [
            p
            for p in [
                f"Insurance category discussed: {intel.insurance_requirements.insurance_type}"
                if intel.insurance_requirements.insurance_type
                else None,
                f"Indicative annual budget discussed: {budget_str}"
                if intel.insurance_requirements.annual_budget_inr is not None
                else None,
                f"Waiting period preference: {intel.insurance_requirements.waiting_period_preference}"
                if intel.insurance_requirements.waiting_period_preference
                else None,
            ]
            if p
        ]

    # =========================================================================
    # SECTION 05 — PRODUCT DISCUSSION (RENAMED + 2-COLUMN OFFICIAL PRODUCT FACTS)
    # =========================================================================
    def _build_section_05_product_discussion(
        self,
        product_mentions: List[Dict[str, Any]],
        official_product_records: List[Dict[str, Any]],
        is_customer: bool,
        styles: Dict[str, ParagraphStyle],
    ) -> List[Any]:
        """Build SECTION 05 — PRODUCT DISCUSSION.

        Mandatory rules (Part 4):
        - Section heading: 'PRODUCT DISCUSSION'
        - Product facts heading: 'Official Product Facts' (NEVER 'From Approved Database')
        - Product facts table: EXACTLY 2 columns -> 'Category' | 'Policy Details'
          (Source Document & Page column completely removed from BOTH PDFs)
        - Customer PDF excludes: Customer Statements & Feature-Level Reactions,
          transcript excerpts, reaction labels, speaker attribution, and
          AI-Generated Interpretation & Recommended Follow-up.
        """
        header = self._section_header(
            "05",
            "PRODUCT DISCUSSION",
            "Overview and official policy highlights of the insurance plans discussed"
            if is_customer
            else "Official product facts, customer reactions & advisor guidance",
            styles,
            is_customer=is_customer,
        )

        if not product_mentions:
            return [
                KeepTogether(
                    [
                        *header,
                        self._callout_box(
                            "PRODUCT SUMMARY",
                            "No specific insurance product was finalized during this consultation. "
                            "Your advisor will share tailored plan options based on your requirements.",
                            styles,
                            accent=ACCENT if is_customer else TEXT_LIGHT,
                        ),
                    ]
                )
            ]

        record_map = {rec["product"]["id"]: rec for rec in official_product_records}
        flow: List[Any] = []

        for idx, mention in enumerate(product_mentions, start=1):
            pid = mention["product_id"]
            rec = record_map.get(pid) or {}
            prod = rec.get("product") or {}
            ver = rec.get("active_version") or {}
            insurer_name = (rec.get("insurer") or {}).get("name") or "Insurer"
            prod_name = mention.get("product_name") or prod.get("product_name") or "Insurance Plan"
            variant_label = mention.get("variant_discussed") or ver.get("variant") or "Standard / As Discussed"
            short_desc = prod.get("short_description") or prod.get("product_purpose")

            if is_customer:
                # Customer-friendly Product Card (NO UIN/internal mention count/AI interest label)
                prod_header_rows = [
                    ["Plan Name", f"<b>{_esc(prod_name)}</b> ({_esc(insurer_name)})"],
                    ["Plan Variant", _esc(variant_label)],
                    ["Sum Insured / Category", f"{_esc(prod.get('sum_insured_range'), 'As per policy terms')}  |  {_esc(prod.get('category'), 'Health Insurance')}"],
                    ["Quotation Status", _esc(mention.get("premium_guidance"), "Official personalised quotation to be prepared.")],
                ]
            else:
                prod_header_rows = [
                    ["Product Name", f"<b>{_esc(prod_name)}</b> ({_esc(insurer_name)})"],
                    ["Product Variant", _esc(variant_label)],
                    ["IRDAI UIN / Version", f"{_esc(mention.get('uin') or ver.get('uin'))}  |  Version {_esc(mention.get('version') or ver.get('version'), '1.0')}"],
                    ["Sum Insured / Category", f"{_esc(prod.get('sum_insured_range'), 'As per policy terms')}  |  {_esc(prod.get('category'), 'Health Insurance')}"],
                    ["Identification / Mentions", f"{_esc(str(mention.get('identification_status', 'exact')).title())} ({mention.get('mention_count', 1)} mention(s))"],
                    ["Customer Interest (AI)", f"<b>{_esc(mention.get('customer_interest'), 'Not Enough Evidence')}</b>"],
                    ["Premium Guidance", f"<b>{_esc(mention.get('premium_guidance'), 'Official personalised quotation required.')}</b>"],
                ]

            product_intro: List[Any] = []
            if idx == 1:
                product_intro.extend(header)
            else:
                flow.append(Spacer(1, 6 * mm))
                product_intro.append(HRFlowable(width="100%", thickness=0.75, color=BORDER, spaceAfter=4 * mm))

            product_intro.extend(
                [
                    Paragraph(f"Product {idx}: {_esc(prod_name)}", styles["product_heading"]),
                    self._kv_table(prod_header_rows, styles),
                    Spacer(1, 3 * mm),
                ]
            )
            if short_desc:
                product_intro.append(
                    Paragraph(f"<b>Overview:</b> {_esc(short_desc)}", styles["tamil_body"])
                )
                product_intro.append(Spacer(1, 3 * mm))

            flow.append(KeepTogether(product_intro))

            # OFFICIAL PRODUCT FACTS — EXACTLY TWO COLUMNS: Category | Policy Details
            # Zero source document filenames, zero page references, zero internal metadata!
            fact_tbl = self._build_official_product_facts_table(rec=rec, is_customer=is_customer, styles=styles)
            if fact_tbl is not None:
                flow.append(Paragraph("Official Product Facts", styles["sub_heading"]))
                flow.append(fact_tbl)
                flow.append(Spacer(1, 4 * mm))

            # AGENT PDF ONLY: Customer Statements & Feature-Level Reactions + AI Interpretation
            if not is_customer:
                flow.extend(self._build_agent_product_reactions_and_ai(mention=mention, styles=styles))

        return flow

    def _build_official_product_facts_table(
        self,
        rec: Dict[str, Any],
        is_customer: bool,
        styles: Dict[str, ParagraphStyle],
    ) -> Optional[Table]:
        """Build the 2-column Official Product Facts table: Category | Policy Details."""
        benefits = rec.get("benefits") or []
        waiting = rec.get("waiting_periods") or []
        addons = rec.get("addons") or []
        if not (benefits or waiting or addons):
            return None

        fact_rows: List[List[Any]] = [
            [
                Paragraph("<b>Category</b>", styles["table_header"]),
                Paragraph("<b>Policy Details</b>", styles["table_header"]),
            ]
        ]

        for b in benefits[:10]:
            detail = b.get("plain_language_explanation") or b.get("description") or b.get("limits") or "Covered as per policy wording."
            lim = b.get("limits") or b.get("coverage_amount")
            if lim and lim not in detail:
                detail = f"{detail} (Limit: {lim})"
            fact_rows.append(
                [
                    Paragraph(f"<b>{_esc(b.get('benefit_name'))}</b>", styles["table_cell"]),
                    Paragraph(_esc(detail), styles["tamil_cell"]),
                ]
            )

        for w in waiting[:5]:
            dur = w.get("duration") or "As per policy terms"
            cond = f" — {w['applicable_conditions']}" if w.get("applicable_conditions") else ""
            fact_rows.append(
                [
                    Paragraph(f"<b>Waiting Period: {_esc(w.get('waiting_period_type'))}</b>", styles["table_cell"]),
                    Paragraph(_esc(f"{dur}{cond}"), styles["tamil_cell"]),
                ]
            )

        for ad in addons[:5]:
            opt_tag = "Optional Add-on" if ad.get("is_optional", True) else "Included Benefit"
            detail = ad.get("benefit_provided") or ad.get("description") or "Available subject to policy terms and applicable premium."
            fact_rows.append(
                [
                    Paragraph(f"<b>{_esc(opt_tag)}: {_esc(ad.get('addon_name'))}</b>", styles["table_cell"]),
                    Paragraph(_esc(detail), styles["tamil_cell"]),
                ]
            )

        tbl = Table(fact_rows, colWidths=[52 * mm, 120 * mm], repeatRows=1, splitByRow=1)
        tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), ACCENT if is_customer else NAVY),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, BG_SOFT]),
                    ("BOX", (0, 0), (-1, -1), 0.6, BORDER),
                    ("INNERGRID", (0, 0), (-1, -1), 0.4, BORDER),
                    ("TOPPADDING", (0, 0), (-1, -1), 5.5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5.5),
                    ("LEFTPADDING", (0, 0), (-1, -1), 7.5),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 7.5),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        return tbl

    def _build_agent_product_reactions_and_ai(
        self,
        mention: Dict[str, Any],
        styles: Dict[str, ParagraphStyle],
    ) -> List[Any]:
        """Internal agent-only subsections for Section 05 (NEVER called for Customer PDF)."""
        flow: List[Any] = [
            Paragraph("Customer Statements & Feature-Level Reactions", styles["sub_heading"])
        ]

        if mention.get("supporting_evidence"):
            flow.append(self._callout_box("SUPPORTING TRANSCRIPT EVIDENCE", mention["supporting_evidence"], styles, accent=ACCENT))
            flow.append(Spacer(1, 3 * mm))

        reactions = mention.get("feature_reactions") or []
        if reactions:
            fr_rows = [
                [
                    Paragraph("<b>Feature Discussed</b>", styles["table_header"]),
                    Paragraph("<b>Reaction</b>", styles["table_header"]),
                    Paragraph("<b>Speaker</b>", styles["table_header"]),
                    Paragraph("<b>Supporting Transcript Evidence</b>", styles["table_header"]),
                ]
            ]
            for fr in reactions[:10]:
                fr_rows.append(
                    [
                        Paragraph(_esc(fr.get("feature_name")), styles["table_cell"]),
                        Paragraph(f"<b>{_esc(fr.get('reaction'))}</b>", styles["table_cell"]),
                        Paragraph(_esc(str(fr.get("speaker_attribution") or "unknown").title()), styles["table_cell"]),
                        Paragraph(_esc(fr.get("evidence"), "—"), styles["tamil_cell"]),
                    ]
                )
            fr_tbl = Table(fr_rows, colWidths=[38 * mm, 30 * mm, 24 * mm, 80 * mm], repeatRows=1, splitByRow=1)
            fr_tbl.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), NAVY_LIGHT),
                        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, BG_SOFT]),
                        ("BOX", (0, 0), (-1, -1), 0.6, BORDER),
                        ("INNERGRID", (0, 0), (-1, -1), 0.4, BORDER),
                        ("TOPPADDING", (0, 0), (-1, -1), 5),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                        ("LEFTPADDING", (0, 0), (-1, -1), 6),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ]
                )
            )
            flow.append(fr_tbl)
            flow.append(Spacer(1, 3 * mm))
        else:
            flow.append(Paragraph("No feature-specific reactions were explicitly recorded.", styles["muted"]))
            flow.append(Spacer(1, 2 * mm))

        objections = mention.get("objections") or []
        if objections:
            flow.append(Paragraph("Product-Specific Objections Raised", styles["sub_heading"]))
            for obj in objections:
                ev = f" — “{obj['evidence']}”" if obj.get("evidence") else ""
                flow.append(
                    Paragraph(
                        f"•  <b>{_esc(obj.get('objection_type'))}:</b> {_esc(obj.get('description'))}{_esc(ev, '')}",
                        styles["tamil_body"],
                    )
                )
                flow.append(Spacer(1, 1.2 * mm))

        flow.append(
            KeepTogether(
                [
                    Spacer(1, 2.5 * mm),
                    Paragraph("AI-Generated Interpretation & Recommended Follow-up", styles["sub_heading"]),
                    self._callout_box(
                        f"AI ASSESSMENT — {str(mention.get('customer_interest') or 'Not Enough Evidence').upper()}",
                        mention.get("recommended_advisor_follow_up")
                        or "Clarify product features and provide an official personalised quotation before proposal submission.",
                        styles,
                        accent=INDIGO,
                    ),
                ]
            )
        )
        return flow

    # =========================================================================
    # STYLING & REUSABLE PLATYPUS HELPERS
    # =========================================================================
    def _build_styles(self, reg_font: str, bold_font: str, tamil_font: str) -> Dict[str, ParagraphStyle]:
        base = getSampleStyleSheet()
        return {
            "cover_kicker": ParagraphStyle(
                "cover_kicker",
                parent=base["Normal"],
                fontName=bold_font,
                fontSize=8.8,
                leading=12,
                textColor=SKY_KICKER,
                letterSpacing=1.2,
            ),
            "cover_title": ParagraphStyle(
                "cover_title",
                parent=base["Title"],
                fontName=bold_font,
                fontSize=19.5,
                leading=25.5,
                textColor=WHITE,
                alignment=TA_LEFT,
            ),
            "cover_subtitle": ParagraphStyle(
                "cover_subtitle",
                parent=base["Normal"],
                fontName=reg_font,
                fontSize=10.5,
                leading=15,
                textColor=colors.HexColor("#CBD5E1"),
            ),
            "cust_cover_kicker": ParagraphStyle(
                "cust_cover_kicker",
                parent=base["Normal"],
                fontName=bold_font,
                fontSize=8.8,
                leading=12,
                textColor=ACCENT,
                letterSpacing=1.2,
            ),
            "cust_cover_title": ParagraphStyle(
                "cust_cover_title",
                parent=base["Title"],
                fontName=bold_font,
                fontSize=21,
                leading=27,
                textColor=NAVY,
                alignment=TA_LEFT,
            ),
            "cust_cover_subtitle": ParagraphStyle(
                "cust_cover_subtitle",
                parent=base["Normal"],
                fontName=reg_font,
                fontSize=10.8,
                leading=15.5,
                textColor=TEXT_MUTED,
            ),
            "meta_label": ParagraphStyle(
                "meta_label",
                parent=base["Normal"],
                fontName=bold_font,
                fontSize=7.8,
                leading=10.5,
                textColor=TEXT_LIGHT,
            ),
            "meta_value": ParagraphStyle(
                "meta_value",
                parent=base["Normal"],
                fontName=reg_font,
                fontSize=9.6,
                leading=13.5,
                textColor=TEXT_DARK,
            ),
            "meta_value_lg": ParagraphStyle(
                "meta_value_lg",
                parent=base["Normal"],
                fontName=bold_font,
                fontSize=12,
                leading=15.5,
                textColor=NAVY,
            ),
            "sec_num": ParagraphStyle(
                "sec_num",
                parent=base["Normal"],
                fontName=bold_font,
                fontSize=8.5,
                leading=11,
                textColor=ACCENT,
            ),
            "sec_title": ParagraphStyle(
                "sec_title",
                parent=base["Heading1"],
                fontName=bold_font,
                fontSize=15,
                leading=19,
                textColor=NAVY,
                spaceAfter=1.5,
            ),
            "sec_sub": ParagraphStyle(
                "sec_sub",
                parent=base["Normal"],
                fontName=reg_font,
                fontSize=9,
                leading=12.5,
                textColor=TEXT_MUTED,
            ),
            "product_heading": ParagraphStyle(
                "product_heading",
                parent=base["Heading2"],
                fontName=bold_font,
                fontSize=11.5,
                leading=15,
                textColor=NAVY,
                spaceBefore=2,
                spaceAfter=4,
            ),
            "sub_heading": ParagraphStyle(
                "sub_heading",
                parent=base["Heading2"],
                fontName=bold_font,
                fontSize=10.2,
                leading=14,
                textColor=NAVY_LIGHT,
                spaceBefore=3,
                spaceAfter=3.5,
            ),
            "body": ParagraphStyle(
                "body",
                parent=base["Normal"],
                fontName=reg_font,
                fontSize=9.5,
                leading=14.5,
                textColor=TEXT_DARK,
            ),
            "tamil_body": ParagraphStyle(
                "tamil_body",
                parent=base["Normal"],
                fontName=reg_font,
                fontSize=9.5,
                leading=15.2,
                textColor=TEXT_DARK,
            ),
            "tamil_cell": ParagraphStyle(
                "tamil_cell",
                parent=base["Normal"],
                fontName=reg_font,
                fontSize=8.8,
                leading=13.4,
                textColor=TEXT_DARK,
            ),
            "muted": ParagraphStyle(
                "muted",
                parent=base["Normal"],
                fontName=reg_font,
                fontSize=8.8,
                leading=13,
                textColor=TEXT_LIGHT,
            ),
            "kpi_label": ParagraphStyle(
                "kpi_label",
                parent=base["Normal"],
                fontName=bold_font,
                fontSize=7.4,
                leading=10,
                textColor=colors.HexColor("#CBD5E1"),
                alignment=TA_LEFT,
            ),
            "cust_kpi_label": ParagraphStyle(
                "cust_kpi_label",
                parent=base["Normal"],
                fontName=bold_font,
                fontSize=7.6,
                leading=10.5,
                textColor=ACCENT,
                alignment=TA_LEFT,
            ),
            "kpi_value": ParagraphStyle(
                "kpi_value",
                parent=base["Normal"],
                fontName=bold_font,
                fontSize=10.5,
                leading=13.8,
                textColor=NAVY,
            ),
            "table_header": ParagraphStyle(
                "table_header",
                parent=base["Normal"],
                fontName=bold_font,
                fontSize=8.5,
                leading=11.5,
                textColor=WHITE,
            ),
            "table_cell": ParagraphStyle(
                "table_cell",
                parent=base["Normal"],
                fontName=reg_font,
                fontSize=8.9,
                leading=13.4,
                textColor=TEXT_DARK,
            ),
            "callout_title": ParagraphStyle(
                "callout_title",
                parent=base["Normal"],
                fontName=bold_font,
                fontSize=8.2,
                leading=11,
                textColor=NAVY,
                spaceAfter=2,
            ),
        }

    def _section_header(
        self,
        num: str,
        title: str,
        subtitle: str,
        styles: Dict[str, ParagraphStyle],
        is_customer: bool = False,
    ) -> List[Any]:
        return [
            Paragraph(f"SECTION {num}", styles["sec_num"]),
            Paragraph(title, styles["sec_title"]),
            Paragraph(subtitle, styles["sec_sub"]),
            Spacer(1, 2.5 * mm),
            HRFlowable(
                width="100%",
                thickness=1.0 if is_customer else 0.9,
                color=ACCENT_SOFT if is_customer else BORDER,
                spaceAfter=4.5 * mm,
            ),
        ]

    def _kv_table(self, rows: List[List[str]], styles: Dict[str, ParagraphStyle]) -> Table:
        formatted = [
            [Paragraph(f"<b>{escape(str(k))}</b>", styles["table_cell"]), Paragraph(str(v), styles["tamil_cell"])]
            for k, v in rows
        ]
        tbl = Table(formatted, colWidths=[50 * mm, 122 * mm], splitByRow=1)
        tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), BG_SOFT),
                    ("BACKGROUND", (1, 0), (1, -1), WHITE),
                    ("BOX", (0, 0), (-1, -1), 0.6, BORDER),
                    ("INNERGRID", (0, 0), (-1, -1), 0.4, BORDER),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ("LEFTPADDING", (0, 0), (-1, -1), 8),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        return tbl

    def _bullet_list(self, items: List[str], empty_msg: str, styles: Dict[str, ParagraphStyle]) -> List[Any]:
        if not items:
            return [Paragraph(escape(empty_msg), styles["muted"])]
        out: List[Any] = []
        for item in items:
            out.append(Paragraph(f"•  {_esc(item)}", styles["tamil_body"]))
            out.append(Spacer(1, 1.5 * mm))
        return out

    def _callout_box(
        self,
        title: str,
        body: str,
        styles: Dict[str, ParagraphStyle],
        accent: colors.Color = ACCENT,
        is_html: bool = False,
    ) -> Table:
        rows: List[List[Any]] = [[Paragraph(escape(title), styles["callout_title"])]]
        if is_html:
            rows.append([Paragraph(body, styles["tamil_body"])])
        else:
            for chunk in _chunk_long_text(body, max_chars=460):
                rows.append([Paragraph(_esc(chunk), styles["tamil_body"])])

        tbl = Table(rows, colWidths=[CONTENT_WIDTH], splitByRow=1)
        tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), BG_SOFT),
                    ("LINEBEFORE", (0, 0), (0, -1), 3.5, accent),
                    ("BOX", (0, 0), (-1, -1), 0.5, BORDER),
                    ("TOPPADDING", (0, 0), (-1, 0), 7),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 2),
                    ("TOPPADDING", (0, 1), (-1, -1), 2),
                    ("BOTTOMPADDING", (0, 1), (-1, -2), 2),
                    ("BOTTOMPADDING", (0, -1), (-1, -1), 7.5),
                    ("LEFTPADDING", (0, 0), (-1, -1), 10),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ]
            )
        )
        return tbl
