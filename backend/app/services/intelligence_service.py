"""Intelligence orchestration service (integrates deterministic database product matching into single Gemini call)."""

from __future__ import annotations

from typing import Any, Dict

from app.database.product_db import get_product_db
from app.database.supabase import get_db_repository
from app.services.api_key_service import ApiKeyService, MissingUserApiKeyError
from app.services.custom_provider_service import CustomProviderError, analyze_with_custom_llm_provider
from app.services.gemini_service import GeminiIntelligenceError, GeminiService
from app.services.product_matching_service import ProductMatchingService


class IntelligenceService:
    def __init__(self) -> None:
        self.db = get_db_repository()
        self.product_db = get_product_db()
        self.matching_service = ProductMatchingService()
        self.gemini = GeminiService()
        self.api_keys = ApiKeyService()

    def analyze_meeting(self, meeting_id: str, use_edited_transcript: bool = False) -> Dict[str, Any]:
        meeting = self.db.get_meeting(meeting_id)
        if not meeting:
            raise GeminiIntelligenceError("Meeting not found.")

        transcript_row = self.db.get_transcript(meeting_id)
        if not transcript_row:
            raise GeminiIntelligenceError("No transcript found for this meeting. Transcribe audio first.")

        using_edited = bool(use_edited_transcript and transcript_row.get("edited_transcript"))
        transcript_text = (
            transcript_row.get("edited_transcript")
            if using_edited
            else transcript_row.get("original_transcript")
        )
        if not transcript_text:
            raise GeminiIntelligenceError("Transcript text is empty.")

        self.db.set_transcript_analysis_source(meeting_id, "edited" if using_edited else "original")

        customer = self.db.get_customer(meeting["customer_id"]) or {}

        # Deterministic, zero-RAG product matching against approved relational DB records
        matched_candidates, approved_product_records = self.matching_service.retrieve_approved_records_for_transcript(
            transcript_text
        )

        # Stage: analyzing (single Gemini call receiving transcript + matched approved product records)
        self.db.update_meeting(
            meeting_id,
            {"processing_status": "analyzing", "failed_stage": None, "error_message": None},
        )

        # Check if the user has activated a custom LLM provider; otherwise use default Google Gemini
        custom_llm = self.api_keys.resolve_active_custom_provider(meeting.get("agent_id"), "llm")
        if custom_llm:
            prompt = self.gemini._build_prompt(
                transcript=transcript_text,
                customer_context=customer,
                meeting_metadata=meeting,
                matched_products=matched_candidates,
                approved_product_records=approved_product_records,
            )
            try:
                validated, model_used = analyze_with_custom_llm_provider(
                    provider_name=custom_llm["provider_name"],
                    api_key=custom_llm["api_key"],
                    base_url=custom_llm.get("base_url"),
                    model_name=custom_llm.get("model_name"),
                    prompt=prompt,
                )
            except CustomProviderError as exc:
                raise GeminiIntelligenceError(str(exc)) from exc
        else:
            try:
                user_gemini_key = self.api_keys.resolve_key_for_user(
                    user_id=meeting.get("agent_id"),
                    provider="gemini",
                )
            except MissingUserApiKeyError as exc:
                raise GeminiIntelligenceError(str(exc)) from exc

            validated, model_used = self.gemini.analyze_transcript(
                transcript=transcript_text,
                customer_context=customer,
                meeting_metadata=meeting,
                matched_products=matched_candidates,
                approved_product_records=approved_product_records,
                api_key=user_gemini_key,
            )

        # Stage: extracting_requirements (validating & normalizing structured JSON)
        self.db.update_meeting(meeting_id, {"processing_status": "extracting_requirements"})
        structured_dict = validated.model_dump(mode="json")

        # Safeguard: ensure only genuinely matched & approved product IDs are persisted into meeting_product_mentions
        allowed_pids = {c["product_id"]: c for c in matched_candidates if c.get("is_approved_for_analysis")}
        persisted_mentions = []
        for item in structured_dict.get("product_analysis") or []:
            pid = item.get("product_id")
            if pid not in allowed_pids:
                continue
            cand = allowed_pids[pid]
            item["product_version_id"] = cand.get("product_version_id")
            item["product_name"] = cand["product_name"]
            item["uin"] = cand.get("uin")
            item["version"] = cand.get("version")
            item["mention_count"] = cand.get("mention_count", 1)
            item["identification_status"] = cand.get("identification_status", "exact")
            if not item.get("premium_guidance"):
                item["premium_guidance"] = "Official personalised quotation required."
            persisted_mentions.append(item)

        # If a deterministic approved product matched in transcript, guarantee it is represented even if Gemini omitted it
        seen_in_out = {x["product_id"] for x in persisted_mentions}
        for pid, cand in allowed_pids.items():
            if pid not in seen_in_out:
                persisted_mentions.append(
                    {
                        "product_id": pid,
                        "product_version_id": cand.get("product_version_id"),
                        "product_name": cand["product_name"],
                        "uin": cand.get("uin"),
                        "version": cand.get("version"),
                        "mention_count": cand.get("mention_count", 1),
                        "identification_status": cand.get("identification_status", "exact"),
                        "customer_interest": "Not Enough Evidence",
                        "supporting_evidence": cand.get("uncertainty_note"),
                        "agent_explained_features": [],
                        "customer_asked_about": [],
                        "compared_with_other_products": False,
                        "needs_clarification": [cand["uncertainty_note"]] if cand.get("uncertainty_note") else [],
                        "feature_reactions": [],
                        "objections": [],
                        "recommended_advisor_follow_up": None,
                        "premium_guidance": "Official personalised quotation required.",
                        "analysis_status": "completed",
                    }
                )

        structured_dict["product_analysis"] = persisted_mentions

        # Stage: generating_insights (persisting insights, meeting-specific product analysis & follow-up draft)
        self.db.update_meeting(meeting_id, {"processing_status": "generating_insights"})
        self.product_db.save_meeting_product_analysis(meeting_id, persisted_mentions)

        intel_row = self.db.upsert_intelligence(
            meeting_id=meeting_id,
            structured_json=structured_dict,
            model_used=model_used,
            agent_approved=False,
            approval_status="pending_advisor_review",
        )

        whatsapp_msg = (structured_dict.get("whatsapp_follow_up") or {}).get("message")
        if whatsapp_msg:
            self.db.upsert_meeting_followup(
                meeting_id=meeting_id,
                customer_id=meeting["customer_id"],
                message=whatsapp_msg,
            )

        return intel_row
