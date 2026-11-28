"""Relational SQLite repository for Comprehensive Structured Insurance Product Knowledge Database.

Uses the existing InsureVoice SQLite database (`backend/data/insurevoice.db`)
with strict foreign keys, indexes, uniqueness constraints, and page-level source traceability.
NO vector database, NO embeddings, NO RAG.
"""

from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.config.settings import get_settings
from app.utils.validation import utc_now_iso


FACT_TABLE_MAP: Dict[str, str] = {
    "variants": "product_variants",
    "family_combinations": "product_family_combinations",
    "suitability_profiles": "product_suitability_profiles",
    "benefits": "product_benefits",
    "eligibility": "product_eligibility",
    "waiting_periods": "product_waiting_periods",
    "exclusions": "product_exclusions",
    "addons": "product_addons",
    "financial_limits": "product_financial_limits",
    "premium_rates": "product_premium_rates",
    "discounts": "product_discounts",
}


class ProductIntelligenceRepository:
    def __init__(self, db_path: Path):
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._init_schema()
        self._seed_initial_insurer()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    @staticmethod
    def _ensure_column(conn: sqlite3.Connection, table: str, column: str, definition: str) -> None:
        cols = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}
        if column not in cols:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")

    def _init_schema(self) -> None:
        with self._lock, self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS insurers (
                    id TEXT PRIMARY KEY,
                    name TEXT UNIQUE NOT NULL,
                    official_website TEXT NOT NULL,
                    allowed_domains TEXT NOT NULL DEFAULT '[]',
                    status TEXT NOT NULL DEFAULT 'active',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS insurance_products (
                    id TEXT PRIMARY KEY,
                    insurer_id TEXT NOT NULL REFERENCES insurers(id) ON DELETE CASCADE,
                    product_name TEXT NOT NULL,
                    category TEXT NOT NULL DEFAULT 'Health Insurance',
                    product_type TEXT NOT NULL DEFAULT 'Retail Health Insurance',
                    short_description TEXT,
                    detailed_description TEXT,
                    product_purpose TEXT,
                    intended_customer_segment TEXT,
                    problem_addressed TEXT,
                    key_differentiators TEXT,
                    sum_insured_range TEXT,
                    premium_status TEXT NOT NULL DEFAULT 'quotation_required',
                    current_version_id TEXT,
                    status TEXT NOT NULL DEFAULT 'active',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    UNIQUE (insurer_id, product_name)
                );
                CREATE INDEX IF NOT EXISTS idx_ip_insurer ON insurance_products (insurer_id);
                CREATE INDEX IF NOT EXISTS idx_ip_category ON insurance_products (category);

                CREATE TABLE IF NOT EXISTS product_versions (
                    id TEXT PRIMARY KEY,
                    product_id TEXT NOT NULL REFERENCES insurance_products(id) ON DELETE CASCADE,
                    uin TEXT,
                    variant TEXT,
                    version TEXT NOT NULL DEFAULT '1.0',
                    effective_from TEXT,
                    effective_to TEXT,
                    approval_status TEXT NOT NULL DEFAULT 'pending_review',
                    verified_at TEXT,
                    cashless_info TEXT,
                    exclusions_complete_in_doc INTEGER NOT NULL DEFAULT 0,
                    missing_information_notes TEXT DEFAULT '[]',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_pv_product ON product_versions (product_id);
                CREATE INDEX IF NOT EXISTS idx_pv_uin ON product_versions (uin);
                CREATE INDEX IF NOT EXISTS idx_pv_approval ON product_versions (approval_status);

                CREATE TABLE IF NOT EXISTS product_documents (
                    id TEXT PRIMARY KEY,
                    product_version_id TEXT NOT NULL REFERENCES product_versions(id) ON DELETE CASCADE,
                    document_name TEXT NOT NULL,
                    document_type TEXT NOT NULL DEFAULT 'brochure',
                    source_url TEXT,
                    local_storage_path TEXT NOT NULL,
                    checksum TEXT NOT NULL,
                    retrieved_at TEXT NOT NULL,
                    page_count INTEGER NOT NULL DEFAULT 0,
                    extraction_status TEXT NOT NULL DEFAULT 'uploaded',
                    extraction_error TEXT,
                    created_at TEXT NOT NULL,
                    UNIQUE (product_version_id, checksum)
                );
                CREATE INDEX IF NOT EXISTS idx_pd_version ON product_documents (product_version_id);
                CREATE INDEX IF NOT EXISTS idx_pd_checksum ON product_documents (checksum);

                CREATE TABLE IF NOT EXISTS product_variants (
                    id TEXT PRIMARY KEY,
                    product_version_id TEXT NOT NULL REFERENCES product_versions(id) ON DELETE CASCADE,
                    variant_name TEXT NOT NULL,
                    sum_insured_options TEXT,
                    included_benefits TEXT,
                    differences_from_others TEXT,
                    waiting_periods_summary TEXT,
                    co_payment TEXT,
                    deductible TEXT,
                    room_category TEXT,
                    optional_benefits TEXT,
                    restrictions TEXT,
                    source_document_id TEXT REFERENCES product_documents(id) ON DELETE SET NULL,
                    source_page INTEGER,
                    supporting_text TEXT,
                    extracted_at TEXT NOT NULL,
                    verification_status TEXT NOT NULL DEFAULT 'pending_review'
                );
                CREATE INDEX IF NOT EXISTS idx_pvar_version ON product_variants (product_version_id);

                CREATE TABLE IF NOT EXISTS product_family_combinations (
                    id TEXT PRIMARY KEY,
                    product_version_id TEXT NOT NULL REFERENCES product_versions(id) ON DELETE CASCADE,
                    combination_code TEXT NOT NULL,
                    combination_label TEXT NOT NULL,
                    adults_count INTEGER NOT NULL DEFAULT 1,
                    children_count INTEGER NOT NULL DEFAULT 0,
                    eligibility_status TEXT NOT NULL DEFAULT 'not_specified',
                    applicable_variants TEXT,
                    conditions TEXT,
                    source_document_id TEXT REFERENCES product_documents(id) ON DELETE SET NULL,
                    source_page INTEGER,
                    supporting_text TEXT,
                    extracted_at TEXT NOT NULL,
                    verification_status TEXT NOT NULL DEFAULT 'pending_review',
                    UNIQUE (product_version_id, combination_code)
                );
                CREATE INDEX IF NOT EXISTS idx_pfc_version ON product_family_combinations (product_version_id);

                CREATE TABLE IF NOT EXISTS product_suitability_profiles (
                    id TEXT PRIMARY KEY,
                    product_version_id TEXT NOT NULL REFERENCES product_versions(id) ON DELETE CASCADE,
                    customer_profile TEXT NOT NULL,
                    relevance_reason TEXT NOT NULL,
                    relevant_features TEXT,
                    restrictions TEXT,
                    basis_type TEXT NOT NULL DEFAULT 'brochure_supported',
                    source_document_id TEXT REFERENCES product_documents(id) ON DELETE SET NULL,
                    source_page INTEGER,
                    supporting_text TEXT,
                    extracted_at TEXT NOT NULL,
                    verification_status TEXT NOT NULL DEFAULT 'pending_review'
                );
                CREATE INDEX IF NOT EXISTS idx_psuit_version ON product_suitability_profiles (product_version_id);

                CREATE TABLE IF NOT EXISTS product_benefits (
                    id TEXT PRIMARY KEY,
                    product_version_id TEXT NOT NULL REFERENCES product_versions(id) ON DELETE CASCADE,
                    benefit_name TEXT NOT NULL,
                    plain_language_explanation TEXT,
                    description TEXT,
                    coverage_amount TEXT,
                    covered_up_to_si INTEGER,
                    sub_limit TEXT,
                    applicable_variant TEXT,
                    conditions TEXT,
                    limits TEXT,
                    waiting_period TEXT,
                    is_base_benefit INTEGER NOT NULL DEFAULT 1,
                    source_document_id TEXT REFERENCES product_documents(id) ON DELETE SET NULL,
                    source_page INTEGER,
                    supporting_text TEXT,
                    extracted_at TEXT NOT NULL,
                    verification_status TEXT NOT NULL DEFAULT 'pending_review'
                );
                CREATE INDEX IF NOT EXISTS idx_pb_version ON product_benefits (product_version_id);

                CREATE TABLE IF NOT EXISTS product_eligibility (
                    id TEXT PRIMARY KEY,
                    product_version_id TEXT NOT NULL REFERENCES product_versions(id) ON DELETE CASCADE,
                    eligibility_type TEXT NOT NULL,
                    value TEXT,
                    conditions TEXT,
                    source_document_id TEXT REFERENCES product_documents(id) ON DELETE SET NULL,
                    source_page INTEGER,
                    supporting_text TEXT,
                    extracted_at TEXT NOT NULL,
                    verification_status TEXT NOT NULL DEFAULT 'pending_review'
                );
                CREATE INDEX IF NOT EXISTS idx_pe_version ON product_eligibility (product_version_id);

                CREATE TABLE IF NOT EXISTS product_waiting_periods (
                    id TEXT PRIMARY KEY,
                    product_version_id TEXT NOT NULL REFERENCES product_versions(id) ON DELETE CASCADE,
                    waiting_period_type TEXT NOT NULL,
                    duration TEXT,
                    applicable_benefit TEXT,
                    applicable_variant TEXT,
                    applicable_conditions TEXT,
                    exceptions TEXT,
                    source_document_id TEXT REFERENCES product_documents(id) ON DELETE SET NULL,
                    source_page INTEGER,
                    supporting_text TEXT,
                    extracted_at TEXT NOT NULL,
                    verification_status TEXT NOT NULL DEFAULT 'pending_review'
                );
                CREATE INDEX IF NOT EXISTS idx_pwp_version ON product_waiting_periods (product_version_id);

                CREATE TABLE IF NOT EXISTS product_exclusions (
                    id TEXT PRIMARY KEY,
                    product_version_id TEXT NOT NULL REFERENCES product_versions(id) ON DELETE CASCADE,
                    exclusion_type TEXT NOT NULL DEFAULT 'standard',
                    exclusion_name TEXT NOT NULL,
                    plain_language_explanation TEXT,
                    description TEXT,
                    refers_to_policy_wording INTEGER NOT NULL DEFAULT 0,
                    source_document_id TEXT REFERENCES product_documents(id) ON DELETE SET NULL,
                    source_page INTEGER,
                    supporting_text TEXT,
                    extracted_at TEXT NOT NULL,
                    verification_status TEXT NOT NULL DEFAULT 'pending_review'
                );
                CREATE INDEX IF NOT EXISTS idx_pex_version ON product_exclusions (product_version_id);

                CREATE TABLE IF NOT EXISTS product_addons (
                    id TEXT PRIMARY KEY,
                    product_version_id TEXT NOT NULL REFERENCES product_versions(id) ON DELETE CASCADE,
                    addon_name TEXT NOT NULL,
                    description TEXT,
                    benefit_provided TEXT,
                    conditions TEXT,
                    applicable_variants TEXT,
                    included_automatically INTEGER NOT NULL DEFAULT 0,
                    is_optional INTEGER NOT NULL DEFAULT 1,
                    additional_premium_required INTEGER NOT NULL DEFAULT 1,
                    addon_uin TEXT,
                    source_document_id TEXT REFERENCES product_documents(id) ON DELETE SET NULL,
                    source_page INTEGER,
                    supporting_text TEXT,
                    extracted_at TEXT NOT NULL,
                    verification_status TEXT NOT NULL DEFAULT 'pending_review'
                );
                CREATE INDEX IF NOT EXISTS idx_paddon_version ON product_addons (product_version_id);

                CREATE TABLE IF NOT EXISTS product_financial_limits (
                    id TEXT PRIMARY KEY,
                    product_version_id TEXT NOT NULL REFERENCES product_versions(id) ON DELETE CASCADE,
                    limit_type TEXT NOT NULL,
                    limit_name TEXT NOT NULL,
                    numeric_amount REAL,
                    currency TEXT NOT NULL DEFAULT 'INR',
                    unit TEXT,
                    percentage REAL,
                    applicable_variant TEXT,
                    conditions TEXT,
                    source_document_id TEXT REFERENCES product_documents(id) ON DELETE SET NULL,
                    source_page INTEGER,
                    supporting_text TEXT,
                    extracted_at TEXT NOT NULL,
                    verification_status TEXT NOT NULL DEFAULT 'pending_review'
                );
                CREATE INDEX IF NOT EXISTS idx_pfl_version ON product_financial_limits (product_version_id);

                CREATE TABLE IF NOT EXISTS product_premium_rates (
                    id TEXT PRIMARY KEY,
                    product_version_id TEXT NOT NULL REFERENCES product_versions(id) ON DELETE CASCADE,
                    rate_type TEXT NOT NULL DEFAULT 'not_available',
                    premium_amount REAL,
                    currency TEXT NOT NULL DEFAULT 'INR',
                    premium_frequency TEXT,
                    policy_tenure TEXT,
                    age_band TEXT,
                    insured_composition TEXT,
                    sum_insured TEXT,
                    variant TEXT,
                    geographical_zone TEXT,
                    addons_included TEXT,
                    deductible TEXT,
                    co_payment TEXT,
                    discounts_applied TEXT,
                    taxes_info TEXT,
                    applicable_conditions TEXT,
                    quote_required INTEGER NOT NULL DEFAULT 1,
                    source_document_id TEXT REFERENCES product_documents(id) ON DELETE SET NULL,
                    source_page INTEGER,
                    supporting_text TEXT,
                    extracted_at TEXT NOT NULL,
                    verification_status TEXT NOT NULL DEFAULT 'pending_review'
                );
                CREATE INDEX IF NOT EXISTS idx_pprate_version ON product_premium_rates (product_version_id);

                CREATE TABLE IF NOT EXISTS product_discounts (
                    id TEXT PRIMARY KEY,
                    product_version_id TEXT NOT NULL REFERENCES product_versions(id) ON DELETE CASCADE,
                    discount_name TEXT NOT NULL,
                    discount_type TEXT,
                    discount_percentage REAL,
                    conditions TEXT,
                    policy_year TEXT,
                    applicable_variant TEXT,
                    source_document_id TEXT REFERENCES product_documents(id) ON DELETE SET NULL,
                    source_page INTEGER,
                    supporting_text TEXT,
                    extracted_at TEXT NOT NULL,
                    verification_status TEXT NOT NULL DEFAULT 'pending_review'
                );
                CREATE INDEX IF NOT EXISTS idx_pdisc_version ON product_discounts (product_version_id);

                CREATE TABLE IF NOT EXISTS product_premium_rules (
                    id TEXT PRIMARY KEY,
                    product_version_id TEXT NOT NULL REFERENCES product_versions(id) ON DELETE CASCADE,
                    pricing_basis TEXT,
                    age_band TEXT,
                    family_composition TEXT,
                    sum_insured TEXT,
                    policy_duration TEXT,
                    premium_amount REAL,
                    currency TEXT NOT NULL DEFAULT 'INR',
                    applicable_conditions TEXT,
                    source_document_id TEXT REFERENCES product_documents(id) ON DELETE SET NULL,
                    source_page INTEGER,
                    supporting_text TEXT,
                    quote_required INTEGER NOT NULL DEFAULT 1,
                    extracted_at TEXT NOT NULL,
                    verification_status TEXT NOT NULL DEFAULT 'pending_review'
                );
                CREATE INDEX IF NOT EXISTS idx_ppr_version ON product_premium_rules (product_version_id);

                CREATE TABLE IF NOT EXISTS product_aliases (
                    id TEXT PRIMARY KEY,
                    product_id TEXT NOT NULL REFERENCES insurance_products(id) ON DELETE CASCADE,
                    alias TEXT NOT NULL,
                    alias_type TEXT NOT NULL DEFAULT 'alias',
                    UNIQUE (product_id, alias)
                );
                CREATE INDEX IF NOT EXISTS idx_pa_product ON product_aliases (product_id);

                CREATE TABLE IF NOT EXISTS product_extraction_reviews (
                    id TEXT PRIMARY KEY,
                    product_version_id TEXT NOT NULL REFERENCES product_versions(id) ON DELETE CASCADE,
                    review_status TEXT NOT NULL,
                    reviewer TEXT NOT NULL,
                    reviewed_at TEXT NOT NULL,
                    notes TEXT
                );
                CREATE INDEX IF NOT EXISTS idx_per_version ON product_extraction_reviews (product_version_id);

                CREATE TABLE IF NOT EXISTS meeting_product_mentions (
                    id TEXT PRIMARY KEY,
                    meeting_id TEXT NOT NULL REFERENCES meetings(id) ON DELETE CASCADE,
                    product_id TEXT NOT NULL REFERENCES insurance_products(id) ON DELETE CASCADE,
                    product_version_id TEXT REFERENCES product_versions(id) ON DELETE SET NULL,
                    variant_discussed TEXT,
                    mention_count INTEGER NOT NULL DEFAULT 1,
                    identification_status TEXT NOT NULL DEFAULT 'exact',
                    customer_interest TEXT NOT NULL DEFAULT 'Not Enough Evidence',
                    supporting_evidence TEXT,
                    agent_explained_features TEXT DEFAULT '[]',
                    customer_asked_about TEXT DEFAULT '[]',
                    compared_with_other_products INTEGER NOT NULL DEFAULT 0,
                    needs_clarification TEXT DEFAULT '[]',
                    recommended_follow_up TEXT,
                    premium_guidance TEXT NOT NULL DEFAULT 'Official personalised quotation required.',
                    analysis_status TEXT NOT NULL DEFAULT 'completed',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    UNIQUE (meeting_id, product_id)
                );
                CREATE INDEX IF NOT EXISTS idx_mpm_meeting ON meeting_product_mentions (meeting_id);

                CREATE TABLE IF NOT EXISTS meeting_feature_reactions (
                    id TEXT PRIMARY KEY,
                    meeting_id TEXT NOT NULL REFERENCES meetings(id) ON DELETE CASCADE,
                    product_id TEXT NOT NULL REFERENCES insurance_products(id) ON DELETE CASCADE,
                    feature_name TEXT NOT NULL,
                    reaction TEXT NOT NULL DEFAULT 'Not Discussed',
                    evidence TEXT,
                    speaker_attribution TEXT NOT NULL DEFAULT 'unknown',
                    attribution_confidence TEXT NOT NULL DEFAULT 'low',
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_mfr_meeting ON meeting_feature_reactions (meeting_id);

                CREATE TABLE IF NOT EXISTS meeting_product_objections (
                    id TEXT PRIMARY KEY,
                    meeting_id TEXT NOT NULL REFERENCES meetings(id) ON DELETE CASCADE,
                    product_id TEXT NOT NULL REFERENCES insurance_products(id) ON DELETE CASCADE,
                    objection_type TEXT NOT NULL,
                    description TEXT NOT NULL,
                    evidence TEXT,
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_mpo_meeting ON meeting_product_objections (meeting_id);
                """
            )

            # Idempotent column upgrades for pre-existing tables in existing insurevoice.db
            for col, defn in [
                ("short_description", "TEXT"),
                ("detailed_description", "TEXT"),
                ("product_purpose", "TEXT"),
                ("intended_customer_segment", "TEXT"),
                ("problem_addressed", "TEXT"),
                ("key_differentiators", "TEXT"),
                ("sum_insured_range", "TEXT"),
                ("premium_status", "TEXT NOT NULL DEFAULT 'quotation_required'"),
            ]:
                self._ensure_column(conn, "insurance_products", col, defn)

            for col, defn in [
                ("cashless_info", "TEXT"),
                ("exclusions_complete_in_doc", "INTEGER NOT NULL DEFAULT 0"),
                ("missing_information_notes", "TEXT DEFAULT '[]'"),
            ]:
                self._ensure_column(conn, "product_versions", col, defn)

            for col, defn in [
                ("plain_language_explanation", "TEXT"),
                ("coverage_amount", "TEXT"),
                ("covered_up_to_si", "INTEGER"),
                ("sub_limit", "TEXT"),
                ("applicable_variant", "TEXT"),
                ("waiting_period", "TEXT"),
                ("is_base_benefit", "INTEGER NOT NULL DEFAULT 1"),
            ]:
                self._ensure_column(conn, "product_benefits", col, defn)

            for col, defn in [
                ("applicable_benefit", "TEXT"),
                ("applicable_variant", "TEXT"),
                ("exceptions", "TEXT"),
            ]:
                self._ensure_column(conn, "product_waiting_periods", col, defn)

            for col, defn in [
                ("exclusion_type", "TEXT NOT NULL DEFAULT 'standard'"),
                ("plain_language_explanation", "TEXT"),
                ("refers_to_policy_wording", "INTEGER NOT NULL DEFAULT 0"),
            ]:
                self._ensure_column(conn, "product_exclusions", col, defn)

            self._ensure_column(conn, "meeting_product_mentions", "variant_discussed", "TEXT")

    def _seed_initial_insurer(self) -> None:
        now = utc_now_iso()
        with self._lock, self._connect() as conn:
            existing = conn.execute(
                "SELECT id FROM insurers WHERE LOWER(name) = LOWER(?)",
                ("Niva Bupa Health Insurance Company Limited",),
            ).fetchone()
            if not existing:
                conn.execute(
                    """
                    INSERT INTO insurers (id, name, official_website, allowed_domains, status, created_at, updated_at)
                    VALUES (?, ?, ?, ?, 'active', ?, ?)
                    """,
                    (
                        str(uuid.uuid4()),
                        "Niva Bupa Health Insurance Company Limited",
                        "https://www.nivabupa.com",
                        json.dumps(["nivabupa.com", "www.nivabupa.com", "transactions.nivabupa.com"]),
                        now,
                        now,
                    ),
                )

    @staticmethod
    def _row_dict(row: Optional[sqlite3.Row]) -> Optional[Dict[str, Any]]:
        return dict(row) if row is not None else None

    # ---------------- Safe Product Catalogue Reset (Preserves Users/Customers/Meetings/Reports) ----------------
    def clear_product_catalogue(self) -> Dict[str, int]:
        """Transactionally remove ONLY obsolete Product Intelligence catalogue data.

        NEVER touches dev_users, customers, meetings, transcripts, meeting_intelligence,
        followups, reports, or insurers.
        """
        deleted_counts: Dict[str, int] = {}
        tables_to_clear = [
            "meeting_product_objections",
            "meeting_feature_reactions",
            "meeting_product_mentions",
            "product_extraction_reviews",
            "product_aliases",
            "product_suitability_profiles",
            "product_discounts",
            "product_premium_rates",
            "product_premium_rules",
            "product_financial_limits",
            "product_addons",
            "product_exclusions",
            "product_waiting_periods",
            "product_eligibility",
            "product_family_combinations",
            "product_benefits",
            "product_variants",
            "product_documents",
            "product_versions",
            "insurance_products",
        ]
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE")
                for tbl in tables_to_clear:
                    cur = conn.execute(f"DELETE FROM {tbl}")
                    deleted_counts[tbl] = cur.rowcount
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.close()
        return deleted_counts

    # ---------------- Dashboard KPI Metrics ----------------
    def get_dashboard_stats(self) -> Dict[str, int]:
        with self._lock, self._connect() as conn:
            total_products = int(conn.execute("SELECT COUNT(*) FROM insurance_products").fetchone()[0])
            total_variants = int(conn.execute("SELECT COUNT(*) FROM product_variants").fetchone()[0])
            total_benefits = int(conn.execute("SELECT COUNT(*) FROM product_benefits").fetchone()[0])
            total_documents = int(conn.execute("SELECT COUNT(*) FROM product_documents").fetchone()[0])
            pricing_records = int(
                conn.execute(
                    "SELECT COUNT(*) FROM product_premium_rates WHERE rate_type IN ('actual_rate', 'illustrative_premium') AND premium_amount IS NOT NULL"
                ).fetchone()[0]
            )
            quotation_req = int(
                conn.execute(
                    "SELECT COUNT(*) FROM insurance_products WHERE premium_status != 'actual_rates_available'"
                ).fetchone()[0]
            )

            # Product verification counts based on current_version_id
            prows = conn.execute(
                """
                SELECT COALESCE(pv.approval_status, 'pending_review') AS st
                FROM insurance_products p
                LEFT JOIN product_versions pv ON pv.id = p.current_version_id
                """
            ).fetchall()
            pending_ver = sum(1 for r in prows if r["st"] == "pending_review")
            verified_prods = sum(1 for r in prows if r["st"] == "approved")

            return {
                "total_products": total_products,
                "total_variants": total_variants,
                "total_benefits": total_benefits,
                "pending_verification": pending_ver,
                "verified_products": verified_prods,
                "total_documents": total_documents,
                "pricing_records_available": pricing_records,
                "products_requiring_quotation": quotation_req,
            }

    # ---------------- Insurers ----------------
    def list_insurers(self) -> List[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute("SELECT * FROM insurers ORDER BY name ASC").fetchall()
            result = []
            for r in rows:
                d = dict(r)
                d["allowed_domains"] = json.loads(d.get("allowed_domains") or "[]")
                cnt = conn.execute(
                    "SELECT COUNT(*) FROM insurance_products WHERE insurer_id = ?", (d["id"],)
                ).fetchone()[0]
                d["products_count"] = int(cnt)
                result.append(d)
            return result

    def get_insurer(self, insurer_id: str) -> Optional[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM insurers WHERE id = ?", (insurer_id,)).fetchone()
            if not row:
                return None
            d = dict(row)
            d["allowed_domains"] = json.loads(d.get("allowed_domains") or "[]")
            cnt = conn.execute(
                "SELECT COUNT(*) FROM insurance_products WHERE insurer_id = ?", (d["id"],)
            ).fetchone()[0]
            d["products_count"] = int(cnt)
            return d

    def get_insurer_by_name(self, name: str) -> Optional[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM insurers WHERE LOWER(name) = LOWER(?)", (name,)).fetchone()
            if not row:
                return None
            return self.get_insurer(row["id"])

    # ---------------- Products & Versions ----------------
    def create_product(
        self,
        insurer_id: str,
        product_name: str,
        category: str = "Health Insurance",
        product_type: str = "Retail Health Insurance",
        status: str = "active",
        uin: Optional[str] = None,
        variant: Optional[str] = None,
        version: str = "1.0",
        effective_from: Optional[str] = None,
        short_description: Optional[str] = None,
        aliases: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        now = utc_now_iso()
        pid = str(uuid.uuid4())
        vid = str(uuid.uuid4())
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO insurance_products (
                    id, insurer_id, product_name, category, product_type, short_description,
                    premium_status, current_version_id, status, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, 'quotation_required', ?, ?, ?, ?)
                """,
                (
                    pid,
                    insurer_id,
                    product_name.strip(),
                    category.strip(),
                    product_type.strip(),
                    short_description,
                    vid,
                    status,
                    now,
                    now,
                ),
            )
            conn.execute(
                """
                INSERT INTO product_versions (
                    id, product_id, uin, variant, version, effective_from,
                    approval_status, exclusions_complete_in_doc, missing_information_notes,
                    created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, 'pending_review', 0, '[]', ?, ?)
                """,
                (vid, pid, uin, variant, version, effective_from, now, now),
            )
            conn.execute(
                "INSERT OR IGNORE INTO product_aliases (id, product_id, alias, alias_type) VALUES (?, ?, ?, 'exact')",
                (str(uuid.uuid4()), pid, product_name.strip()),
            )
            if uin and uin.strip():
                conn.execute(
                    "INSERT OR IGNORE INTO product_aliases (id, product_id, alias, alias_type) VALUES (?, ?, ?, 'uin')",
                    (str(uuid.uuid4()), pid, uin.strip()),
                )
            for al in aliases or []:
                cleaned = al.strip()
                if cleaned:
                    conn.execute(
                        "INSERT OR IGNORE INTO product_aliases (id, product_id, alias, alias_type) VALUES (?, ?, ?, 'alias')",
                        (str(uuid.uuid4()), pid, cleaned),
                    )
        return self.get_product_summary(pid)  # type: ignore[return-value]

    def update_product_fields(self, product_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        allowed = {
            "product_name",
            "category",
            "product_type",
            "status",
            "short_description",
            "detailed_description",
            "product_purpose",
            "intended_customer_segment",
            "problem_addressed",
            "key_differentiators",
            "sum_insured_range",
            "premium_status",
        }
        fields = {k: v for k, v in updates.items() if k in allowed and v is not None}
        if not fields:
            return self.get_product_summary(product_id)
        fields["updated_at"] = utc_now_iso()
        set_clause = ", ".join(f"{k} = ?" for k in fields)
        values = list(fields.values()) + [product_id]
        with self._lock, self._connect() as conn:
            conn.execute(f"UPDATE insurance_products SET {set_clause} WHERE id = ?", values)
            if fields.get("product_name"):
                conn.execute(
                    "INSERT OR IGNORE INTO product_aliases (id, product_id, alias, alias_type) VALUES (?, ?, ?, 'exact')",
                    (str(uuid.uuid4()), product_id, str(fields["product_name"]).strip()),
                )
        return self.get_product_summary(product_id)

    def create_product_version(
        self,
        product_id: str,
        uin: Optional[str] = None,
        variant: Optional[str] = None,
        version: str = "1.0",
        effective_from: Optional[str] = None,
        effective_to: Optional[str] = None,
        set_as_current: bool = False,
    ) -> Dict[str, Any]:
        now = utc_now_iso()
        vid = str(uuid.uuid4())
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO product_versions (
                    id, product_id, uin, variant, version, effective_from, effective_to,
                    approval_status, exclusions_complete_in_doc, missing_information_notes,
                    created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, 'pending_review', 0, '[]', ?, ?)
                """,
                (vid, product_id, uin, variant, version, effective_from, effective_to, now, now),
            )
            if set_as_current:
                conn.execute(
                    "UPDATE insurance_products SET current_version_id = ?, updated_at = ? WHERE id = ?",
                    (vid, now, product_id),
                )
            if uin and uin.strip():
                conn.execute(
                    "INSERT OR IGNORE INTO product_aliases (id, product_id, alias, alias_type) VALUES (?, ?, ?, 'uin')",
                    (str(uuid.uuid4()), product_id, uin.strip()),
                )
        return self.get_version(vid)  # type: ignore[return-value]

    def get_version(self, version_id: str) -> Optional[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM product_versions WHERE id = ?", (version_id,)).fetchone()
            if not row:
                return None
            d = dict(row)
            raw_cashless = d.get("cashless_info")
            if isinstance(raw_cashless, str) and raw_cashless.strip():
                try:
                    d["cashless_info"] = json.loads(raw_cashless)
                except Exception:
                    d["cashless_info"] = None
            else:
                d["cashless_info"] = None
            d["exclusions_complete_in_doc"] = bool(d.get("exclusions_complete_in_doc"))
            raw_missing = d.get("missing_information_notes")
            if isinstance(raw_missing, str):
                try:
                    d["missing_information_notes"] = json.loads(raw_missing)
                except Exception:
                    d["missing_information_notes"] = []
            else:
                d["missing_information_notes"] = raw_missing or []
            d["documents_count"] = int(
                conn.execute("SELECT COUNT(*) FROM product_documents WHERE product_version_id = ?", (version_id,)).fetchone()[0]
            )
            d["benefits_count"] = int(
                conn.execute("SELECT COUNT(*) FROM product_benefits WHERE product_version_id = ?", (version_id,)).fetchone()[0]
            )
            d["variants_count"] = int(
                conn.execute("SELECT COUNT(*) FROM product_variants WHERE product_version_id = ?", (version_id,)).fetchone()[0]
            )
            return d

    def list_versions(self, product_id: str) -> List[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT id FROM product_versions WHERE product_id = ? ORDER BY created_at DESC",
                (product_id,),
            ).fetchall()
            return [self.get_version(r["id"]) for r in rows if self.get_version(r["id"])]  # type: ignore[misc]

    def get_product_summary(self, product_id: str) -> Optional[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                """
                SELECT p.*, i.name AS insurer_name
                FROM insurance_products p
                JOIN insurers i ON i.id = p.insurer_id
                WHERE p.id = ?
                """,
                (product_id,),
            ).fetchone()
            if not row:
                return None
            d = dict(row)
            ver = None
            if d.get("current_version_id"):
                ver = self.get_version(d["current_version_id"])
            if not ver:
                vrows = self.list_versions(product_id)
                ver = vrows[0] if vrows else None
            d["uin"] = ver.get("uin") if ver else None
            d["variant"] = ver.get("variant") if ver else None
            d["version"] = ver.get("version") if ver else None
            d["approval_status"] = ver.get("approval_status") if ver else "pending_review"
            d["documents_count"] = ver.get("documents_count", 0) if ver else 0
            d["benefits_count"] = ver.get("benefits_count", 0) if ver else 0
            d["variants_count"] = ver.get("variants_count", 0) if ver else 0

            variant_names: List[str] = []
            if ver:
                v_rows = conn.execute(
                    "SELECT variant_name FROM product_variants WHERE product_version_id = ? ORDER BY rowid ASC",
                    (ver["id"],),
                ).fetchall()
                variant_names = [vr["variant_name"] for vr in v_rows]
            d["variant_names"] = variant_names

            aliases = conn.execute(
                "SELECT alias FROM product_aliases WHERE product_id = ? ORDER BY alias ASC",
                (product_id,),
            ).fetchall()
            d["aliases"] = [a["alias"] for a in aliases]
            return d

    def list_products(
        self,
        insurer_id: Optional[str] = None,
        category: Optional[str] = None,
        status: Optional[str] = None,
        approval_status: Optional[str] = None,
        search: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        clauses = []
        params: List[Any] = []
        if insurer_id:
            clauses.append("insurer_id = ?")
            params.append(insurer_id)
        if category:
            clauses.append("LOWER(category) LIKE LOWER(?)")
            params.append(f"%{category.strip()}%")
        if status:
            clauses.append("LOWER(status) = LOWER(?)")
            params.append(status)
        if search and search.strip():
            q = f"%{search.strip().lower()}%"
            clauses.append(
                "(LOWER(product_name) LIKE ? OR LOWER(COALESCE(short_description, '')) LIKE ? OR LOWER(COALESCE(intended_customer_segment, '')) LIKE ?)"
            )
            params.extend([q, q, q])
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                f"SELECT id FROM insurance_products {where} ORDER BY product_name ASC", params
            ).fetchall()
        summaries = [self.get_product_summary(r["id"]) for r in rows]
        summaries = [s for s in summaries if s is not None]
        if approval_status:
            ap = approval_status.strip().lower()
            summaries = [s for s in summaries if (s.get("approval_status") or "").lower() == ap]
        return summaries

    def get_product_by_name(self, insurer_id: str, product_name: str) -> Optional[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT id FROM insurance_products WHERE insurer_id = ? AND LOWER(product_name) = LOWER(?)",
                (insurer_id, product_name.strip()),
            ).fetchone()
            return self.get_product_summary(row["id"]) if row else None

    def update_version_metadata(self, version_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        allowed = {
            "uin",
            "variant",
            "version",
            "effective_from",
            "effective_to",
            "approval_status",
            "verified_at",
            "cashless_info",
            "exclusions_complete_in_doc",
            "missing_information_notes",
        }
        fields: Dict[str, Any] = {}
        for k, v in updates.items():
            if k not in allowed:
                continue
            if k == "cashless_info":
                fields[k] = json.dumps(v, ensure_ascii=False) if v is not None else None
            elif k == "missing_information_notes":
                fields[k] = json.dumps(v or [], ensure_ascii=False)
            elif k == "exclusions_complete_in_doc":
                fields[k] = 1 if v else 0
            else:
                fields[k] = v

        if not fields:
            return self.get_version(version_id)
        fields["updated_at"] = utc_now_iso()
        set_clause = ", ".join(f"{k} = ?" for k in fields)
        values = list(fields.values()) + [version_id]
        with self._lock, self._connect() as conn:
            conn.execute(f"UPDATE product_versions SET {set_clause} WHERE id = ?", values)
            if fields.get("uin"):
                v = conn.execute("SELECT product_id FROM product_versions WHERE id = ?", (version_id,)).fetchone()
                if v:
                    conn.execute(
                        "INSERT OR IGNORE INTO product_aliases (id, product_id, alias, alias_type) VALUES (?, ?, ?, 'uin')",
                        (str(uuid.uuid4()), v["product_id"], str(fields["uin"]).strip()),
                    )
        return self.get_version(version_id)

    def update_product_status(self, product_id: str, status: str) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                "UPDATE insurance_products SET status = ?, updated_at = ? WHERE id = ?",
                (status, utc_now_iso(), product_id),
            )

    def set_current_version(self, product_id: str, version_id: str) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                "UPDATE insurance_products SET current_version_id = ?, updated_at = ? WHERE id = ?",
                (version_id, utc_now_iso(), product_id),
            )

    # ---------------- Documents ----------------
    def find_document_by_checksum(self, product_version_id: str, checksum: str) -> Optional[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM product_documents WHERE product_version_id = ? AND checksum = ?",
                (product_version_id, checksum),
            ).fetchone()
            return self._row_dict(row)

    def create_document(
        self,
        product_version_id: str,
        document_name: str,
        document_type: str,
        source_url: Optional[str],
        local_storage_path: str,
        checksum: str,
        page_count: int,
    ) -> Dict[str, Any]:
        now = utc_now_iso()
        did = str(uuid.uuid4())
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO product_documents (
                    id, product_version_id, document_name, document_type, source_url,
                    local_storage_path, checksum, retrieved_at, page_count,
                    extraction_status, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'uploaded', ?)
                """,
                (
                    did,
                    product_version_id,
                    document_name,
                    document_type,
                    source_url,
                    local_storage_path,
                    checksum,
                    now,
                    page_count,
                    now,
                ),
            )
        return self.get_document(did)  # type: ignore[return-value]

    def get_document(self, document_id: str) -> Optional[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                """
                SELECT d.*, pv.product_id, pv.uin, p.product_name, i.name AS insurer_name
                FROM product_documents d
                JOIN product_versions pv ON pv.id = d.product_version_id
                JOIN insurance_products p ON p.id = pv.product_id
                JOIN insurers i ON i.id = p.insurer_id
                WHERE d.id = ?
                """,
                (document_id,),
            ).fetchone()
            return self._row_dict(row)

    def list_documents(
        self,
        product_id: Optional[str] = None,
        product_version_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        clauses = []
        params: List[Any] = []
        if product_version_id:
            clauses.append("d.product_version_id = ?")
            params.append(product_version_id)
        if product_id:
            clauses.append("pv.product_id = ?")
            params.append(product_id)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                f"""
                SELECT d.*, pv.product_id, pv.uin, p.product_name, i.name AS insurer_name
                FROM product_documents d
                JOIN product_versions pv ON pv.id = d.product_version_id
                JOIN insurance_products p ON p.id = pv.product_id
                JOIN insurers i ON i.id = p.insurer_id
                {where}
                ORDER BY d.retrieved_at DESC
                """,
                params,
            ).fetchall()
            return [dict(r) for r in rows]

    def update_document_extraction_status(
        self, document_id: str, status: str, error: Optional[str] = None
    ) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                "UPDATE product_documents SET extraction_status = ?, extraction_error = ? WHERE id = ?",
                (status, error, document_id),
            )

    # ---------------- Structured Facts Persistence (All 11 Relational Fact Tables) ----------------
    def replace_version_facts(
        self,
        product_version_id: str,
        variants: Optional[List[Dict[str, Any]]] = None,
        family_combinations: Optional[List[Dict[str, Any]]] = None,
        suitability_profiles: Optional[List[Dict[str, Any]]] = None,
        benefits: Optional[List[Dict[str, Any]]] = None,
        eligibility: Optional[List[Dict[str, Any]]] = None,
        waiting_periods: Optional[List[Dict[str, Any]]] = None,
        exclusions: Optional[List[Dict[str, Any]]] = None,
        addons: Optional[List[Dict[str, Any]]] = None,
        financial_limits: Optional[List[Dict[str, Any]]] = None,
        premium_rates: Optional[List[Dict[str, Any]]] = None,
        discounts: Optional[List[Dict[str, Any]]] = None,
        source_document_id: Optional[str] = None,
        only_replace_for_document: bool = False,
    ) -> None:
        now = utc_now_iso()
        with self._lock, self._connect() as conn:
            def _clear(table: str) -> None:
                if only_replace_for_document and source_document_id:
                    conn.execute(
                        f"DELETE FROM {table} WHERE product_version_id = ? AND source_document_id = ?",
                        (product_version_id, source_document_id),
                    )
                else:
                    conn.execute(f"DELETE FROM {table} WHERE product_version_id = ?", (product_version_id,))

            if variants is not None:
                _clear("product_variants")
                for item in variants:
                    conn.execute(
                        """
                        INSERT INTO product_variants (
                            id, product_version_id, variant_name, sum_insured_options, included_benefits,
                            differences_from_others, waiting_periods_summary, co_payment, deductible,
                            room_category, optional_benefits, restrictions,
                            source_document_id, source_page, supporting_text, extracted_at, verification_status
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            str(uuid.uuid4()),
                            product_version_id,
                            item["variant_name"],
                            item.get("sum_insured_options"),
                            item.get("included_benefits"),
                            item.get("differences_from_others"),
                            item.get("waiting_periods_summary"),
                            item.get("co_payment"),
                            item.get("deductible"),
                            item.get("room_category"),
                            item.get("optional_benefits"),
                            item.get("restrictions"),
                            item.get("source_document_id") or source_document_id,
                            item.get("source_page"),
                            item.get("supporting_text"),
                            item.get("extracted_at") or now,
                            item.get("verification_status") or "pending_review",
                        ),
                    )

            if family_combinations is not None:
                _clear("product_family_combinations")
                seen_codes = set()
                for item in family_combinations:
                    code = (item.get("combination_code") or "").strip().upper()
                    if not code or code in seen_codes:
                        continue
                    seen_codes.add(code)
                    conn.execute(
                        """
                        INSERT INTO product_family_combinations (
                            id, product_version_id, combination_code, combination_label,
                            adults_count, children_count, eligibility_status, applicable_variants,
                            conditions, source_document_id, source_page, supporting_text,
                            extracted_at, verification_status
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            str(uuid.uuid4()),
                            product_version_id,
                            code,
                            item.get("combination_label") or code,
                            int(item.get("adults_count") or 0),
                            int(item.get("children_count") or 0),
                            item.get("eligibility_status") or "not_specified",
                            item.get("applicable_variants"),
                            item.get("conditions"),
                            item.get("source_document_id") or source_document_id,
                            item.get("source_page"),
                            item.get("supporting_text"),
                            item.get("extracted_at") or now,
                            item.get("verification_status") or "pending_review",
                        ),
                    )

            if suitability_profiles is not None:
                _clear("product_suitability_profiles")
                for item in suitability_profiles:
                    conn.execute(
                        """
                        INSERT INTO product_suitability_profiles (
                            id, product_version_id, customer_profile, relevance_reason,
                            relevant_features, restrictions, basis_type,
                            source_document_id, source_page, supporting_text,
                            extracted_at, verification_status
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            str(uuid.uuid4()),
                            product_version_id,
                            item["customer_profile"],
                            item["relevance_reason"],
                            item.get("relevant_features"),
                            item.get("restrictions"),
                            item.get("basis_type") or "brochure_supported",
                            item.get("source_document_id") or source_document_id,
                            item.get("source_page"),
                            item.get("supporting_text"),
                            item.get("extracted_at") or now,
                            item.get("verification_status") or "pending_review",
                        ),
                    )

            if benefits is not None:
                _clear("product_benefits")
                for item in benefits:
                    cov_si = item.get("covered_up_to_si")
                    cov_si_val = None if cov_si is None else (1 if cov_si else 0)
                    conn.execute(
                        """
                        INSERT INTO product_benefits (
                            id, product_version_id, benefit_name, plain_language_explanation, description,
                            coverage_amount, covered_up_to_si, sub_limit, applicable_variant,
                            conditions, limits, waiting_period, is_base_benefit,
                            source_document_id, source_page, supporting_text, extracted_at, verification_status
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            str(uuid.uuid4()),
                            product_version_id,
                            item["benefit_name"],
                            item.get("plain_language_explanation"),
                            item.get("description"),
                            item.get("coverage_amount"),
                            cov_si_val,
                            item.get("sub_limit"),
                            item.get("applicable_variant"),
                            item.get("conditions"),
                            item.get("limits"),
                            item.get("waiting_period"),
                            1 if item.get("is_base_benefit", True) else 0,
                            item.get("source_document_id") or source_document_id,
                            item.get("source_page"),
                            item.get("supporting_text"),
                            item.get("extracted_at") or now,
                            item.get("verification_status") or "pending_review",
                        ),
                    )

            if eligibility is not None:
                _clear("product_eligibility")
                for item in eligibility:
                    conn.execute(
                        """
                        INSERT INTO product_eligibility (
                            id, product_version_id, eligibility_type, value, conditions,
                            source_document_id, source_page, supporting_text, extracted_at, verification_status
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            str(uuid.uuid4()),
                            product_version_id,
                            item["eligibility_type"],
                            item.get("value"),
                            item.get("conditions"),
                            item.get("source_document_id") or source_document_id,
                            item.get("source_page"),
                            item.get("supporting_text"),
                            item.get("extracted_at") or now,
                            item.get("verification_status") or "pending_review",
                        ),
                    )

            if waiting_periods is not None:
                _clear("product_waiting_periods")
                for item in waiting_periods:
                    conn.execute(
                        """
                        INSERT INTO product_waiting_periods (
                            id, product_version_id, waiting_period_type, duration,
                            applicable_benefit, applicable_variant, applicable_conditions, exceptions,
                            source_document_id, source_page, supporting_text, extracted_at, verification_status
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            str(uuid.uuid4()),
                            product_version_id,
                            item["waiting_period_type"],
                            item.get("duration"),
                            item.get("applicable_benefit"),
                            item.get("applicable_variant"),
                            item.get("applicable_conditions"),
                            item.get("exceptions"),
                            item.get("source_document_id") or source_document_id,
                            item.get("source_page"),
                            item.get("supporting_text"),
                            item.get("extracted_at") or now,
                            item.get("verification_status") or "pending_review",
                        ),
                    )

            if exclusions is not None:
                _clear("product_exclusions")
                for item in exclusions:
                    conn.execute(
                        """
                        INSERT INTO product_exclusions (
                            id, product_version_id, exclusion_type, exclusion_name,
                            plain_language_explanation, description, refers_to_policy_wording,
                            source_document_id, source_page, supporting_text, extracted_at, verification_status
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            str(uuid.uuid4()),
                            product_version_id,
                            item.get("exclusion_type") or "standard",
                            item["exclusion_name"],
                            item.get("plain_language_explanation"),
                            item.get("description"),
                            1 if item.get("refers_to_policy_wording") else 0,
                            item.get("source_document_id") or source_document_id,
                            item.get("source_page"),
                            item.get("supporting_text"),
                            item.get("extracted_at") or now,
                            item.get("verification_status") or "pending_review",
                        ),
                    )

            if addons is not None:
                _clear("product_addons")
                for item in addons:
                    conn.execute(
                        """
                        INSERT INTO product_addons (
                            id, product_version_id, addon_name, description, benefit_provided,
                            conditions, applicable_variants, included_automatically, is_optional,
                            additional_premium_required, addon_uin,
                            source_document_id, source_page, supporting_text, extracted_at, verification_status
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            str(uuid.uuid4()),
                            product_version_id,
                            item["addon_name"],
                            item.get("description"),
                            item.get("benefit_provided"),
                            item.get("conditions"),
                            item.get("applicable_variants"),
                            1 if item.get("included_automatically") else 0,
                            1 if item.get("is_optional", True) else 0,
                            1 if item.get("additional_premium_required", True) else 0,
                            item.get("addon_uin"),
                            item.get("source_document_id") or source_document_id,
                            item.get("source_page"),
                            item.get("supporting_text"),
                            item.get("extracted_at") or now,
                            item.get("verification_status") or "pending_review",
                        ),
                    )

            if financial_limits is not None:
                _clear("product_financial_limits")
                for item in financial_limits:
                    conn.execute(
                        """
                        INSERT INTO product_financial_limits (
                            id, product_version_id, limit_type, limit_name, numeric_amount,
                            currency, unit, percentage, applicable_variant, conditions,
                            source_document_id, source_page, supporting_text, extracted_at, verification_status
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            str(uuid.uuid4()),
                            product_version_id,
                            item.get("limit_type") or "sub_limit",
                            item["limit_name"],
                            item.get("numeric_amount"),
                            item.get("currency") or "INR",
                            item.get("unit"),
                            item.get("percentage"),
                            item.get("applicable_variant"),
                            item.get("conditions"),
                            item.get("source_document_id") or source_document_id,
                            item.get("source_page"),
                            item.get("supporting_text"),
                            item.get("extracted_at") or now,
                            item.get("verification_status") or "pending_review",
                        ),
                    )

            if premium_rates is not None:
                _clear("product_premium_rates")
                for item in premium_rates:
                    conn.execute(
                        """
                        INSERT INTO product_premium_rates (
                            id, product_version_id, rate_type, premium_amount, currency,
                            premium_frequency, policy_tenure, age_band, insured_composition,
                            sum_insured, variant, geographical_zone, addons_included,
                            deductible, co_payment, discounts_applied, taxes_info,
                            applicable_conditions, quote_required,
                            source_document_id, source_page, supporting_text, extracted_at, verification_status
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            str(uuid.uuid4()),
                            product_version_id,
                            item.get("rate_type") or "not_available",
                            item.get("premium_amount"),
                            item.get("currency") or "INR",
                            item.get("premium_frequency"),
                            item.get("policy_tenure"),
                            item.get("age_band"),
                            item.get("insured_composition"),
                            item.get("sum_insured"),
                            item.get("variant"),
                            item.get("geographical_zone"),
                            item.get("addons_included"),
                            item.get("deductible"),
                            item.get("co_payment"),
                            item.get("discounts_applied"),
                            item.get("taxes_info"),
                            item.get("applicable_conditions"),
                            1 if item.get("quote_required", True) else 0,
                            item.get("source_document_id") or source_document_id,
                            item.get("source_page"),
                            item.get("supporting_text"),
                            item.get("extracted_at") or now,
                            item.get("verification_status") or "pending_review",
                        ),
                    )

            if discounts is not None:
                _clear("product_discounts")
                for item in discounts:
                    conn.execute(
                        """
                        INSERT INTO product_discounts (
                            id, product_version_id, discount_name, discount_type,
                            discount_percentage, conditions, policy_year, applicable_variant,
                            source_document_id, source_page, supporting_text, extracted_at, verification_status
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            str(uuid.uuid4()),
                            product_version_id,
                            item["discount_name"],
                            item.get("discount_type"),
                            item.get("discount_percentage"),
                            item.get("conditions"),
                            item.get("policy_year"),
                            item.get("applicable_variant"),
                            item.get("source_document_id") or source_document_id,
                            item.get("source_page"),
                            item.get("supporting_text"),
                            item.get("extracted_at") or now,
                            item.get("verification_status") or "pending_review",
                        ),
                    )

    def mark_version_facts_verified(self, product_version_id: str, status: str) -> None:
        with self._lock, self._connect() as conn:
            for tbl in FACT_TABLE_MAP.values():
                conn.execute(
                    f"UPDATE {tbl} SET verification_status = ? WHERE product_version_id = ?",
                    (status, product_version_id),
                )

    def update_single_record_verification(
        self, table_key: str, record_id: str, verification_status: str
    ) -> Optional[Dict[str, Any]]:
        table = FACT_TABLE_MAP.get(table_key)
        if not table:
            raise ValueError(f"Unsupported fact table '{table_key}'.")
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                f"UPDATE {table} SET verification_status = ? WHERE id = ?",
                (verification_status, record_id),
            )
            if cur.rowcount == 0:
                return None
            row = conn.execute(f"SELECT * FROM {table} WHERE id = ?", (record_id,)).fetchone()
            return dict(row) if row else None

    def replace_aliases(self, product_id: str, aliases: List[Dict[str, Any]]) -> None:
        with self._lock, self._connect() as conn:
            conn.execute("DELETE FROM product_aliases WHERE product_id = ?", (product_id,))
            for a in aliases:
                val = (a.get("alias") or "").strip()
                if val:
                    conn.execute(
                        "INSERT OR IGNORE INTO product_aliases (id, product_id, alias, alias_type) VALUES (?, ?, ?, ?)",
                        (str(uuid.uuid4()), product_id, val, a.get("alias_type") or "alias"),
                    )

    def add_alias(self, product_id: str, alias: str, alias_type: str = "alias") -> None:
        cleaned = alias.strip()
        if not cleaned:
            return
        with self._lock, self._connect() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO product_aliases (id, product_id, alias, alias_type) VALUES (?, ?, ?, ?)",
                (str(uuid.uuid4()), product_id, cleaned, alias_type),
            )

    def list_all_aliases(self) -> List[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute("SELECT * FROM product_aliases ORDER BY LENGTH(alias) DESC").fetchall()
            return [dict(r) for r in rows]

    def add_review(self, product_version_id: str, review_status: str, reviewer: str, notes: Optional[str]) -> Dict[str, Any]:
        rid = str(uuid.uuid4())
        now = utc_now_iso()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO product_extraction_reviews (id, product_version_id, review_status, reviewer, reviewed_at, notes)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (rid, product_version_id, review_status, reviewer, now, notes),
            )
            row = conn.execute("SELECT * FROM product_extraction_reviews WHERE id = ?", (rid,)).fetchone()
            return dict(row)

    # ---------------- Complete Assembled Product Record ----------------
    def assemble_complete_product_record(
        self,
        product_id: str,
        version_id: Optional[str] = None,
        require_approved: bool = False,
    ) -> Optional[Dict[str, Any]]:
        summary = self.get_product_summary(product_id)
        if not summary:
            return None
        insurer = self.get_insurer(summary["insurer_id"])
        if not insurer:
            return None

        versions = self.list_versions(product_id)
        active_ver: Optional[Dict[str, Any]] = None
        if version_id:
            active_ver = self.get_version(version_id)
        elif require_approved:
            if summary.get("current_version_id"):
                cand = self.get_version(summary["current_version_id"])
                if cand and cand.get("approval_status") == "approved":
                    active_ver = cand
            if not active_ver:
                approved_vers = [v for v in versions if v.get("approval_status") == "approved"]
                active_ver = approved_vers[0] if approved_vers else None
        else:
            if summary.get("current_version_id"):
                active_ver = self.get_version(summary["current_version_id"])
            if not active_ver and versions:
                active_ver = versions[0]

        if require_approved and (not active_ver or active_ver.get("approval_status") != "approved"):
            return None

        vid = active_ver["id"] if active_ver else None
        docs = self.list_documents(product_version_id=vid) if vid else []
        doc_name_map = {d["id"]: d["document_name"] for d in docs}

        bool_cols = {
            "covered_up_to_si",
            "is_base_benefit",
            "refers_to_policy_wording",
            "included_automatically",
            "is_optional",
            "additional_premium_required",
            "quote_required",
        }

        with self._lock, self._connect() as conn:
            def _fetch(table: str) -> List[Dict[str, Any]]:
                if not vid:
                    return []
                rows = conn.execute(
                    f"SELECT * FROM {table} WHERE product_version_id = ? ORDER BY rowid ASC",
                    (vid,),
                ).fetchall()
                out = []
                for r in rows:
                    item = dict(r)
                    item["source_document_name"] = doc_name_map.get(item.get("source_document_id") or "")
                    for bc in bool_cols:
                        if bc in item and item[bc] is not None:
                            item[bc] = bool(item[bc])
                    out.append(item)
                return out

            variants = _fetch("product_variants")
            family_combinations = _fetch("product_family_combinations")
            suitability_profiles = _fetch("product_suitability_profiles")
            benefits = _fetch("product_benefits")
            eligibility = _fetch("product_eligibility")
            waiting_periods = _fetch("product_waiting_periods")
            exclusions = _fetch("product_exclusions")
            addons = _fetch("product_addons")
            financial_limits = _fetch("product_financial_limits")
            premium_rates = _fetch("product_premium_rates")
            discounts = _fetch("product_discounts")

            aliases = [
                dict(r)
                for r in conn.execute(
                    "SELECT * FROM product_aliases WHERE product_id = ? ORDER BY alias ASC", (product_id,)
                ).fetchall()
            ]
            reviews = (
                [
                    dict(r)
                    for r in conn.execute(
                        "SELECT * FROM product_extraction_reviews WHERE product_version_id = ? ORDER BY reviewed_at DESC",
                        (vid,),
                    ).fetchall()
                ]
                if vid
                else []
            )

        return {
            "product": summary,
            "insurer": insurer,
            "active_version": active_ver,
            "versions": versions,
            "documents": docs,
            "variants": variants,
            "family_combinations": family_combinations,
            "suitability_profiles": suitability_profiles,
            "benefits": benefits,
            "eligibility": eligibility,
            "waiting_periods": waiting_periods,
            "exclusions": exclusions,
            "addons": addons,
            "financial_limits": financial_limits,
            "premium_rates": premium_rates,
            "premium_rules": premium_rates,
            "discounts": discounts,
            "aliases": aliases,
            "reviews": reviews,
        }

    # ---------------- Meeting-Specific Product Analysis Persistence ----------------
    def save_meeting_product_analysis(
        self,
        meeting_id: str,
        mentions: List[Dict[str, Any]],
    ) -> None:
        now = utc_now_iso()
        with self._lock, self._connect() as conn:
            conn.execute("DELETE FROM meeting_product_mentions WHERE meeting_id = ?", (meeting_id,))
            conn.execute("DELETE FROM meeting_feature_reactions WHERE meeting_id = ?", (meeting_id,))
            conn.execute("DELETE FROM meeting_product_objections WHERE meeting_id = ?", (meeting_id,))

            for m in mentions:
                pid = m["product_id"]
                conn.execute(
                    """
                    INSERT INTO meeting_product_mentions (
                        id, meeting_id, product_id, product_version_id, variant_discussed,
                        mention_count, identification_status, customer_interest, supporting_evidence,
                        agent_explained_features, customer_asked_about, compared_with_other_products,
                        needs_clarification, recommended_follow_up, premium_guidance,
                        analysis_status, created_at, updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        str(uuid.uuid4()),
                        meeting_id,
                        pid,
                        m.get("product_version_id"),
                        m.get("variant_discussed"),
                        int(m.get("mention_count") or 1),
                        m.get("identification_status") or "exact",
                        m.get("customer_interest") or "Not Enough Evidence",
                        m.get("supporting_evidence"),
                        json.dumps(m.get("agent_explained_features") or [], ensure_ascii=False),
                        json.dumps(m.get("customer_asked_about") or [], ensure_ascii=False),
                        1 if m.get("compared_with_other_products") else 0,
                        json.dumps(m.get("needs_clarification") or [], ensure_ascii=False),
                        m.get("recommended_advisor_follow_up"),
                        m.get("premium_guidance") or "Official personalised quotation required.",
                        m.get("analysis_status") or "completed",
                        now,
                        now,
                    ),
                )

                for fr in m.get("feature_reactions") or []:
                    conn.execute(
                        """
                        INSERT INTO meeting_feature_reactions (
                            id, meeting_id, product_id, feature_name, reaction,
                            evidence, speaker_attribution, attribution_confidence, created_at
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            str(uuid.uuid4()),
                            meeting_id,
                            pid,
                            fr["feature_name"],
                            fr.get("reaction") or "Not Discussed",
                            fr.get("evidence"),
                            fr.get("speaker_attribution") or "unknown",
                            fr.get("attribution_confidence") or "low",
                            now,
                        ),
                    )

                for obj in m.get("objections") or []:
                    conn.execute(
                        """
                        INSERT INTO meeting_product_objections (
                            id, meeting_id, product_id, objection_type, description, evidence, created_at
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            str(uuid.uuid4()),
                            meeting_id,
                            pid,
                            obj.get("objection_type") or "General",
                            obj.get("description") or "",
                            obj.get("evidence"),
                            now,
                        ),
                    )

    def get_meeting_product_analysis(self, meeting_id: str) -> List[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            mrows = conn.execute(
                """
                SELECT mpm.*, p.product_name, pv.uin, pv.version
                FROM meeting_product_mentions mpm
                JOIN insurance_products p ON p.id = mpm.product_id
                LEFT JOIN product_versions pv ON pv.id = mpm.product_version_id
                WHERE mpm.meeting_id = ?
                ORDER BY mpm.mention_count DESC, p.product_name ASC
                """,
                (meeting_id,),
            ).fetchall()

            results = []
            for r in mrows:
                item = dict(r)
                pid = item["product_id"]
                item["agent_explained_features"] = json.loads(item.get("agent_explained_features") or "[]")
                item["customer_asked_about"] = json.loads(item.get("customer_asked_about") or "[]")
                item["compared_with_other_products"] = bool(item.get("compared_with_other_products"))
                item["needs_clarification"] = json.loads(item.get("needs_clarification") or "[]")
                item["recommended_advisor_follow_up"] = item.pop("recommended_follow_up", None)

                frs = conn.execute(
                    "SELECT * FROM meeting_feature_reactions WHERE meeting_id = ? AND product_id = ?",
                    (meeting_id, pid),
                ).fetchall()
                objs = conn.execute(
                    "SELECT * FROM meeting_product_objections WHERE meeting_id = ? AND product_id = ?",
                    (meeting_id, pid),
                ).fetchall()
                item["feature_reactions"] = [dict(x) for x in frs]
                item["objections"] = [dict(x) for x in objs]
                results.append(item)
            return results


@lru_cache
def get_product_db() -> ProductIntelligenceRepository:
    settings = get_settings()
    db_path = Path(settings.local_data_dir) / "insurevoice.db"
    return ProductIntelligenceRepository(db_path)
