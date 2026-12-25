"""Durable Supabase PostgreSQL persistence helper for serverless deployments.

On Vercel, local SQLite lives under ephemeral ``/tmp/storage/compliance.db``
which resets whenever a Lambda cold-starts or scales across instances.
When ``DATABASE_URL`` is configured (outside ``APP_ENV=test``), this module
persists workspace subscriptions and legacy email/password user accounts in
Supabase PostgreSQL so upgrades and logins survive every cold start.
"""

from __future__ import annotations

import logging
import os
from typing import Any

logger = logging.getLogger("complianceos.pg_store")

_SCHEMA_READY = False

_DDL = """
CREATE TABLE IF NOT EXISTS public.app_subscriptions (
    user_email TEXT PRIMARY KEY,
    plan_id TEXT NOT NULL DEFAULT 'free',
    status TEXT NOT NULL DEFAULT 'active',
    period_start TEXT,
    period_end TEXT,
    cancel_at_period_end BOOLEAN NOT NULL DEFAULT FALSE,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS public.app_users (
    email TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    salt TEXT NOT NULL,
    full_name TEXT,
    workspace_name TEXT,
    is_platform_admin BOOLEAN NOT NULL DEFAULT FALSE,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS public.app_company_profiles (
    id TEXT PRIMARY KEY,
    owner_email TEXT NOT NULL,
    company_name TEXT NOT NULL,
    industry TEXT NOT NULL DEFAULT '',
    country TEXT NOT NULL DEFAULT 'Bangladesh',
    description TEXT,
    created_at TEXT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_app_company_profiles_owner ON public.app_company_profiles(owner_email);

CREATE TABLE IF NOT EXISTS public.app_documents (
    id TEXT PRIMARY KEY,
    owner_email TEXT NOT NULL,
    company_profile_id TEXT NOT NULL,
    filename TEXT NOT NULL,
    text TEXT NOT NULL,
    chunk_count INTEGER NOT NULL DEFAULT 0,
    extraction_method TEXT NOT NULL DEFAULT 'text',
    ocr_confidence DOUBLE PRECISION,
    ocr_notes TEXT,
    created_at TEXT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_app_documents_owner ON public.app_documents(owner_email);

CREATE TABLE IF NOT EXISTS public.app_action_plans (
    id TEXT PRIMARY KEY,
    owner_email TEXT NOT NULL,
    company_profile_id TEXT NOT NULL,
    document_id TEXT NOT NULL,
    data_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_app_action_plans_owner ON public.app_action_plans(owner_email);

ALTER TABLE public.app_subscriptions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.app_users ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.app_company_profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.app_documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.app_action_plans ENABLE ROW LEVEL SECURITY;
"""


def _dsn() -> str | None:
    if (os.getenv("APP_ENV") or "").strip().lower() == "test":
        return None
    val = (os.getenv("DATABASE_URL") or "").strip()
    return val or None


def is_enabled() -> bool:
    return _dsn() is not None


def _connect():
    import psycopg  # lazy import so tests without psycopg still run

    dsn = _dsn()
    if not dsn:
        return None
    return psycopg.connect(dsn, connect_timeout=5, autocommit=True)


def ensure_schema() -> bool:
    global _SCHEMA_READY
    if _SCHEMA_READY:
        return True
    dsn = _dsn()
    if not dsn:
        return False
    try:
        with _connect() as conn:
            if conn is None:
                return False
            with conn.cursor() as cur:
                cur.execute(_DDL)
        _SCHEMA_READY = True
        return True
    except Exception as exc:
        logger.warning("Could not ensure durable Postgres schema: %s", exc)
        return False


def save_subscription(
    user_email: str,
    plan_id: str,
    status: str = "active",
    period_start: str | None = None,
    period_end: str | None = None,
    cancel_at_period_end: bool = False,
) -> bool:
    """Upserts a subscription durably in Supabase Postgres keyed by lowercase owner email."""
    if not user_email or not _dsn():
        return False
    if not ensure_schema():
        return False
    try:
        with _connect() as conn:
            if conn is None:
                return False
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO public.app_subscriptions
                        (user_email, plan_id, status, period_start, period_end, cancel_at_period_end, updated_at)
                    VALUES (%s, %s, %s, %s, %s, %s, NOW())
                    ON CONFLICT (user_email) DO UPDATE SET
                        plan_id = EXCLUDED.plan_id,
                        status = EXCLUDED.status,
                        period_start = EXCLUDED.period_start,
                        period_end = EXCLUDED.period_end,
                        cancel_at_period_end = EXCLUDED.cancel_at_period_end,
                        updated_at = NOW()
                    """,
                    (
                        user_email.strip().lower(),
                        plan_id,
                        status,
                        period_start,
                        period_end,
                        bool(cancel_at_period_end),
                    ),
                )
        return True
    except Exception as exc:
        logger.warning("Failed saving durable subscription for %s: %s", user_email, exc)
        return False


def load_subscription(user_email: str) -> dict[str, Any] | None:
    """Loads a durable subscription record from Supabase Postgres by lowercase owner email."""
    if not user_email or not _dsn():
        return None
    if not ensure_schema():
        return None
    try:
        with _connect() as conn:
            if conn is None:
                return None
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT user_email, plan_id, status, period_start, period_end, cancel_at_period_end
                    FROM public.app_subscriptions
                    WHERE user_email = %s
                    """,
                    (user_email.strip().lower(),),
                )
                row = cur.fetchone()
                if not row:
                    return None
                return {
                    "user_email": row[0],
                    "plan_id": row[1],
                    "status": row[2],
                    "period_start": row[3],
                    "period_end": row[4],
                    "cancel_at_period_end": bool(row[5]),
                }
    except Exception as exc:
        logger.warning("Failed loading durable subscription for %s: %s", user_email, exc)
        return None


