"""Comprehensive Multimodal Structured Product Extraction Service (PyMuPDF + pdfplumber + Gemini).

Reads official insurance brochures directly (both native PDF multimodal input AND page-indexed
text/tables) and extracts all 12 structured relational sections with page-level traceability.
Every newly extracted product version starts as `pending_review` until administrator approval.

NO RAG, NO embeddings, NO vector database.
"""

from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import ValidationError

from app.config.settings import get_settings
from app.database.product_db import get_product_db
from app.schemas.product_intelligence import ComprehensiveProductExtraction
from app.services.product_document_service import ProductDocumentService
from app.utils.validation import utc_now_iso

logger = logging.getLogger(__name__)


STANDARD_FAMILY_COMBINATIONS = [
    ("1A", "1 Adult (Individual)", 1, 0),
    ("2A", "2 Adults (Couple)", 2, 0),
    ("1A+1C", "1 Adult + 1 Child", 1, 1),
    ("1A+2C", "1 Adult + 2 Children", 1, 2),
    ("2A+1C", "2 Adults + 1 Child", 2, 1),
    ("2A+2C", "2 Adults + 2 Children", 2, 2),
    ("2A+3C", "2 Adults + 3 Children", 2, 3),
    ("2A+4C", "2 Adults + 4 Children", 2, 4),
]

GENERIC_ALIAS_BLOCKLIST = {
    "health insurance",
    "family health insurance",
    "family floater",
    "family floater health insurance",
    "medical insurance",
    "mediclaim",
    "insurance",
    "policy",
    "plan",
    "health plan",
    "critical illness",
    "personal accident",
    "senior citizen",
    "niva bupa",
    "niva bupa health insurance",
    "niva bupa health insurance company limited",
}


class ProductExtractionError(RuntimeError):
    """Raised when structured extraction from an official PDF fails."""


