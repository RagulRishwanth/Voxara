"""Deterministic Product Matching Service (NO RAG, NO Embeddings, NO LLM Calls).

Matches explicit insurance product names, approved aliases, and UINs in a meeting transcript
against the relational product database:
1. Exact product name / UIN / alias match using word-boundary regex (longest match first so
   'ReAssure 2.0' is matched cleanly and does NOT double-match 'ReAssure').
2. Controlled ambiguity detection: when a short/bare name (e.g. 'ReAssure') could refer to
   multiple products/versions (e.g. 'ReAssure' vs 'ReAssure 2.0'), flags `identification_status='ambiguous'`
   with an explicit uncertainty note.
3. Strict negative guard: NEVER matches generic insurance phrases ('health insurance',
   'family health insurance', 'waiting period', 'restoration', etc.) to a specific product.
4. Only returns APPROVED product versions (`approval_status == 'approved'`) for meeting analysis.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Set, Tuple

from app.database.product_db import get_product_db


GENERIC_TERMS_BLOCKLIST: Set[str] = {
    "health insurance",
    "family health insurance",
    "family floater",
    "family floater health insurance",
    "health plan",
    "medical insurance",
    "mediclaim",
    "insurance",
    "policy",
    "plan",
    "premium",
    "waiting period",
    "sum insured",
    "restoration",
    "cashless",
    "no claim bonus",
    "niva bupa",
    "niva bupa health insurance",
    "niva bupa health insurance company limited",
}


def _compile_term_pattern(term: str) -> re.Pattern:
    """Build case-insensitive boundary-aware regex handling spaces, hyphens, dots (e.g. 'ReAssure 2.0' / 'Re Assure 2.0')."""
    normalized = term.strip()
    # Allow flexible whitespace or hyphen between tokens
    parts = [re.escape(p) for p in re.split(r"[\s\-]+", normalized) if p]
    body = r"[\s\-]+".join(parts)
    return re.compile(rf"(?<![A-Za-z0-9]){body}(?![A-Za-z0-9])", re.IGNORECASE)


class ProductMatchingService:
    def __init__(self) -> None:
        self.db = get_product_db()

    def match_transcript(
        self,
        transcript: str,
        include_unapproved: bool = False,
    ) -> Dict[str, Any]:
        """Deterministically identify products mentioned in a transcript without RAG or LLM."""
        if not transcript or not transcript.strip():
            return {"matched_products": [], "ambiguous_matches": [], "unapproved_matches": []}

        products = self.db.list_products()
        aliases_rows = self.db.list_all_aliases()

        product_map = {p["id"]: p for p in products}
        # Build list of (term, alias_type, product_id) sorted by length descending (longest match wins!)
        candidates: List[Tuple[str, str, str]] = []
        seen_pairs: Set[Tuple[str, str]] = set()

        for p in products:
            pname = (p.get("product_name") or "").strip()
            if pname and pname.lower() not in GENERIC_TERMS_BLOCKLIST:
                key = (pname.lower(), p["id"])
                if key not in seen_pairs:
                    seen_pairs.add(key)
                    candidates.append((pname, "exact", p["id"]))
            uin = (p.get("uin") or "").strip()
            if uin and len(uin) >= 8:
                key = (uin.lower(), p["id"])
                if key not in seen_pairs:
                    seen_pairs.add(key)
                    candidates.append((uin, "uin", p["id"]))

        for al in aliases_rows:
            term = (al.get("alias") or "").strip()
            pid = al["product_id"]
            if pid not in product_map or not term or len(term) < 4:
                continue
            if term.lower() in GENERIC_TERMS_BLOCKLIST:
                continue
            key = (term.lower(), pid)
            if key not in seen_pairs:
                seen_pairs.add(key)
                candidates.append((term, al.get("alias_type") or "alias", pid))

        # Sort longest terms first so "ReAssure 2.0" claims its span before bare "ReAssure"
        candidates.sort(key=lambda item: len(item[0]), reverse=True)

        # Track character spans already claimed by a more specific product name
        claimed_spans: List[Tuple[int, int]] = []
        product_hits: Dict[str, Dict[str, Any]] = {}
        term_to_products: Dict[str, Set[str]] = {}

        for term, _, pid in candidates:
            term_to_products.setdefault(term.lower(), set()).add(pid)

        def _overlaps(start: int, end: int) -> bool:
            return any(not (end <= cs or start >= ce) for cs, ce in claimed_spans)

        # Group candidates by normalized term (longest first)
        ordered_unique_terms: List[str] = []
        seen_t: Set[str] = set()
        for term, _, _ in candidates:
            tl = term.lower()
            if tl not in seen_t:
                seen_t.add(tl)
                ordered_unique_terms.append(term)

        term_type_lookup = {(t.lower(), pid): atype for t, atype, pid in candidates}

        for term in ordered_unique_terms:
            pattern = _compile_term_pattern(term)
            new_spans: List[Tuple[int, int]] = []
            for match in pattern.finditer(transcript):
                s, e = match.span()
                if not _overlaps(s, e):
                    new_spans.append((s, e))

            if not new_spans:
                continue

            claimed_spans.extend(new_spans)
            pids = sorted(term_to_products[term.lower()])

            # Check if this bare term is also a prefix of another product name (e.g. "ReAssure" when "ReAssure 2.0" exists)
            prefix_siblings = [
                p["id"]
                for p in products
                if p["id"] not in pids
                and p["product_name"].lower().startswith(term.lower() + " ")
            ]
            is_ambiguous = len(pids) > 1 or (len(prefix_siblings) > 0 and term.lower() == product_map[pids[0]]["product_name"].lower())
            all_target_pids = pids + prefix_siblings if is_ambiguous else pids

            for pid in all_target_pids:
                p = product_map[pid]
                atype = term_type_lookup.get((term.lower(), pid), "alias")
                id_status = "ambiguous" if is_ambiguous else ("exact" if atype in ("exact", "uin") else "alias")
                uncertainty = None
                if is_ambiguous:
                    names = ", ".join(product_map[x]["product_name"] for x in all_target_pids)
                    uncertainty = (
                        f"Transcript mentioned '{term}', which may refer to multiple products/versions ({names}). "
                        "Advisor confirmation required."
                    )

                if pid not in product_hits:
                    product_hits[pid] = {
                        "product": p,
                        "matched_terms": [],
                        "mention_count": 0,
                        "identification_status": id_status,
                        "uncertainty_note": uncertainty,
                    }
                if term not in product_hits[pid]["matched_terms"]:
                    product_hits[pid]["matched_terms"].append(term)
                product_hits[pid]["mention_count"] += len(new_spans)
                # Prefer exact/alias over ambiguous if a specific match was also found earlier
                if product_hits[pid]["identification_status"] == "ambiguous" and id_status in ("exact", "alias"):
                    product_hits[pid]["identification_status"] = id_status
                    product_hits[pid]["uncertainty_note"] = None

        matched_approved: List[Dict[str, Any]] = []
        ambiguous_list: List[Dict[str, Any]] = []
        unapproved_list: List[Dict[str, Any]] = []

        for pid, hit in product_hits.items():
            p = hit["product"]
            complete_approved = self.db.assemble_complete_product_record(pid, require_approved=True)
            is_approved = complete_approved is not None
            active_ver = (complete_approved or {}).get("active_version")

            entry = {
                "product_id": pid,
                "product_version_id": active_ver["id"] if active_ver else p.get("current_version_id"),
                "product_name": p["product_name"],
                "insurer_name": p.get("insurer_name") or "",
                "uin": (active_ver or {}).get("uin") or p.get("uin"),
                "variant": (active_ver or {}).get("variant") or p.get("variant"),
                "version": (active_ver or {}).get("version") or p.get("version"),
                "approval_status": (active_ver or {}).get("approval_status") or p.get("approval_status"),
                "identification_status": hit["identification_status"],
                "matched_terms": hit["matched_terms"],
                "mention_count": hit["mention_count"],
                "uncertainty_note": hit["uncertainty_note"],
                "is_approved_for_analysis": is_approved,
            }

            if not is_approved:
                entry["identification_status"] = "unverified"
                entry["uncertainty_note"] = (
                    entry["uncertainty_note"]
                    or "Product matched in transcript, but no administrator-approved version exists yet. Excluded from verified meeting facts."
                )
                unapproved_list.append(entry)
                if include_unapproved:
                    matched_approved.append(entry)
            elif hit["identification_status"] == "ambiguous":
                ambiguous_list.append(entry)
                matched_approved.append(entry)
            else:
                matched_approved.append(entry)

        return {
            "matched_products": matched_approved,
            "ambiguous_matches": ambiguous_list,
            "unapproved_matches": unapproved_list,
        }

    def retrieve_approved_records_for_transcript(self, transcript: str) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        """Return (match_candidates, complete_approved_records) ready for single-call Gemini meeting analysis."""
        match_result = self.match_transcript(transcript, include_unapproved=False)
        candidates = match_result["matched_products"]
        complete_records: List[Dict[str, Any]] = []
        for cand in candidates:
            if not cand.get("is_approved_for_analysis"):
                continue
            rec = self.db.assemble_complete_product_record(
                cand["product_id"],
                version_id=cand.get("product_version_id"),
                require_approved=True,
            )
            if rec:
                complete_records.append(rec)
        return candidates, complete_records
