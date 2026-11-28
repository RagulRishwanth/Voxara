"""Product Intelligence Administration, Review, Approval, Record Verification & Quotation/Scenario Engine."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from app.database.product_db import get_product_db
from app.schemas.product_intelligence import (
    ProductApproveRequest,
    ProductScenarioAssessment,
    ProductVersionEditRequest,
    QuotationCheckRequest,
    QuotationCheckResponse,
    RecordVerificationRequest,
)
from app.utils.validation import utc_now_iso


class ProductIntelligenceError(ValueError):
    """Raised on invalid product intelligence operations."""


class ProductIntelligenceService:
    def __init__(self) -> None:
        self.db = get_product_db()

    def get_dashboard_stats(self) -> Dict[str, int]:
        return self.db.get_dashboard_stats()

    def get_complete_record(
        self,
        product_id: str,
        version_id: Optional[str] = None,
        require_approved: bool = False,
    ) -> Dict[str, Any]:
        rec = self.db.assemble_complete_product_record(
            product_id=product_id,
            version_id=version_id,
            require_approved=require_approved,
        )
        if not rec:
            if require_approved:
                raise ProductIntelligenceError(
                    "No administrator-approved version exists for this product yet."
                )
            raise ProductIntelligenceError("Product not found.")
        return rec

    def edit_version(
        self,
        version_id: str,
        payload: ProductVersionEditRequest,
        reviewer: str,
    ) -> Dict[str, Any]:
        ver = self.db.get_version(version_id)
        if not ver:
            raise ProductIntelligenceError("Product version not found.")

        product_id = ver["product_id"]

        # Update parent product rich fields if provided
        prod_updates: Dict[str, Any] = {}
        for field in (
            "short_description",
            "detailed_description",
            "product_purpose",
            "intended_customer_segment",
            "problem_addressed",
            "key_differentiators",
            "sum_insured_range",
            "premium_status",
        ):
            val = getattr(payload, field, None)
            if val is not None:
                prod_updates[field] = val
        if payload.product_status is not None:
            prod_updates["status"] = payload.product_status
        if prod_updates:
            self.db.update_product_fields(product_id, prod_updates)

        # Update version metadata
        meta_updates: Dict[str, Any] = {}
        for field in ("uin", "variant", "version", "effective_from", "effective_to"):
            val = getattr(payload, field, None)
            if val is not None:
                meta_updates[field] = val
        if payload.cashless_info is not None:
            meta_updates["cashless_info"] = payload.cashless_info.model_dump()
        if meta_updates:
            self.db.update_version_metadata(version_id, meta_updates)

        if payload.aliases is not None:
            self.db.replace_aliases(product_id, [a.model_dump() for a in payload.aliases])

        self.db.replace_version_facts(
            product_version_id=version_id,
            variants=[v.model_dump() for v in payload.variants] if payload.variants is not None else None,
            family_combinations=[fc.model_dump() for fc in payload.family_combinations] if payload.family_combinations is not None else None,
            suitability_profiles=[s.model_dump() for s in payload.suitability_profiles] if payload.suitability_profiles is not None else None,
            benefits=[b.model_dump() for b in payload.benefits] if payload.benefits is not None else None,
            eligibility=[e.model_dump() for e in payload.eligibility] if payload.eligibility is not None else None,
            waiting_periods=[w.model_dump() for w in payload.waiting_periods] if payload.waiting_periods is not None else None,
            exclusions=[x.model_dump() for x in payload.exclusions] if payload.exclusions is not None else None,
            addons=[a.model_dump() for a in payload.addons] if payload.addons is not None else None,
            financial_limits=[fl.model_dump() for fl in payload.financial_limits] if payload.financial_limits is not None else None,
            premium_rates=[p.model_dump() for p in payload.premium_rates] if payload.premium_rates is not None else None,
            discounts=[d.model_dump() for d in payload.discounts] if payload.discounts is not None else None,
            only_replace_for_document=False,
        )

        self.db.add_review(
            product_version_id=version_id,
            review_status="edited",
            reviewer=reviewer,
            notes=payload.notes or "Administrator edited extracted product records.",
        )
        return self.get_complete_record(product_id, version_id=version_id)

    def verify_single_record(
        self,
        payload: RecordVerificationRequest,
        reviewer: str,
    ) -> Dict[str, Any]:
        updated = self.db.update_single_record_verification(
            table_key=payload.table,
            record_id=payload.record_id,
            verification_status=payload.verification_status,
        )
        if not updated:
            raise ProductIntelligenceError("Record not found in the specified table.")
        ver_id = updated.get("product_version_id")
        if ver_id:
            self.db.add_review(
                product_version_id=ver_id,
                review_status=f"record_{payload.verification_status}",
                reviewer=reviewer,
                notes=f"Marked {payload.table} record {payload.record_id[:8]} as '{payload.verification_status}'.",
            )
        return updated

    def review_and_approve(
        self,
        product_id: str,
        payload: ProductApproveRequest,
        reviewer: str,
    ) -> Dict[str, Any]:
        product = self.db.get_product_summary(product_id)
        if not product:
            raise ProductIntelligenceError("Product not found.")

        version_id = payload.product_version_id or product.get("current_version_id")
        if not version_id:
            raise ProductIntelligenceError("No product version found to review.")

        ver = self.db.get_version(version_id)
        if not ver or ver["product_id"] != product_id:
            raise ProductIntelligenceError("Specified product version does not belong to this product.")

        now = utc_now_iso()
        if payload.decision == "approved":
            for old_ver in self.db.list_versions(product_id):
                if old_ver["id"] != version_id and old_ver.get("approval_status") == "approved":
                    self.db.update_version_metadata(old_ver["id"], {"approval_status": "superseded"})

            self.db.update_version_metadata(
                version_id,
                {"approval_status": "approved", "verified_at": now},
            )
            self.db.mark_version_facts_verified(version_id, "verified")
            self.db.set_current_version(product_id, version_id)
        else:
            self.db.update_version_metadata(
                version_id,
                {"approval_status": "rejected", "verified_at": None},
            )
            self.db.mark_version_facts_verified(version_id, "rejected")

        self.db.add_review(
            product_version_id=version_id,
            review_status=payload.decision,
            reviewer=reviewer,
            notes=payload.notes or f"Product version {payload.decision} by {reviewer}.",
        )
        return self.get_complete_record(product_id, version_id=version_id)

    # ---------------- Quotation & Customer Scenario Eligibility Check ----------------
    @staticmethod
    def _build_combination_code(adults: int, children: int) -> str:
        if children <= 0:
            return f"{max(1, adults)}A"
        return f"{max(1, adults)}A+{children}C"

    @staticmethod
    def _assess_age_eligibility(
        rec: Dict[str, Any],
        member_ages: List[int],
        category_need: Optional[str],
    ) -> str:
        prod = rec["product"]
        elig_list = rec.get("eligibility") or []
        elig_text = " | ".join(
            f"{e.get('eligibility_type')}: {e.get('value') or ''} ({e.get('conditions') or ''})"
            for e in elig_list
        )
        low_blob = (
            f"{prod.get('product_name', '')} {prod.get('category', '')} "
            f"{prod.get('intended_customer_segment', '')} {elig_text}"
        ).lower()

        if not member_ages:
            if elig_list:
                age_rules = [e for e in elig_list if "age" in (e.get("eligibility_type") or "").lower()]
                if age_rules:
                    return "; ".join(f"{r['eligibility_type']}: {r.get('value')}" for r in age_rules[:3])
            return "Member ages not provided; check entry age rules before quoting."

        max_age = max(member_ages)
        min_age = min(member_ages)

        # Senior citizen plan detection (e.g. Senior First requires 60+ or 61+ years)
        if "senior" in low_blob:
            m = re.search(r"(?:min(?:imum)?|entry)[^0-9]{0,20}(\d{2})\s*(?:years?|yrs?)", low_blob)
            min_req = int(m.group(1)) if m else 60
            if max_age < min_req:
                return f"Not eligible by age — designed for senior citizens aged {min_req}+ years (oldest member is {max_age})."
            if min_age >= min_req:
                return f"Eligible by age — all member(s) meet the senior citizen entry age ({min_req}+ years)."
            return f"Partially senior ({min_age}–{max_age} yrs); confirm spouse/co-applicant minimum age rule in brochure ({elig_text[:140]})."

        # Check explicit max entry age if present in eligibility records
        for e in elig_list:
            et = (e.get("eligibility_type") or "").lower()
            val = (e.get("value") or "").lower()
            if "max" in et and "age" in et:
                if "no limit" in val or "no upper" in val or "lifelong" in val or "none" in val:
                    return f"Eligible by age ({min_age}–{max_age} yrs) — no upper entry age limit stated."
                nums = re.findall(r"\b(\d{2})\b", val)
                if nums:
                    cap = max(int(n) for n in nums)
                    if max_age > cap:
                        return f"Not eligible by age — maximum entry age stated is {cap} years (member age {max_age})."

        if category_need:
            need = category_need.lower()
            cat_l = (prod.get("category") or "").lower()
            if "critical" in need and "critical" not in cat_l and "criticare" not in prod.get("product_name", "").lower():
                return f"Ages ({min_age}–{max_age} yrs) checkable, but this is a {prod.get('category')} plan rather than standalone Critical Illness."
            if "accident" in need and "accident" not in cat_l and "pa" not in prod.get("product_name", "").lower():
                return f"Ages ({min_age}–{max_age} yrs) checkable, but this is a {prod.get('category')} plan rather than standalone Personal Accident."

        return f"Member ages ({', '.join(str(a) for a in member_ages)} yrs) — verify against printed entry age rules in eligibility section."

    def check_quotation_and_eligibility(self, req: QuotationCheckRequest) -> QuotationCheckResponse:
        combo_code = self._build_combination_code(req.adults_count, req.children_count)
        if req.product_id:
            products = [self.db.get_product_summary(req.product_id)]
            products = [p for p in products if p is not None]
        else:
            products = self.db.list_products()

        assessments: List[ProductScenarioAssessment] = []
        for p in products:
            rec = self.db.assemble_complete_product_record(
                p["id"],
                require_approved=not req.include_unapproved,
            )
            if not rec:
                continue

            prod = rec["product"]
            ver = rec.get("active_version") or {}
            combos = rec.get("family_combinations") or []
            matched_combo = next(
                (c for c in combos if (c.get("combination_code") or "").upper() == combo_code.upper()),
                None,
            )

            if matched_combo:
                combo_status = matched_combo.get("eligibility_status") or "not_specified"
                ev_parts = [matched_combo.get("conditions"), matched_combo.get("supporting_text")]
                if matched_combo.get("source_page"):
                    ev_parts.append(f"(Page {matched_combo['source_page']})")
                combo_evidence = " ".join(x for x in ev_parts if x) or None
            else:
                combo_status = "not_specified"
                combo_evidence = f"Combination {combo_code} is not explicitly specified in the supplied brochure."

            # Filter variants if user specified one
            variants = rec.get("variants") or []
            matching_variants = [v["variant_name"] for v in variants]
            if req.variant:
                matching_variants = [
                    vn for vn in matching_variants if req.variant.lower() in vn.lower()
                ]

            # Pricing check — NEVER convert illustrative premiums into official quotes!
            rates = rec.get("premium_rates") or []
            actual_match: Optional[float] = None
            illustrative_match: Optional[float] = None
            for r in rates:
                if r.get("premium_amount") is None:
                    continue
                if r.get("rate_type") == "actual_rate" and actual_match is None:
                    actual_match = float(r["premium_amount"])
                elif r.get("rate_type") == "illustrative_premium" and illustrative_match is None:
                    illustrative_match = float(r["premium_amount"])

            p_status = prod.get("premium_status") or "quotation_required"
            missing: List[str] = []
            if not req.member_ages:
                missing.append("Exact age of each insured member")
            if not req.pin_code and not req.rating_zone:
                missing.append("Customer PIN code / geographical rating zone")
            if not req.sum_insured:
                missing.append("Preferred Sum Insured")
            if p_status != "actual_rates_available":
                missing.append("Official insurer age/zone premium rate chart (not included in supplied brochure)")
            missing.append("Medical history / underwriting disclosure & applicable GST")

            if actual_match is not None and p_status == "actual_rates_available":
                premium_msg = f"Stored rate table entry: INR {actual_match:,.0f} (subject to final insurer underwriting & taxes)."
            elif illustrative_match is not None:
                premium_msg = (
                    f"Official personalised quotation required. (Brochure contains only an illustrative example of "
                    f"INR {illustrative_match:,.0f}; NOT a valid customer quote.)"
                )
            else:
                premium_msg = "Official personalised quotation required."

            age_note = self._assess_age_eligibility(rec, req.member_ages, req.category_need)

            assessments.append(
                ProductScenarioAssessment(
                    product_id=prod["id"],
                    product_name=prod["product_name"],
                    category=prod["category"],
                    uin=ver.get("uin"),
                    approval_status=ver.get("approval_status"),
                    combination_code=combo_code,
                    combination_status=combo_status,  # type: ignore[arg-type]
                    combination_evidence=combo_evidence,
                    age_eligibility_assessment=age_note,
                    matching_variants=matching_variants,
                    premium_status=p_status,  # type: ignore[arg-type]
                    matched_actual_premium=actual_match,
                    matched_illustrative_premium=illustrative_match,
                    premium_message=premium_msg,
                    missing_for_quotation=missing,
                )
            )

        # Sort eligible plans to the top, followed by requires_insurer_confirmation, not_specified, not_eligible
        order = {"eligible": 0, "requires_insurer_confirmation": 1, "not_specified": 2, "not_eligible": 3}
        assessments.sort(key=lambda a: (order.get(a.combination_status, 9), a.product_name))

        return QuotationCheckResponse(combination_code=combo_code, assessments=assessments)