def delete_subscription(user_email: str) -> bool:
    if not user_email or not _dsn():
        return False
    if not ensure_schema():
        return False
    try:
        with _connect() as conn:
            if conn is None:
                return False
            with conn.cursor() as cur:
                cur.execute("DELETE FROM public.app_subscriptions WHERE user_email = %s", (user_email.strip().lower(),))
        return True
    except Exception as exc:
        logger.warning("Failed deleting durable subscription for %s: %s", user_email, exc)
        return False


def save_user(
    email: str,
    user_id: str,
    password_hash: str,
    salt: str,
    full_name: str | None = None,
    workspace_name: str | None = None,
    is_platform_admin: bool = False,
) -> bool:
    if not email or not _dsn():
        return False
    if not ensure_schema():
        return False
    try:
        with _connect() as conn:
            if conn is None:
                return False
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO public.app_users
                        (email, user_id, password_hash, salt, full_name, workspace_name, is_platform_admin, updated_at)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, NOW())
                    ON CONFLICT (email) DO UPDATE SET
                        password_hash = EXCLUDED.password_hash,
                        salt = EXCLUDED.salt,
                        full_name = COALESCE(EXCLUDED.full_name, public.app_users.full_name),
                        workspace_name = COALESCE(EXCLUDED.workspace_name, public.app_users.workspace_name),
                        is_platform_admin = EXCLUDED.is_platform_admin,
                        updated_at = NOW()
                    """,
                    (
                        email.strip().lower(),
                        user_id,
                        password_hash,
                        salt,
                        full_name,
                        workspace_name,
                        bool(is_platform_admin),
                    ),
                )
        return True
    except Exception as exc:
        logger.warning("Failed saving durable user for %s: %s", email, exc)
        return False


def load_user(email: str) -> dict[str, Any] | None:
    if not email or not _dsn():
        return None
    if not ensure_schema():
        return None
    try:
        with _connect() as conn:
            if conn is None:
                return None
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT email, user_id, password_hash, salt, full_name, workspace_name, is_platform_admin
                    FROM public.app_users
                    WHERE email = %s
                    """,
                    (email.strip().lower(),),
                )
                row = cur.fetchone()
                if not row:
                    return None
                return {
                    "email": row[0],
                    "user_id": row[1],
                    "password_hash": row[2],
                    "salt": row[3],
                    "full_name": row[4],
                    "workspace_name": row[5],
                    "is_platform_admin": bool(row[6]),
                }
    except Exception as exc:
        logger.warning("Failed loading durable user for %s: %s", email, exc)
        return None


# ---------------------------------------------------------------------------
# Durable Company Profiles, SOP Documents & Action Plans (Serverless Continuity)
# ---------------------------------------------------------------------------

