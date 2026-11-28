"""Google Gemini Conversation Intelligence Engine.

Uses the official `google-genai` SDK with `GEMINI_MODEL` strictly from environment variables,
structured JSON output, retry handling on transient server errors, and strict Pydantic validation.
"""

from __future__ import annotations

import json
import logging
import time
from typing import Any, Dict, List, Optional, Tuple

from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import ValidationError

from app.config.settings import get_settings
from app.schemas.intelligence import CustomerIntelligenceSchema

logger = logging.getLogger(__name__)


class GeminiIntelligenceError(RuntimeError):
    """Raised when Gemini analysis or structured JSON validation fails."""


class GeminiService:
    def __init__(self) -> None:
        self.settings = get_settings()

    def _require_config(self, override_api_key: Optional[str] = None) -> Tuple[str, str]:
        api_key = (override_api_key or "").strip()
        model = self.settings.gemini_model.strip() or "gemini-2.5-flash"
        if not api_key:
            raise GeminiIntelligenceError(
                "Google Gemini API key is not configured for your account. "
                "Please open Settings → API Configuration to add your Gemini API key and retry."
            )
        return api_key, model

    def _build_prompt(
        self,
        transcript: str,
        customer_context: Optional[Dict[str, Any]] = None,
        meeting_metadata: Optional[Dict[str, Any]] = None,
        matched_products: Optional[List[Dict[str, Any]]] = None,
        approved_product_records: Optional[List[Dict[str, Any]]] = None,
    ) -> str:
        context_block = ""
        if customer_context:
            safe_ctx = {
                k: v
                for k, v in customer_context.items()
                if k in ("name", "age", "family_size", "location") and v is not None
            }
            if safe_ctx:
                context_block += f"\nEXISTING CUSTOMER PROFILE ON FILE (verify against transcript, do not invent extra fields):\n{json.dumps(safe_ctx, ensure_ascii=False)}\n"

        if meeting_metadata:
            safe_meta = {
                k: v
                for k, v in meeting_metadata.items()
                if k in ("title", "language", "meeting_date", "duration_seconds") and v is not None
            }
            if safe_meta:
                context_block += f"\nMEETING METADATA:\n{json.dumps(safe_meta, ensure_ascii=False)}\n"

        product_block = ""
        if approved_product_records:
            compact_records = []
            match_map = {m["product_id"]: m for m in (matched_products or [])}
            for rec in approved_product_records:
                prod = rec["product"]
                ver = rec.get("active_version") or {}
                m_info = match_map.get(prod["id"]) or {}
                compact_records.append(
                    {
                        "product_id": prod["id"],
                        "product_version_id": ver.get("id"),
                        "insurer": rec["insurer"]["name"],
                        "product_name": prod["product_name"],
                        "short_description": prod.get("short_description"),
                        "category": prod["category"],
                        "sum_insured_range": prod.get("sum_insured_range"),
                        "premium_status": prod.get("premium_status", "quotation_required"),
                        "uin": ver.get("uin"),
                        "variant": ver.get("variant"),
                        "version": ver.get("version"),
                        "identification_status": m_info.get("identification_status", "exact"),
                        "mention_count": m_info.get("mention_count", 1),
                        "uncertainty_note": m_info.get("uncertainty_note"),
                        "aliases": [a["alias"] for a in rec.get("aliases", [])],
                        "variants": [
                            {
                                "variant_name": v["variant_name"],
                                "sum_insured_options": v.get("sum_insured_options"),
                                "room_category": v.get("room_category"),
                                "co_payment": v.get("co_payment"),
                                "differences": v.get("differences_from_others"),
                            }
                            for v in rec.get("variants", [])[:8]
                        ],
                        "family_combinations": [
                            {
                                "code": fc["combination_code"],
                                "status": fc["eligibility_status"],
                                "conditions": fc.get("conditions"),
                            }
                            for fc in rec.get("family_combinations", [])[:10]
                        ],
                        "benefits": [
                            {
                                "name": b["benefit_name"],
                                "plain_language": b.get("plain_language_explanation"),
                                "description": b.get("description"),
                                "limits": b.get("limits") or b.get("coverage_amount"),
                                "conditions": b.get("conditions"),
                                "source": f"{b.get('source_document_name') or 'Official PDF'} p.{b.get('source_page') or '?'}",
                            }
                            for b in rec.get("benefits", [])[:25]
                        ],
                        "addons": [
                            {
                                "name": a["addon_name"],
                                "benefit": a.get("benefit_provided") or a.get("description"),
                                "is_optional": a.get("is_optional", True),
                                "addon_uin": a.get("addon_uin"),
                            }
                            for a in rec.get("addons", [])[:15]
                        ],
                        "cashless_info": ver.get("cashless_info"),
                        "eligibility": [
                            {
                                "type": e["eligibility_type"],
                                "value": e.get("value"),
                                "conditions": e.get("conditions"),
                            }
                            for e in rec.get("eligibility", [])[:15]
                        ],
                        "waiting_periods": [
                            {
                                "type": w["waiting_period_type"],
                                "duration": w.get("duration"),
                                "conditions": w.get("applicable_conditions"),
                            }
                            for w in rec.get("waiting_periods", [])[:10]
                        ],
                        "exclusions": [
                            {"name": x["exclusion_name"], "description": x.get("description")}
                            for x in rec.get("exclusions", [])[:15]
                        ],
                        "official_premium_rates": [
                            {
                                "rate_type": pr.get("rate_type"),
                                "age_band": pr.get("age_band"),
                                "insured_composition": pr.get("insured_composition"),
                                "sum_insured": pr.get("sum_insured"),
                                "premium_amount": pr.get("premium_amount"),
                                "quote_required": pr.get("quote_required", True),
                                "conditions": pr.get("applicable_conditions"),
                            }
                            for pr in rec.get("premium_rates", [])[:15]
                        ],
                    }
                )

            product_block = f"""
VERIFIED OFFICIAL INSURANCE PRODUCT RECORDS MATCHED IN THIS TRANSCRIPT (FROM APPROVED DATABASE):
{json.dumps(compact_records, ensure_ascii=False, indent=2)}

PRODUCT DISCUSSION & CUSTOMER REACTION ANALYSIS RULES:
- Populate `product_analysis` ONLY for the products provided above that were actually discussed in the transcript.
- Use the EXACT `product_id`, `product_version_id`, `product_name`, `uin`, `version`, `mention_count`, and `identification_status` from the provided records above.
- If a specific product variant (e.g. Gold+, Diamond+, Platinum+, Titanium+, Bronze+) was mentioned, set `variant_discussed` to that exact variant name; otherwise null.
- For each product, classify `customer_interest` strictly as one of:
  "Positive Interest", "Conditional Interest", "Negative Reaction", "Neutral", "Undecided", "Not Enough Evidence".
  NEVER assume that mentioning a product equals Positive Interest.
- For each product feature discussed, add an entry in `feature_reactions` with:
  - `feature_name`: verified benefit/feature name
  - `reaction`: strictly one of "Positive", "Negative", "Neutral", "Question / Clarification", "Not Discussed"
  - `evidence`: verbatim transcript excerpt supporting this reaction
  - `speaker_attribution`: "customer", "agent", or "unknown" (mark "unknown" whenever speaker identity is not clear from the transcript!)
  - `attribution_confidence`: "high", "medium", or "low"
- Populate `agent_explained_features`, `customer_asked_about`, `compared_with_other_products`, `needs_clarification`, `objections` (only genuine customer objections with verbatim evidence), and `recommended_advisor_follow_up`.
- PREMIUM ACCURACY: NEVER invent or estimate customer premiums, and NEVER treat `illustrative_premium` examples as valid quotes. Unless the customer's exact age band, family size, and sum insured match an `actual_rate` record with `quote_required: false`, set `premium_guidance` strictly to: "Official personalised quotation required."
"""
        else:
            product_block = """
NO SPECIFIC APPROVED INSURANCE PRODUCT WAS MATCHED IN THIS TRANSCRIPT:
- Leave `product_analysis` as an empty array `[]`. Do NOT invent a product name or assume a specific product from generic terms like "health insurance" or "waiting period".
"""

        return f"""You are Voxara, an expert AI conversation intelligence engine built for Indian insurance agents.

Analyze the following customer-agent meeting transcript. The transcript may contain Tamil, English, Tamil-English code-mixed speech, or other Indian languages.

STRICT GROUNDING & ACCURACY RULES:
1. Return valid JSON ONLY matching the exact schema below. Do NOT wrap in Markdown fences.
2. Use null for any information not explicitly present in the transcript (or provided customer profile).
3. NEVER invent customer names, ages, family members, locations, income, medical conditions, policy names, premiums, or policy benefits.
4. NEVER fabricate objections that were not actually expressed by the customer. Do NOT classify a customer preference (such as preferring a shorter waiting period or cashless hospitals) automatically as an objection.
5. Convert financial amounts into numeric INR values (e.g., 15000, not "15,000 rupees").
6. Distinguish explicit customer statements from contextual inferences or agent suggestions.
7. Include short verbatim transcript excerpts in the `evidence` array for important extracted fields (especially budget, insurance type, waiting period preference, objections, and buying intent). Classify each evidence item strictly as one of:
   - "explicitly_stated"
   - "contextually_inferred"
   - "requires_confirmation"
8. List any details that need explicit verification by the agent in `requires_agent_confirmation`.
9. List details the agent still needs to collect (e.g. age of family members, family size, desired sum insured, existing coverage, voluntarily disclosed medical history) in `missing_information` — do NOT infer missing values.
10. Buying intent classification rules (`buying_intent.level`):
    - "high": Customer explicitly asks for quotes/proposals, shares budget + requirements clearly, or requests immediate next step to buy.
    - "medium": Customer states a clear insurance need or budget/preference, but needs options, comparisons, or more details before deciding.
    - "low": Exploratory chat, unclear need, strong hesitation, or no active interest stated.
11. `recommended_next_action.suggested_follow_up_timeline`: ONLY populate if a timeline is grounded in the conversation; otherwise set to null.
12. `whatsapp_follow_up.message`: Write a polite, warm, professional message suitable for an Indian insurance customer with personalized greeting (use customer name only if known, otherwise polite general greeting), their stated requirement, relevant next step, and polite closing. Never fabricate policy quotes or guarantees.
13. Write `meeting_summary`, `key_discussion_points`, `unresolved_questions`, `recommended_next_action`, and `buying_intent.reason` in clear, concise professional English.
{context_block}{product_block}
REQUIRED JSON SCHEMA:
{{
  "customer_profile": {{
    "name": null,
    "age": null,
    "family_size": null,
    "location": null
  }},
  "insurance_requirements": {{
    "insurance_type": null,
    "coverage_requirement": null,
    "annual_budget_inr": null,
    "preferred_policy_features": [],
    "waiting_period_preference": null
  }},
  "customer_preferences": [],
  "customer_concerns": [],
  "objections": [],
  "buying_intent": {{
    "level": "low",
    "reason": null
  }},
  "missing_information": [],
  "meeting_summary": null,
  "recommended_next_action": {{
    "action": null,
    "reason": null,
    "priority": "medium",
    "suggested_follow_up_timeline": null
  }},
  "whatsapp_follow_up": {{
    "message": null
  }},
  "key_discussion_points": [],
  "unresolved_questions": [],
  "evidence": [
    {{
      "field": "insurance_requirements.annual_budget_inr",
      "classification": "explicitly_stated",
      "quote": "verbatim excerpt from transcript",
      "needs_agent_confirmation": false
    }}
  ],
  "requires_agent_confirmation": [],
  "product_analysis": []
}}

CONVERSATION TRANSCRIPT:
{transcript}
"""

    def analyze_transcript(
        self,
        transcript: str,
        customer_context: Optional[Dict[str, Any]] = None,
        meeting_metadata: Optional[Dict[str, Any]] = None,
        matched_products: Optional[List[Dict[str, Any]]] = None,
        approved_product_records: Optional[List[Dict[str, Any]]] = None,
        api_key: Optional[str] = None,
    ) -> Tuple[CustomerIntelligenceSchema, str]:
        """Run single-call Gemini structured JSON analysis (including matched approved product records) and validate via Pydantic."""
        if not transcript or not transcript.strip():
            raise GeminiIntelligenceError("Cannot analyze an empty transcript.")

        resolved_key, model = self._require_config(api_key)
        client = genai.Client(api_key=resolved_key)
        prompt = self._build_prompt(
            transcript.strip(),
            customer_context,
            meeting_metadata,
            matched_products=matched_products,
            approved_product_records=approved_product_records,
        )

        raw_text: Optional[str] = None
        last_error: Optional[Exception] = None

        # Retry transient 5xx server errors with exponential backoff (matching tested test_gemini.py)
        for attempt in range(4):
            try:
                response = client.models.generate_content(
                    model=model,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        response_schema=CustomerIntelligenceSchema,
                        temperature=0.2,
                    ),
                )
                raw_text = response.text
                break
            except genai_errors.ServerError as exc:
                last_error = exc
                if attempt == 3:
                    break
                wait_seconds = 2 ** (attempt + 1)
                logger.warning("Gemini temporary ServerError (attempt %d/4). Retrying in %ds...", attempt + 1, wait_seconds)
                time.sleep(wait_seconds)
            except genai_errors.APIError as exc:
                # Some Gemini models reject complex response_schema; retry once with plain JSON mime type
                if attempt == 0 and "schema" in str(exc).lower():
                    try:
                        response = client.models.generate_content(
                            model=model,
                            contents=prompt,
                            config=types.GenerateContentConfig(
                                response_mime_type="application/json",
                                temperature=0.2,
                            ),
                        )
                        raw_text = response.text
                        break
                    except Exception as fallback_exc:
                        raise GeminiIntelligenceError(f"Gemini API error: {fallback_exc}") from fallback_exc
                raise GeminiIntelligenceError(f"Gemini API error: {exc}") from exc
            except Exception as exc:
                raise GeminiIntelligenceError(f"Unexpected error calling Gemini API: {exc}") from exc

        if raw_text is None:
            raise GeminiIntelligenceError(
                f"Gemini API is temporarily unavailable after retries: {last_error}"
            )

        cleaned = raw_text.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.strip("`")
            if cleaned.lower().startswith("json"):
                cleaned = cleaned[4:].strip()

        try:
            parsed = json.loads(cleaned)
        except json.JSONDecodeError as exc:
            raise GeminiIntelligenceError(
                f"Gemini returned invalid JSON that could not be parsed: {exc}"
            ) from exc

        try:
            validated = CustomerIntelligenceSchema.model_validate(parsed)
        except ValidationError as exc:
            raise GeminiIntelligenceError(
                f"Gemini output failed Pydantic schema validation: {exc}"
            ) from exc

        return validated, model