class ProductExtractionService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.db = get_product_db()
        self.doc_service = ProductDocumentService()

    def _build_extraction_prompt(
        self,
        doc: Dict[str, Any],
        pages: List[Dict[str, Any]],
    ) -> str:
        formatted_pages: List[str] = []
        char_budget = 95_000
        used = 0
        for p in pages:
            block = f"\n--- PAGE {p['page']} ---\n{p['content']}\n"
            if used + len(block) > char_budget:
                break
            formatted_pages.append(block)
            used += len(block)

        doc_text = "".join(formatted_pages)

        return f"""You are a senior Indian health-insurance compliance, underwriting, and product intelligence analyst.
Your job is to extract a COMPLETE, ACCURATE, STRUCTURED relational database record from the attached OFFICIAL insurer PDF brochure.

DOCUMENT CONTEXT:
- Insurer: {doc.get('insurer_name') or 'Niva Bupa Health Insurance Company Limited'}
- Current Record Name (verify against PDF!): {doc.get('product_name')}
- Document File Name: {doc.get('document_name')}
- Document Type: {doc.get('document_type')}
- Total Pages: {doc.get('page_count')}

CRITICAL COMPLIANCE & ACCURACY RULES (ZERO HALLUCINATION):
1. VERIFY PRODUCT IDENTITY FROM THE PDF CONTENT (NOT FILENAME):
   - Extract exact official `product_name`, exact IRDAI `uin` (e.g. NBHHLIP... or NBHPAIP...), `product_category` (e.g., "Health Insurance", "Senior Citizen Health Insurance", "Critical Illness Insurance", "Personal Accident Insurance"), `product_type` (e.g., "Individual & Family Floater", "Individual", "Senior Citizen Individual / Floater", "Fixed Benefit Critical Illness", "Personal Accident"), `version`, `effective_date`, and `sum_insured_range`.
   - Write clear, agent-friendly plain-language `short_description` (2-3 sentences), `detailed_description` (structured plain-English overview grounded strictly in the PDF), `product_purpose`, `intended_customer_segment`, `problem_addressed`, and `key_differentiators`.
2. EVERY EXTRACTED ITEM MUST INCLUDE SOURCE TRACEABILITY:
   - `source_page`: exact 1-based integer page number (1..{doc.get('page_count') or 1})
   - `supporting_text`: concise verbatim excerpt or exact table/footnote reference from that page (max 240 chars)
3. SUITABILITY & CUSTOMER PROFILES (`suitability_profiles`):
   - Describe who should consider this plan, why it is relevant, which features make it relevant, and any restrictions.
   - Set `basis_type` to `"brochure_supported"` ONLY when explicitly stated in the PDF (e.g. senior citizens aged 60+, young adults, families wanting maternity/IVF, etc.), and `"ai_recommendation"` when it is an analytical synthesis for agents.
4. PRODUCT VARIANTS (`variants`):
   - Store ALL plan variants/tiers under this SINGLE parent product (e.g., Gold+, Diamond+, Platinum+, Titanium+; or Bronze+, Platinum+, Titanium+; or Gold/Platinum; or Enhanced/Classic; or Plan A/B/C).
   - For each variant capture: `variant_name`, `sum_insured_options`, `included_benefits`, `differences_from_others`, `waiting_periods_summary`, `co_payment`, `deductible`, `room_category`, `optional_benefits`, `restrictions`.
   - If the product has no separate named variants, leave `variants` empty `[]`.
5. ELIGIBILITY & STRUCTURED FAMILY COMBINATIONS (`eligibility` AND `family_combinations`):
   - In `eligibility`, capture every rule stated: Entry age (adult min/max, child min/max), Senior citizen age rules, Policy type (Individual / Family Floater / Multi-Individual), Relationship definitions, Maximum family size / max adults / max children, Policy tenure options (1/2/3 years), Medical checkup / underwriting requirements, Renewability (e.g. lifelong).
   - In `family_combinations`, YOU MUST evaluate ALL standard combinations:
     `1A`, `2A`, `1A+1C`, `1A+2C`, `2A+1C`, `2A+2C`, `2A+3C`, `2A+4C` (plus any additional combinations explicitly mentioned such as `2A+4C` or `Individual only`).
   - Use ONLY these exact `eligibility_status` values:
     * `"eligible"` — ONLY when explicitly supported by the PDF's family definition / max adults & max children / floater table!
     * `"not_eligible"` — when the PDF explicitly rules it out (e.g., individual-only product, senior-only product without children, or explicit cap such as max 2 children making 2A+3C ineligible).
     * `"not_specified"` — when the brochure does NOT specify whether this combination is allowed!
     * `"requires_insurer_confirmation"` — when the brochure mentions family floater/family cover generally but does NOT state the exact maximum adults/children count so insurer confirmation is required!
   - CRITICAL: NEVER guess `2A+3C` is eligible unless the PDF explicitly states 3+ children (or up to 4 children / 6+ members) are allowed!
6. COVERAGE & BENEFITS (`benefits`):
   - Extract EVERY base/core benefit clearly with BOTH `plain_language_explanation` AND official `description`, `coverage_amount`, `covered_up_to_si` (true/false/null), `sub_limit`, `applicable_variant`, `conditions`, `limits`, `waiting_period`, and `is_base_benefit: true`.
   - Cover all relevant items present in the PDF: In-patient hospitalisation, Room rent, ICU, Pre-hospitalisation, Post-hospitalisation, Day-care procedures, Domiciliary hospitalisation, AYUSH, Road/Air Ambulance, Organ donor, Modern treatments, Consumables/Safeguard, Restoration/ReAssure/Booster+, Lock the Clock / M-iracle / Future Ready, Annual health check-up, Critical illness lump-sum payouts / covered illness count, Accidental death / PTD / PPD / TTD / child education / EMI / fracture / burns, etc.
7. CASHLESS & REIMBURSEMENT (`cashless_info`):
   - Capture `cashless_hospitalisation_available`, `network_hospital_requirement`, `reimbursement_available`, `claim_notification_requirements`, `pre_authorisation_requirements`, `cashless_only_benefits`, `cashless_and_reimbursement_benefits`, `stated_claim_processing_commitment`, `exceptions_and_conditions`, `source_page`, `supporting_text`.
   - CRITICAL ACCURACY RULE: Distinguish pre-authorisation processing commitment (e.g., "30-minute cashless pre-authorisation processing subject to terms") from full final claim settlement! NEVER claim 30-minute claim processing guarantees full claim settlement in 30 minutes.
8. WAITING PERIODS (`waiting_periods`):
   - Extract EVERY waiting period as an independent structured record: Initial waiting period, Pre-existing disease (PED) waiting period, Specific / listed illnesses waiting period, Maternity / M-iracle waiting period, Survival period / Critical illness waiting period, Accidental injury waiting period, Optional waiting period reduction/modification riders.
   - If a standard waiting period (e.g. Initial, PED, Specific Illness) is NOT mentioned anywhere in the supplied brochure, add a record with `duration: "Not specified in supplied document"` — NEVER assume `0` days unless explicitly stated!
9. EXCLUSIONS & RESTRICTIONS (`exclusions` + `identity.exclusions_complete_in_doc`):
   - Extract every exclusion, co-payment, deductible, room rent restriction, sub-limit, or non-payable item noted in the PDF, with `plain_language_explanation` and `supporting_text`.
   - If the brochure says "For complete list of exclusions refer to policy wording / T&C", set `identity.exclusions_complete_in_doc: false` and `refers_to_policy_wording: true` on relevant items.
10. OPTIONAL BENEFITS & ADD-ONS (`addons`):
    - Keep ALL optional benefits, optional covers, and optional riders COMPLETELY SEPARATE from automatically included base benefits!
    - For each, record `addon_name`, `description`, `benefit_provided`, `conditions`, `applicable_variants`, `included_automatically` (usually false), `is_optional` (true), `additional_premium_required` (true if paid option), `addon_uin` (if printed in PDF, e.g. Safeguard / Safeguard+ / Disease Management / Hospital Cash / Personal Accident rider UIN).
11. FINANCIAL LIMITS (`financial_limits`):
    - Extract structured numeric limits (co-payments %, deductibles INR, room rent caps, ambulance caps, health checkup caps, maternity limits, sum insured min/max, child education/EMI/burns caps) with `numeric_amount`, `currency` ("INR"), `unit`, `percentage`, `applicable_variant`, and `conditions`.
12. PREMIUM & PRICING (`premium_rates`):
    - Distinguish strictly using `rate_type`:
      * `"actual_rate"` — ONLY if an official rate chart / premium table with real payable rates is printed in the PDF.
      * `"illustrative_premium"` — if the brochure only prints an illustrative/sample example (e.g. "starting at Rs X/day" or a sample customer illustration). ALWAYS set `quote_required: true`.
      * `"discount_rule"` or `"calculation_rule"` — if the PDF states pricing factors (age, zone, tenure, SI) or discount rules without a full rate table.
      * `"not_available"` — if NO premium rates or tables are printed in the PDF. Create one `"not_available"` record stating clearly that full premium tables are not included in the supplied brochure and official quotation is required.
    - NEVER invent premium figures!
13. DISCOUNTS & RENEWAL BENEFITS (`discounts`):
    - Extract all discounts and renewal benefits (multi-year/tenure discount, family discount, standing instruction, wellness/Live Healthy discount, medical practitioner discount, NCB/Booster+, loyalty additions, etc.) with `discount_percentage` (numeric if stated) and `conditions`.
14. MISSING INFORMATION (`identity.missing_information_notes`):
    - List every important underwriting/quoting detail absent from the supplied brochure (e.g. "Full age-wise premium rate table not included", "Complete permanent exclusions list requires Policy Wording", "Exact family combination cap not stated", "Rating zone / PIN code mapping not included").
15. SUGGESTED ALIASES (`suggested_aliases`):
    - Include ONLY unambiguous product names, short names, UINs, or exact plan+variant strings (e.g., "ReAssure 2.0", "Niva Bupa Aspire", "Senior First", "CritiCare", "Health Pulse", "Personal Accident Plan"). NEVER generic phrases like "health insurance" or "family floater".

EXACT REQUIRED JSON OUTPUT STRUCTURE (use these EXACT field names; all string fields must be plain strings, NOT arrays):
{{
  "identity": {{
    "insurer": "Niva Bupa Health Insurance Company Limited",
    "product_name": "Exact official product name from PDF",
    "uin": "Exact IRDAI UIN from PDF or null",
    "product_category": "Health Insurance | Senior Citizen Health Insurance | Critical Illness Insurance | Personal Accident Insurance",
    "product_type": "Individual & Family Floater | Individual | Senior Citizen | Fixed Benefit | Personal Accident",
    "version": "1.0",
    "effective_date": null,
    "product_status": "active",
    "short_description": "2-3 sentence plain-language summary for agents",
    "detailed_description": "Clear multi-sentence explanation grounded strictly in PDF",
    "product_purpose": "Core purpose of the plan",
    "intended_customer_segment": "Who the plan is built for",
    "problem_addressed": "Key financial/medical protection gap solved",
    "key_differentiators": "Semicolon-separated string of standout features (STRING, not list)",
    "sum_insured_range": "e.g. INR 3 Lakh to INR 1 Crore",
    "exclusions_complete_in_doc": false,
    "missing_information_notes": ["list of missing quoting/underwriting facts"]
  }},
  "suitability_profiles": [
    {{
      "customer_profile": "e.g. Young Individuals & Couples (18-35)",
      "relevance_reason": "Why relevant",
      "relevant_features": "Comma-separated features (STRING)",
      "restrictions": "Any age/family restriction or null",
      "basis_type": "brochure_supported",
      "source_page": 1,
      "supporting_text": "short verbatim quote"
    }}
  ],
  "variants": [
    {{
      "variant_name": "e.g. Gold+ / Diamond+ / Platinum+ / Titanium+",
      "sum_insured_options": "STRING e.g. INR 3L, 5L, 7.5L, 10L, 15L, 20L, 25L, 50L, 1Cr",
      "included_benefits": "STRING summarizing key included features",
      "differences_from_others": "STRING describing what differentiates this variant",
      "waiting_periods_summary": "STRING or null",
      "co_payment": "STRING or null",
      "deductible": "STRING or null",
      "room_category": "STRING or null",
      "optional_benefits": "STRING or null",
      "restrictions": "STRING or null",
      "source_page": 2,
      "supporting_text": "short quote"
    }}
  ],
  "eligibility": [
    {{
      "eligibility_type": "Entry Age (Adults) | Entry Age (Children) | Policy Type | Max Family Size | Policy Tenure | Renewability | Relationships Covered",
      "value": "Exact stated value",
      "conditions": "Any conditions",
      "source_page": 2,
      "supporting_text": "short quote"
    }}
  ],
  "family_combinations": [
    {{
      "combination_code": "1A | 2A | 1A+1C | 1A+2C | 2A+1C | 2A+2C | 2A+3C | 2A+4C",
      "combination_label": "e.g. 2 Adults + 2 Children",
      "adults_count": 2,
      "children_count": 2,
      "eligibility_status": "eligible | not_eligible | not_specified | requires_insurer_confirmation",
      "applicable_variants": "All or specific variant or null",
      "conditions": "Exact rule or why not specified/confirmation needed",
      "source_page": 2,
      "supporting_text": "short quote or null"
    }}
  ],
  "benefits": [
    {{
      "benefit_name": "Benefit title",
      "plain_language_explanation": "Simple agent-friendly explanation",
      "description": "Official policy description",
      "coverage_amount": "e.g. Up to Sum Insured",
      "covered_up_to_si": true,
      "sub_limit": "Any sub-limit or null",
      "applicable_variant": "All variants or specific variant",
      "conditions": "Conditions",
      "limits": "Limits summary",
      "waiting_period": "Specific waiting period if any or null",
      "is_base_benefit": true,
      "source_page": 1,
      "supporting_text": "short quote"
    }}
  ],
  "cashless_info": {{
    "cashless_hospitalisation_available": true,
    "network_hospital_requirement": "Network hospitals description",
    "reimbursement_available": true,
    "claim_notification_requirements": "Not specified in supplied document or exact text",
    "pre_authorisation_requirements": "Exact pre-auth details",
    "cashless_only_benefits": [],
    "cashless_and_reimbursement_benefits": [],
    "stated_claim_processing_commitment": "e.g. 30-min cashless pre-authorisation processing subject to terms (NOT full claim settlement)",
    "exceptions_and_conditions": "Disclaimer/conditions",
    "source_page": 1,
    "supporting_text": "short quote"
  }},
  "waiting_periods": [
    {{
      "waiting_period_type": "Initial Waiting Period | Pre-Existing Disease (PED) | Specific / Listed Diseases | Maternity / M-iracle | Survival Period",
      "duration": "e.g. 30 days / 36 months / Not specified in supplied document",
      "applicable_benefit": "Base cover or specific benefit",
      "applicable_variant": "All variants or specific variant",
      "applicable_conditions": "Conditions",
      "exceptions": "e.g. Accidents covered from Day 1",
      "source_page": 2,
      "supporting_text": "short quote"
    }}
  ],
  "exclusions": [
    {{
      "exclusion_type": "permanent | standard | co_payment | sub_limit | condition",
      "exclusion_name": "Exclusion name",
      "plain_language_explanation": "Simple explanation",
      "description": "Official text",
      "refers_to_policy_wording": true,
      "source_page": 2,
      "supporting_text": "short quote"
    }}
  ],
  "addons": [
    {{
      "addon_name": "Optional benefit / rider name",
      "description": "What it is",
      "benefit_provided": "Key benefit",
      "conditions": "Conditions",
      "applicable_variants": "All or specific variant",
      "included_automatically": false,
      "is_optional": true,
      "additional_premium_required": true,
      "addon_uin": "Rider UIN if printed or null",
      "source_page": 2,
      "supporting_text": "short quote"
    }}
  ],
  "financial_limits": [
    {{
      "limit_type": "sum_insured | co_payment | deductible | room_rent | sub_limit | ambulance | payout_cap",
      "limit_name": "Limit title",
      "numeric_amount": 500000,
      "currency": "INR",
      "unit": "per policy year | per hospitalisation | lump sum | per week",
      "percentage": null,
      "applicable_variant": "All or specific variant",
      "conditions": "Conditions",
      "source_page": 2,
      "supporting_text": "short quote"
    }}
  ],
  "premium_rates": [
    {{
      "rate_type": "actual_rate | illustrative_premium | discount_rule | calculation_rule | not_available",
      "premium_amount": null,
      "currency": "INR",
      "premium_frequency": "Annual | Monthly | null",
      "policy_tenure": "1 Year | 2 Years | 3 Years | null",
      "age_band": null,
      "insured_composition": null,
      "sum_insured": null,
      "variant": null,
      "geographical_zone": null,
      "addons_included": null,
      "deductible": null,
      "co_payment": null,
      "discounts_applied": null,
      "taxes_info": null,
      "applicable_conditions": "Exact note from PDF",
      "quote_required": true,
      "source_page": 1,
      "supporting_text": "short quote"
    }}
  ],
  "discounts": [
    {{
      "discount_name": "Discount or renewal benefit name",
      "discount_type": "Tenure | Family | Wellness | Auto-debit | Standing Instruction | Medical Practitioner | NCB",
      "discount_percentage": 10.0,
      "conditions": "Exact conditions",
      "policy_year": "e.g. 2nd & 3rd year / On renewal",
      "applicable_variant": "All or specific variant",
      "source_page": 2,
      "supporting_text": "short quote"
    }}
  ],
  "suggested_aliases": ["Exact product name", "Official short name", "UIN"]
}}

Return ONLY valid JSON conforming strictly to the structure above. Keep strings concise and properly JSON-escaped (never use unescaped double quotes inside strings).

EXTRACTED PAGE-INDEXED TEXT & TABLES (cross-check visually against the attached PDF):
{doc_text}
"""

    def _post_process_family_combinations(
        self,
        extracted: ComprehensiveProductExtraction,
        document_id: str,
        now: str,
    ) -> List[Dict[str, Any]]:
        """Ensure all 8 standard combinations are represented without inventing eligibility."""
        by_code: Dict[str, Dict[str, Any]] = {}
        for fc in extracted.family_combinations:
            code = fc.combination_code.strip().upper().replace(" ", "")
            by_code[code] = {
                **fc.model_dump(),
                "combination_code": code,
                "source_document_id": document_id,
                "extracted_at": now,
                "verification_status": "pending_review",
            }

        ordered: List[Dict[str, Any]] = []
        for code, label, adults, children in STANDARD_FAMILY_COMBINATIONS:
            if code in by_code:
                item = by_code.pop(code)
                item["adults_count"] = adults
                item["children_count"] = children
                if not item.get("combination_label"):
                    item["combination_label"] = label
                ordered.append(item)
            else:
                ordered.append(
                    {
                        "combination_code": code,
                        "combination_label": label,
                        "adults_count": adults,
                        "children_count": children,
                        "eligibility_status": "not_specified",
                        "applicable_variants": None,
                        "conditions": "Not explicitly specified in the supplied brochure.",
                        "source_document_id": document_id,
                        "source_page": None,
                        "supporting_text": None,
                        "extracted_at": now,
                        "verification_status": "pending_review",
                    }
                )
        # Keep any extra combinations extracted from the brochure (e.g. 1A+3C, 2A+5C, etc.)
        for extra in by_code.values():
            ordered.append(extra)
        return ordered

    def _determine_premium_status(self, extracted: ComprehensiveProductExtraction) -> str:
        has_actual = any(
            r.rate_type == "actual_rate" and r.premium_amount is not None
            for r in extracted.premium_rates
        )
        if has_actual:
            return "actual_rates_available"
        has_illustrative = any(
            r.rate_type == "illustrative_premium" and r.premium_amount is not None
            for r in extracted.premium_rates
        )
        if has_illustrative:
            return "illustrative_only"
        return "quotation_required"

    @staticmethod
    def _as_str(val: Any) -> Optional[str]:
        if val is None:
            return None
        if isinstance(val, list):
            parts = [str(x).strip() for x in val if x is not None and str(x).strip()]
            return "; ".join(parts) if parts else None
        if isinstance(val, dict):
            return json.dumps(val, ensure_ascii=False)
        s = str(val).strip()
        return s if s else None

    @staticmethod
    def _as_float(val: Any) -> Optional[float]:
        if val is None or isinstance(val, bool):
            return None
        if isinstance(val, (int, float)):
            return float(val)
        import re
        cleaned = str(val).replace(",", "")
        m = re.search(r"-?\d+(?:\.\d+)?", cleaned)
        return float(m.group(0)) if m else None

    @staticmethod
    def _as_int(val: Any) -> Optional[int]:
        if val is None or isinstance(val, bool):
            return None
        if isinstance(val, int):
            return val
        if isinstance(val, float):
            return int(val)
        import re
        m = re.search(r"\d+", str(val))
        return int(m.group(0)) if m else None

    def _normalize_parsed_payload(self, raw: Dict[str, Any], fallback_name: str) -> Dict[str, Any]:
        """Coerce minor LLM key/type variations cleanly into ComprehensiveProductExtraction without inventing facts."""
        data = dict(raw or {})

        # Identity
        ident = dict(data.get("identity") or {})
        ident["product_name"] = self._as_str(ident.get("product_name")) or fallback_name
        for sf in (
            "insurer",
            "uin",
            "product_category",
            "product_type",
            "version",
            "effective_date",
            "product_status",
            "short_description",
            "detailed_description",
            "product_purpose",
            "intended_customer_segment",
            "problem_addressed",
            "key_differentiators",
            "sum_insured_range",
        ):
            if sf in ident:
                ident[sf] = self._as_str(ident.get(sf))
        if isinstance(ident.get("missing_information_notes"), str):
            ident["missing_information_notes"] = [ident["missing_information_notes"]]
        elif not isinstance(ident.get("missing_information_notes"), list):
            ident["missing_information_notes"] = []
        data["identity"] = ident

        # Suitability profiles
        norm_suit = []
        for s in data.get("suitability_profiles") or []:
            if not isinstance(s, dict):
                continue
            prof = self._as_str(s.get("customer_profile") or s.get("profile_name") or s.get("profile") or s.get("segment"))
            reason = self._as_str(s.get("relevance_reason") or s.get("reason") or s.get("description") or "Relevant per brochure features.")
            if not prof:
                continue
            basis = str(s.get("basis_type") or "brochure_supported").strip().lower()
            if basis not in ("brochure_supported", "ai_recommendation"):
                basis = "ai_recommendation" if "ai" in basis else "brochure_supported"
            norm_suit.append(
                {
                    "customer_profile": prof,
                    "relevance_reason": reason,
                    "relevant_features": self._as_str(s.get("relevant_features")),
                    "restrictions": self._as_str(s.get("restrictions")),
                    "basis_type": basis,
                    "source_page": self._as_int(s.get("source_page")),
                    "supporting_text": self._as_str(s.get("supporting_text")),
                }
            )
        data["suitability_profiles"] = norm_suit

        # Variants
        norm_vars = []
        for v in data.get("variants") or []:
            if not isinstance(v, dict):
                continue
            vname = self._as_str(v.get("variant_name") or v.get("name"))
            if not vname:
                continue
            norm_vars.append(
                {
                    "variant_name": vname,
                    "sum_insured_options": self._as_str(v.get("sum_insured_options")),
                    "included_benefits": self._as_str(v.get("included_benefits")),
                    "differences_from_others": self._as_str(v.get("differences_from_others")),
                    "waiting_periods_summary": self._as_str(v.get("waiting_periods_summary")),
                    "co_payment": self._as_str(v.get("co_payment")),
                    "deductible": self._as_str(v.get("deductible")),
                    "room_category": self._as_str(v.get("room_category")),
                    "optional_benefits": self._as_str(v.get("optional_benefits")),
                    "restrictions": self._as_str(v.get("restrictions")),
                    "source_page": self._as_int(v.get("source_page")),
                    "supporting_text": self._as_str(v.get("supporting_text")),
                }
            )
        data["variants"] = norm_vars

        # Eligibility (handle list OR dict gracefully)
        raw_elig = data.get("eligibility")
        norm_elig = []
        if isinstance(raw_elig, dict):
            for k, v in raw_elig.items():
                if v is not None:
                    norm_elig.append(
                        {
                            "eligibility_type": k.replace("_", " ").title(),
                            "value": self._as_str(v),
                            "conditions": None,
                            "source_page": None,
                            "supporting_text": None,
                        }
                    )
        elif isinstance(raw_elig, list):
            for e in raw_elig:
                if not isinstance(e, dict):
                    continue
                et = self._as_str(e.get("eligibility_type") or e.get("type") or e.get("criterion") or e.get("rule"))
                if not et:
                    continue
                norm_elig.append(
                    {
                        "eligibility_type": et,
                        "value": self._as_str(e.get("value")),
                        "conditions": self._as_str(e.get("conditions")),
                        "source_page": self._as_int(e.get("source_page")),
                        "supporting_text": self._as_str(e.get("supporting_text")),
                    }
                )
        data["eligibility"] = norm_elig

        # Family combinations
        label_lookup = {code: (lbl, a, c) for code, lbl, a, c in STANDARD_FAMILY_COMBINATIONS}
        norm_fc = []
        for fc in data.get("family_combinations") or []:
            if not isinstance(fc, dict):
                continue
            code = (self._as_str(fc.get("combination_code") or fc.get("code")) or "").upper().replace(" ", "")
            if not code:
                continue
            default_lbl, default_a, default_c = label_lookup.get(code, (code, 1, 0))
            norm_fc.append(
                {
                    "combination_code": code,
                    "combination_label": self._as_str(fc.get("combination_label") or fc.get("label")) or default_lbl,
                    "adults_count": self._as_int(fc.get("adults_count")) if fc.get("adults_count") is not None else default_a,
                    "children_count": self._as_int(fc.get("children_count")) if fc.get("children_count") is not None else default_c,
                    "eligibility_status": fc.get("eligibility_status") or fc.get("status") or "not_specified",
                    "applicable_variants": self._as_str(fc.get("applicable_variants")),
                    "conditions": self._as_str(fc.get("conditions") or fc.get("notes")),
                    "source_page": self._as_int(fc.get("source_page")),
                    "supporting_text": self._as_str(fc.get("supporting_text")),
                }
            )
        data["family_combinations"] = norm_fc

        # Benefits
        norm_ben = []
        for b in data.get("benefits") or []:
            if not isinstance(b, dict):
                continue
            bname = self._as_str(b.get("benefit_name") or b.get("name"))
            if not bname:
                continue
            norm_ben.append(
                {
                    "benefit_name": bname,
                    "plain_language_explanation": self._as_str(b.get("plain_language_explanation")),
                    "description": self._as_str(b.get("description")),
                    "coverage_amount": self._as_str(b.get("coverage_amount")),
                    "covered_up_to_si": b.get("covered_up_to_si") if isinstance(b.get("covered_up_to_si"), bool) else None,
                    "sub_limit": self._as_str(b.get("sub_limit")),
                    "applicable_variant": self._as_str(b.get("applicable_variant")),
                    "conditions": self._as_str(b.get("conditions")),
                    "limits": self._as_str(b.get("limits")),
                    "waiting_period": self._as_str(b.get("waiting_period")),
                    "is_base_benefit": bool(b.get("is_base_benefit", True)),
                    "source_page": self._as_int(b.get("source_page")),
                    "supporting_text": self._as_str(b.get("supporting_text")),
                }
            )
        data["benefits"] = norm_ben

        # Cashless info
        ci = data.get("cashless_info")
        if isinstance(ci, dict):
            for lf in ("cashless_only_benefits", "cashless_and_reimbursement_benefits"):
                val = ci.get(lf)
                if isinstance(val, str):
                    ci[lf] = [val] if val.strip() else []
                elif not isinstance(val, list):
                    ci[lf] = []
            for sf in (
                "network_hospital_requirement",
                "claim_notification_requirements",
                "pre_authorisation_requirements",
                "stated_claim_processing_commitment",
                "exceptions_and_conditions",
                "supporting_text",
            ):
                if sf in ci:
                    ci[sf] = self._as_str(ci.get(sf))
            ci["source_page"] = self._as_int(ci.get("source_page"))
            data["cashless_info"] = ci
        else:
            data["cashless_info"] = None

        # Waiting periods
        norm_wp = []
        for w in data.get("waiting_periods") or []:
            if not isinstance(w, dict):
                continue
            wtype = self._as_str(w.get("waiting_period_type") or w.get("type") or w.get("name"))
            if not wtype:
                continue
            norm_wp.append(
                {
                    "waiting_period_type": wtype,
                    "duration": self._as_str(w.get("duration")) or "Not specified in supplied document",
                    "applicable_benefit": self._as_str(w.get("applicable_benefit")),
                    "applicable_variant": self._as_str(w.get("applicable_variant")),
                    "applicable_conditions": self._as_str(w.get("applicable_conditions") or w.get("conditions")),
                    "exceptions": self._as_str(w.get("exceptions")),
                    "source_page": self._as_int(w.get("source_page")),
                    "supporting_text": self._as_str(w.get("supporting_text")),
                }
            )
        data["waiting_periods"] = norm_wp

        # Exclusions
        norm_ex = []
        for x in data.get("exclusions") or []:
            if not isinstance(x, dict):
                continue
            xname = self._as_str(x.get("exclusion_name") or x.get("name") or x.get("exclusion_category") or x.get("category"))
            if not xname:
                continue
            norm_ex.append(
                {
                    "exclusion_type": self._as_str(x.get("exclusion_type") or x.get("exclusion_category")) or "standard",
                    "exclusion_name": xname,
                    "plain_language_explanation": self._as_str(x.get("plain_language_explanation")),
                    "description": self._as_str(x.get("description")),
                    "refers_to_policy_wording": bool(x.get("refers_to_policy_wording", False)),
                    "source_page": self._as_int(x.get("source_page")),
                    "supporting_text": self._as_str(x.get("supporting_text")),
                }
            )
        data["exclusions"] = norm_ex

        # Addons
        norm_ad = []
        for a in data.get("addons") or []:
            if not isinstance(a, dict):
                continue
            aname = self._as_str(a.get("addon_name") or a.get("name") or a.get("benefit_name"))
            if not aname:
                continue
            norm_ad.append(
                {
                    "addon_name": aname,
                    "description": self._as_str(a.get("description")),
                    "benefit_provided": self._as_str(a.get("benefit_provided")),
                    "conditions": self._as_str(a.get("conditions")),
                    "applicable_variants": self._as_str(a.get("applicable_variants")),
                    "included_automatically": bool(a.get("included_automatically", False)),
                    "is_optional": bool(a.get("is_optional", True)),
                    "additional_premium_required": bool(a.get("additional_premium_required", True)),
                    "addon_uin": self._as_str(a.get("addon_uin") or a.get("uin")),
                    "source_page": self._as_int(a.get("source_page")),
                    "supporting_text": self._as_str(a.get("supporting_text")),
                }
            )
        data["addons"] = norm_ad

        # Financial limits
        norm_fl = []
        for fl in data.get("financial_limits") or []:
            if not isinstance(fl, dict):
                continue
            lname = self._as_str(fl.get("limit_name") or fl.get("name"))
            if not lname:
                continue
            norm_fl.append(
                {
                    "limit_type": self._as_str(fl.get("limit_type") or fl.get("type")) or "sub_limit",
                    "limit_name": lname,
                    "numeric_amount": self._as_float(fl.get("numeric_amount") if fl.get("numeric_amount") is not None else fl.get("amount")),
                    "currency": self._as_str(fl.get("currency")) or "INR",
                    "unit": self._as_str(fl.get("unit")),
                    "percentage": self._as_float(fl.get("percentage")),
                    "applicable_variant": self._as_str(fl.get("applicable_variant")),
                    "conditions": self._as_str(fl.get("conditions")),
                    "source_page": self._as_int(fl.get("source_page")),
                    "supporting_text": self._as_str(fl.get("supporting_text")),
                }
            )
        data["financial_limits"] = norm_fl

        # Premium rates
        norm_pr = []
        for pr in data.get("premium_rates") or []:
            if not isinstance(pr, dict):
                continue
            norm_pr.append(
                {
                    "rate_type": pr.get("rate_type") or "not_available",
                    "premium_amount": self._as_float(pr.get("premium_amount")),
                    "currency": self._as_str(pr.get("currency")) or "INR",
                    "premium_frequency": self._as_str(pr.get("premium_frequency")),
                    "policy_tenure": self._as_str(pr.get("policy_tenure")),
                    "age_band": self._as_str(pr.get("age_band")),
                    "insured_composition": self._as_str(pr.get("insured_composition") or pr.get("family_composition")),
                    "sum_insured": self._as_str(pr.get("sum_insured")),
                    "variant": self._as_str(pr.get("variant")),
                    "geographical_zone": self._as_str(pr.get("geographical_zone")),
                    "addons_included": self._as_str(pr.get("addons_included")),
                    "deductible": self._as_str(pr.get("deductible")),
                    "co_payment": self._as_str(pr.get("co_payment")),
                    "discounts_applied": self._as_str(pr.get("discounts_applied")),
                    "taxes_info": self._as_str(pr.get("taxes_info")),
                    "applicable_conditions": self._as_str(pr.get("applicable_conditions") or pr.get("conditions")),
                    "quote_required": bool(pr.get("quote_required", True)),
                    "source_page": self._as_int(pr.get("source_page")),
                    "supporting_text": self._as_str(pr.get("supporting_text")),
                }
            )
        data["premium_rates"] = norm_pr

        # Discounts
        norm_disc = []
        for d in data.get("discounts") or []:
            if not isinstance(d, dict):
                continue
            dname = self._as_str(d.get("discount_name") or d.get("name") or d.get("discount_type"))
            if not dname:
                continue
            norm_disc.append(
                {
                    "discount_name": dname,
                    "discount_type": self._as_str(d.get("discount_type")),
                    "discount_percentage": self._as_float(d.get("discount_percentage") if d.get("discount_percentage") is not None else d.get("percentage")),
                    "conditions": self._as_str(d.get("conditions")),
                    "policy_year": self._as_str(d.get("policy_year")),
                    "applicable_variant": self._as_str(d.get("applicable_variant")),
                    "source_page": self._as_int(d.get("source_page")),
                    "supporting_text": self._as_str(d.get("supporting_text")),
                }
            )
        data["discounts"] = norm_disc

        # Aliases
        raw_aliases = data.get("suggested_aliases")
        if isinstance(raw_aliases, str):
            data["suggested_aliases"] = [a.strip() for a in raw_aliases.split(",") if a.strip()]
        elif isinstance(raw_aliases, list):
            data["suggested_aliases"] = [str(a).strip() for a in raw_aliases if a is not None and str(a).strip()]
        else:
            data["suggested_aliases"] = []

        return data

    def extract_document(
        self,
        document_id: str,
        sync_product_name: bool = False,
        user_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        doc = self.db.get_document(document_id)
        if not doc:
            raise ProductExtractionError("Product document not found.")

        from app.services.api_key_service import ApiKeyService, MissingUserApiKeyError

        model = self.settings.gemini_model.strip() or "gemini-2.5-flash"
        try:
            api_key = ApiKeyService().resolve_key_for_user(
                user_id=user_id,
                provider="gemini",
                allow_env_fallback_for_cli=True,
            )
        except MissingUserApiKeyError as exc:
            raise ProductExtractionError(str(exc)) from exc

        pdf_path = Path(doc["local_storage_path"])
        if not pdf_path.exists():
            raise ProductExtractionError("Original PDF file is missing on disk.")

        self.db.update_document_extraction_status(document_id, "extracting", None)

        try:
            pages = self.doc_service.extract_pages_with_tables(pdf_path)
            pdf_bytes = pdf_path.read_bytes()
            if not pages and not pdf_bytes:
                raise ProductExtractionError("Could not read PDF content.")

            prompt = self._build_extraction_prompt(doc, pages)
            client = genai.Client(api_key=api_key)

            contents: List[Any] = [
                types.Part.from_bytes(data=pdf_bytes, mime_type="application/pdf"),
                prompt,
            ]

            parsed: Optional[Dict[str, Any]] = None
            last_err: Optional[Exception] = None

            for attempt in range(4):
                try:
                    response = client.models.generate_content(
                        model=model,
                        contents=contents,
                        config=types.GenerateContentConfig(
                            response_mime_type="application/json",
                            temperature=0.1,
                            max_output_tokens=24576,
                        ),
                    )
                    raw_text = (response.text or "").strip()
                    if raw_text.startswith("```"):
                        raw_text = raw_text.strip("`")
                        if raw_text.lower().startswith("json"):
                            raw_text = raw_text[4:].strip()
                    parsed = json.loads(raw_text)
                    break
                except json.JSONDecodeError as exc:
                    last_err = exc
                    logger.warning("Gemini returned malformed JSON on attempt %d for %s: %s", attempt + 1, doc["document_name"], exc)
                    if attempt == 3:
                        break
                    time.sleep(1.5)
                except genai_errors.ServerError as exc:
                    last_err = exc
                    if attempt == 3:
                        break
                    time.sleep(2 ** (attempt + 1))
                except genai_errors.APIError as exc:
                    raise ProductExtractionError(f"Gemini extraction API error: {exc}") from exc

            if parsed is None:
                raise ProductExtractionError(f"Gemini failed to return valid JSON: {last_err}")

            normalized = self._normalize_parsed_payload(parsed, fallback_name=doc.get("product_name") or doc["document_name"])
            validated = ComprehensiveProductExtraction.model_validate(normalized)

            version_id = doc["product_version_id"]
            product_id = doc["product_id"]
            now = utc_now_iso()
            ident = validated.identity
            premium_status = self._determine_premium_status(validated)

            # Update parent product rich summary & positioning fields
            product_updates: Dict[str, Any] = {
                "category": ident.product_category,
                "product_type": ident.product_type,
                "short_description": ident.short_description,
                "detailed_description": ident.detailed_description,
                "product_purpose": ident.product_purpose,
                "intended_customer_segment": ident.intended_customer_segment,
                "problem_addressed": ident.problem_addressed,
                "key_differentiators": ident.key_differentiators,
                "sum_insured_range": ident.sum_insured_range,
                "premium_status": premium_status,
            }
            if sync_product_name and ident.product_name and ident.product_name.strip():
                product_updates["product_name"] = ident.product_name.strip()
            self.db.update_product_fields(product_id, product_updates)

            # Update version metadata (ALWAYS keep approval_status = 'pending_review' after extraction!)
            variant_summary = ", ".join(v.variant_name for v in validated.variants) if validated.variants else None
            meta_updates: Dict[str, Any] = {
                "approval_status": "pending_review",
                "exclusions_complete_in_doc": ident.exclusions_complete_in_doc,
                "missing_information_notes": ident.missing_information_notes,
            }
            if ident.uin:
                meta_updates["uin"] = ident.uin.strip()
            if variant_summary:
                meta_updates["variant"] = variant_summary
            if ident.version:
                meta_updates["version"] = ident.version.strip()
            if ident.effective_date:
                meta_updates["effective_from"] = ident.effective_date.strip()
            if validated.cashless_info:
                meta_updates["cashless_info"] = validated.cashless_info.model_dump()
            self.db.update_version_metadata(version_id, meta_updates)

            def _tag(items: List[Any]) -> List[Dict[str, Any]]:
                return [
                    {
                        **item.model_dump(),
                        "source_document_id": document_id,
                        "extracted_at": now,
                        "verification_status": "pending_review",
                    }
                    for item in items
                ]

            family_combos = self._post_process_family_combinations(validated, document_id, now)

            premium_rows = _tag(validated.premium_rates)
            if not premium_rows:
                premium_rows = [
                    {
                        "rate_type": "not_available",
                        "premium_amount": None,
                        "currency": "INR",
                        "applicable_conditions": "No official premium rate table is included in the supplied brochure. Official personalised quotation required.",
                        "quote_required": True,
                        "source_document_id": document_id,
                        "source_page": 1,
                        "supporting_text": "Supplied brochure does not contain full age/zone premium rate charts.",
                        "extracted_at": now,
                        "verification_status": "pending_review",
                    }
                ]

            self.db.replace_version_facts(
                product_version_id=version_id,
                variants=_tag(validated.variants),
                family_combinations=family_combos,
                suitability_profiles=_tag(validated.suitability_profiles),
                benefits=_tag(validated.benefits),
                eligibility=_tag(validated.eligibility),
                waiting_periods=_tag(validated.waiting_periods),
                exclusions=_tag(validated.exclusions),
                addons=_tag(validated.addons),
                financial_limits=_tag(validated.financial_limits),
                premium_rates=premium_rows,
                discounts=_tag(validated.discounts),
                source_document_id=document_id,
                only_replace_for_document=True,
            )

            # Register unambiguous aliases + exact product name + UIN (strictly filtering generic phrases)
            if ident.product_name and ident.product_name.strip().lower() not in GENERIC_ALIAS_BLOCKLIST:
                self.db.add_alias(product_id, ident.product_name.strip(), "exact")
            if ident.uin and len(ident.uin.strip()) >= 8:
                self.db.add_alias(product_id, ident.uin.strip(), "uin")
            for alias in validated.suggested_aliases:
                al = alias.strip()
                if len(al) >= 4 and al.lower() not in GENERIC_ALIAS_BLOCKLIST:
                    self.db.add_alias(product_id, al, "alias")

            self.db.update_document_extraction_status(document_id, "extracted", None)
            self.db.add_review(
                product_version_id=version_id,
                review_status="pending_review",
                reviewer="System Multimodal Extraction (Gemini)",
                notes=(
                    f"Extracted structured product knowledge from '{doc['document_name']}' "
                    f"({len(pages)} pages): {len(validated.variants)} variants, {len(validated.benefits)} benefits, "
                    f"{len(family_combos)} family combinations, {len(validated.waiting_periods)} waiting periods, "
                    f"{len(validated.exclusions)} exclusions, {len(validated.addons)} add-ons, "
                    f"{len(premium_rows)} pricing records. Pending administrator review."
                ),
            )

            return {
                "document_id": document_id,
                "product_id": product_id,
                "product_version_id": version_id,
                "extraction_status": "extracted",
                "approval_status": "pending_review",
                "premium_status": premium_status,
                "counts": {
                    "variants": len(validated.variants),
                    "family_combinations": len(family_combos),
                    "suitability_profiles": len(validated.suitability_profiles),
                    "benefits": len(validated.benefits),
                    "eligibility": len(validated.eligibility),
                    "waiting_periods": len(validated.waiting_periods),
                    "exclusions": len(validated.exclusions),
                    "addons": len(validated.addons),
                    "financial_limits": len(validated.financial_limits),
                    "premium_rates": len(premium_rows),
                    "discounts": len(validated.discounts),
                },
                "extracted_identity": ident.model_dump(),
            }
        except (json.JSONDecodeError, ValidationError, ProductExtractionError) as exc:
            self.db.update_document_extraction_status(document_id, "failed", str(exc))
            raise ProductExtractionError(str(exc)) from exc
        except Exception as exc:
            self.db.update_document_extraction_status(document_id, "failed", str(exc))
            raise ProductExtractionError(f"Unexpected extraction failure: {exc}") from exc