def save_company_profile(owner_email: str, record: dict[str, Any]) -> bool:
    if not owner_email or not _dsn() or not ensure_schema():
        return False
    try:
        with _connect() as conn:
            if conn is None:
                return False
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO public.app_company_profiles
                        (id, owner_email, company_name, industry, country, description, created_at, updated_at)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, NOW())
                    ON CONFLICT (id) DO UPDATE SET
                        company_name = EXCLUDED.company_name,
                        industry = EXCLUDED.industry,
                        country = EXCLUDED.country,
                        description = EXCLUDED.description,
                        updated_at = NOW()
                    """,
                    (
                        record["id"],
                        owner_email.strip().lower(),
                        record.get("company_name") or "",
                        record.get("industry") or "",
                        record.get("country") or "Bangladesh",
                        record.get("description"),
                        record.get("created_at") or "",
                    ),
                )
        return True
    except Exception as exc:
        logger.warning("Failed saving durable company profile %s: %s", record.get("id"), exc)
        return False


def load_company_profile(company_id: str, owner_email: str | None = None) -> dict[str, Any] | None:
    if not company_id or not _dsn() or not ensure_schema():
        return None
    try:
        with _connect() as conn:
            if conn is None:
                return None
            with conn.cursor() as cur:
                if owner_email:
                    cur.execute(
                        "SELECT id, owner_email, company_name, industry, country, description, created_at "
                        "FROM public.app_company_profiles WHERE id = %s AND owner_email = %s",
                        (company_id, owner_email.strip().lower()),
                    )
                else:
                    cur.execute(
                        "SELECT id, owner_email, company_name, industry, country, description, created_at "
                        "FROM public.app_company_profiles WHERE id = %s",
                        (company_id,),
                    )
                row = cur.fetchone()
                if not row:
                    return None
                return {
                    "id": row[0],
                    "owner_email": row[1],
                    "company_name": row[2],
                    "industry": row[3],
                    "country": row[4],
                    "description": row[5],
                    "created_at": row[6],
                }
    except Exception as exc:
        logger.warning("Failed loading durable company profile %s: %s", company_id, exc)
        return None


def list_company_profiles(owner_email: str) -> list[dict[str, Any]]:
    if not owner_email or not _dsn() or not ensure_schema():
        return []
    try:
        with _connect() as conn:
            if conn is None:
                return []
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT id, owner_email, company_name, industry, country, description, created_at "
                    "FROM public.app_company_profiles WHERE owner_email = %s ORDER BY created_at DESC",
                    (owner_email.strip().lower(),),
                )
                return [
                    {
                        "id": r[0],
                        "owner_email": r[1],
                        "company_name": r[2],
                        "industry": r[3],
                        "country": r[4],
                        "description": r[5],
                        "created_at": r[6],
                    }
                    for r in cur.fetchall()
                ]
    except Exception as exc:
        logger.warning("Failed listing durable company profiles for %s: %s", owner_email, exc)
        return []


def save_document(owner_email: str, record: dict[str, Any]) -> bool:
    if not owner_email or not _dsn() or not ensure_schema():
        return False
    try:
        with _connect() as conn:
            if conn is None:
                return False
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO public.app_documents
                        (id, owner_email, company_profile_id, filename, text, chunk_count,
                         extraction_method, ocr_confidence, ocr_notes, created_at, updated_at)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NOW())
                    ON CONFLICT (id) DO UPDATE SET
                        filename = EXCLUDED.filename,
                        text = EXCLUDED.text,
                        chunk_count = EXCLUDED.chunk_count,
                        extraction_method = EXCLUDED.extraction_method,
                        ocr_confidence = EXCLUDED.ocr_confidence,
                        ocr_notes = EXCLUDED.ocr_notes,
                        updated_at = NOW()
                    """,
                    (
                        record["id"],
                        owner_email.strip().lower(),
                        record["company_profile_id"],
                        record.get("filename") or "",
                        record.get("text") or "",
                        int(record.get("chunk_count") or 0),
                        record.get("extraction_method") or "text",
                        record.get("ocr_confidence"),
                        record.get("ocr_notes"),
                        record.get("created_at") or "",
                    ),
                )
        return True
    except Exception as exc:
        logger.warning("Failed saving durable document %s: %s", record.get("id"), exc)
        return False


def load_document(doc_id: str, owner_email: str | None = None) -> dict[str, Any] | None:
    if not doc_id or not _dsn() or not ensure_schema():
        return None
    try:
        with _connect() as conn:
            if conn is None:
                return None
            with conn.cursor() as cur:
                if owner_email:
                    cur.execute(
                        "SELECT id, owner_email, company_profile_id, filename, text, chunk_count, "
                        "extraction_method, ocr_confidence, ocr_notes, created_at "
                        "FROM public.app_documents WHERE id = %s AND owner_email = %s",
                        (doc_id, owner_email.strip().lower()),
                    )
                else:
                    cur.execute(
                        "SELECT id, owner_email, company_profile_id, filename, text, chunk_count, "
                        "extraction_method, ocr_confidence, ocr_notes, created_at "
                        "FROM public.app_documents WHERE id = %s",
                        (doc_id,),
                    )
                row = cur.fetchone()
                if not row:
                    return None
                return {
                    "id": row[0],
                    "owner_email": row[1],
                    "company_profile_id": row[2],
                    "filename": row[3],
                    "text": row[4],
                    "chunk_count": row[5],
                    "extraction_method": row[6],
                    "ocr_confidence": row[7],
                    "ocr_notes": row[8],
                    "created_at": row[9],
                }
    except Exception as exc:
        logger.warning("Failed loading durable document %s: %s", doc_id, exc)
        return None


