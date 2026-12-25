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

ALTER TABLE public.app_subscriptions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.app_users ENABLE ROW LEVEL SECURITY;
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
