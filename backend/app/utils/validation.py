"""Validation, naming, privacy masking, transcript normalization, and formatting helpers."""

import re
from datetime import datetime, timezone
from typing import Optional


SUPPORTED_LANGUAGES = {
    "ta-IN": "Tamil + English (Code-mix)",
    "en-IN": "English (India)",
    "hi-IN": "Hindi + English (Code-mix)",
    "te-IN": "Telugu + English (Code-mix)",
    "kn-IN": "Kannada + English (Code-mix)",
    "ml-IN": "Malayalam + English (Code-mix)",
    "mr-IN": "Marathi + English (Code-mix)",
    "bn-IN": "Bengali + English (Code-mix)",
    "gu-IN": "Gujarati + English (Code-mix)",
    "unknown": "Auto-detect Indian Language",
}

APPROVAL_STATUS_LABELS = {
    "ai_generated": "AI Generated",
    "pending_advisor_review": "Pending Advisor Review",
    "advisor_reviewed": "Advisor Reviewed",
    "approved": "Approved",
    "finalised": "Finalised",
}

EVIDENCE_CLASSIFICATION_LABELS = {
    "explicitly_stated": "Explicitly stated",
    "contextually_inferred": "Contextually inferred",
    "requires_confirmation": "Requires confirmation",
}


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def validate_language_code(language_code: str) -> str:
    cleaned = (language_code or "ta-IN").strip()
    if cleaned in SUPPORTED_LANGUAGES:
        return cleaned
    return "ta-IN"


def format_meeting_number(meeting_number: Optional[int]) -> str:
    num = int(meeting_number) if meeting_number and meeting_number > 0 else 1
    return f"{num:02d}"


def build_report_filename(
    customer_name: Optional[str],
    meeting_number: Optional[int],
    report_type: str = "agent",
) -> str:
    """Build sanitized customer-wise filename.

    - Agent report:    CustomerName_Meeting_XX.pdf
    - Customer report: CustomerName_Meeting_XX_Customer.pdf
    """
    raw_name = (customer_name or "Customer").strip()
    # Replace non-alphanumeric characters with underscores and collapse repeats
    sanitized = re.sub(r"[^A-Za-z0-9]+", "_", raw_name).strip("_")
    if not sanitized:
        sanitized = "Customer"
    # Limit prefix length to keep filenames OS-friendly
    sanitized = sanitized[:60].rstrip("_")
    suffix = "_Customer" if report_type == "customer" else ""
    return f"{sanitized}_Meeting_{format_meeting_number(meeting_number)}{suffix}.pdf"


def normalize_transcript_text(text: str) -> str:
    """Create a clean, whitespace- and punctuation-normalized copy without altering meaning."""
    if not text:
        return ""
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.splitlines()]
    cleaned = "\n".join(line for line in lines if line)
    cleaned = re.sub(r"\s+([,.;?!])", r"\1", cleaned)
    return cleaned.strip()


def mask_phone(phone: Optional[str]) -> str:
    """Mask phone number for shareable PDF reports (e.g. +91 ******345)."""
    if not phone or not phone.strip():
        return "Not provided"
    raw = phone.strip()
    digits = re.sub(r"\D+", "", raw)
    if len(digits) <= 4:
        return "****"
    last3 = digits[-3:]
    prefix = "+91 " if raw.startswith("+91") or (len(digits) == 12 and digits.startswith("91")) else ""
    return f"{prefix}*******{last3}"


def mask_email(email: Optional[str]) -> str:
    """Mask email address for shareable PDF reports (e.g. a***@example.com)."""
    if not email or not email.strip():
        return "Not provided"
    raw = email.strip()
    if "@" not in raw:
        return "****"
    local, domain = raw.split("@", 1)
    if len(local) <= 1:
        masked_local = "*"
    else:
        masked_local = local[0] + "***"
    return f"{masked_local}@{domain}"


def format_inr(amount: Optional[float]) -> str:
    """Format numeric INR value with Indian grouping (e.g., INR 15,000 or INR 1,50,000)."""
    if amount is None:
        return "Not provided"
    rounded = int(round(amount))
    s = str(abs(rounded))
    if len(s) <= 3:
        grouped = s
    else:
        last3 = s[-3:]
        rest = s[:-3]
        parts = []
        while len(rest) > 2:
            parts.insert(0, rest[-2:])
            rest = rest[:-2]
        if rest:
            parts.insert(0, rest)
        grouped = ",".join(parts + [last3])
    prefix = "-" if rounded < 0 else ""
    return f"{prefix}INR {grouped}"


def sanitize_phone_for_whatsapp(phone: Optional[str]) -> Optional[str]:
    if not phone:
        return None
    digits = re.sub(r"\D+", "", phone)
    if len(digits) == 10:
        return f"91{digits}"
    if len(digits) >= 11:
        return digits
    return None