def list_documents(owner_email: str) -> list[dict[str, Any]]:
    if not owner_email or not _dsn() or not ensure_schema():
        return []
    try:
        with _connect() as conn:
            if conn is None:
                return []
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT id, owner_email, company_profile_id, filename, text, chunk_count, "
                    "extraction_method, ocr_confidence, ocr_notes, created_at "
                    "FROM public.app_documents WHERE owner_email = %s ORDER BY created_at DESC",
                    (owner_email.strip().lower(),),
                )
                return [
                    {
                        "id": r[0],
                        "owner_email": r[1],
                        "company_profile_id": r[2],
                        "filename": r[3],
                        "text": r[4],
                        "chunk_count": r[5],
                        "extraction_method": r[6],
                        "ocr_confidence": r[7],
                        "ocr_notes": r[8],
                        "created_at": r[9],
                    }
                    for r in cur.fetchall()
                ]
    except Exception as exc:
        logger.warning("Failed listing durable documents for %s: %s", owner_email, exc)
        return []


def save_action_plan(
    owner_email: str,
    plan: dict[str, Any],
    company_profile_id: str,
    document_id: str,
) -> bool:
    import json

    if not owner_email or not _dsn() or not ensure_schema():
        return False
    try:
        with _connect() as conn:
            if conn is None:
                return False
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO public.app_action_plans
                        (id, owner_email, company_profile_id, document_id, data_json, created_at, updated_at)
                    VALUES (%s, %s, %s, %s, %s, %s, NOW())
                    ON CONFLICT (id) DO UPDATE SET
                        data_json = EXCLUDED.data_json,
                        updated_at = NOW()
                    """,
                    (
                        plan["id"],
                        owner_email.strip().lower(),
                        company_profile_id,
                        document_id,
                        json.dumps(plan),
                        plan.get("created_at") or "",
                    ),
                )
        return True
    except Exception as exc:
        logger.warning("Failed saving durable action plan %s: %s", plan.get("id"), exc)
        return False


def load_action_plan(plan_id: str, owner_email: str | None = None) -> dict[str, Any] | None:
    if not plan_id or not _dsn() or not ensure_schema():
        return None
    try:
        with _connect() as conn:
            if conn is None:
                return None
            with conn.cursor() as cur:
                if owner_email:
                    cur.execute(
                        "SELECT id, owner_email, company_profile_id, document_id, data_json, created_at "
                        "FROM public.app_action_plans WHERE id = %s AND owner_email = %s",
                        (plan_id, owner_email.strip().lower()),
                    )
                else:
                    cur.execute(
                        "SELECT id, owner_email, company_profile_id, document_id, data_json, created_at "
                        "FROM public.app_action_plans WHERE id = %s",
                        (plan_id,),
                    )
                row = cur.fetchone()
                if not row:
                    return None
                return {
                    "id": row[0],
                    "owner_email": row[1],
                    "company_profile_id": row[2],
                    "document_id": row[3],
                    "data_json": row[4],
                    "created_at": row[5],
                }
    except Exception as exc:
        logger.warning("Failed loading durable action plan %s: %s", plan_id, exc)
        return None


def list_action_plans(owner_email: str, cutoff_date: str | None = None) -> list[dict[str, Any]]:
    if not owner_email or not _dsn() or not ensure_schema():
        return []
    try:
        with _connect() as conn:
            if conn is None:
                return []
            with conn.cursor() as cur:
                if cutoff_date:
                    cur.execute(
                        "SELECT id, owner_email, company_profile_id, document_id, data_json, created_at "
                        "FROM public.app_action_plans WHERE owner_email = %s AND created_at >= %s "
                        "ORDER BY created_at DESC",
                        (owner_email.strip().lower(), cutoff_date),
                    )
                else:
                    cur.execute(
                        "SELECT id, owner_email, company_profile_id, document_id, data_json, created_at "
                        "FROM public.app_action_plans WHERE owner_email = %s ORDER BY created_at DESC",
                        (owner_email.strip().lower(),),
                    )
                return [
                    {
                        "id": r[0],
                        "owner_email": r[1],
                        "company_profile_id": r[2],
                        "document_id": r[3],
                        "data_json": r[4],
                        "created_at": r[5],
                    }
                    for r in cur.fetchall()
                ]
    except Exception as exc:
        logger.warning("Failed listing durable action plans for %s: %s", owner_email, exc)
        return []


def delete_test_records(owner_email: str) -> bool:
    if not owner_email or not _dsn() or not ensure_schema():
        return False
    low = owner_email.strip().lower()
    try:
        with _connect() as conn:
            if conn is None:
                return False
            with conn.cursor() as cur:
                cur.execute("DELETE FROM public.app_action_plans WHERE owner_email = %s", (low,))
                cur.execute("DELETE FROM public.app_documents WHERE owner_email = %s", (low,))
                cur.execute("DELETE FROM public.app_company_profiles WHERE owner_email = %s", (low,))
        return True
    except Exception as exc:
        logger.warning("Failed cleaning up test records for %s: %s", low, exc)
        return False
