"""Tests proving purchased subscriptions survive Vercel/serverless SQLite cold starts."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from app.db import Database
from app.subscriptions import SubscriptionService


def test_subscription_upgrade_survives_cold_start_db(tmp_path: Path):
    """Simulates Instance A upgrading to professional and Instance B booting a fresh empty SQLite DB."""
    memory_store: dict[str, dict] = {}

    def fake_save(user_email, plan_id, status="active", period_start=None, period_end=None, cancel_at_period_end=False):
        memory_store[user_email.lower()] = {
            "user_email": user_email.lower(),
            "plan_id": plan_id,
            "status": status,
            "period_start": period_start,
            "period_end": period_end,
            "cancel_at_period_end": bool(cancel_at_period_end),
        }
        return True

    def fake_load(user_email):
        return memory_store.get(user_email.lower())

    with (
        patch("app.pg_store.save_subscription", side_effect=fake_save),
        patch("app.pg_store.load_subscription", side_effect=fake_load),
    ):
        # Instance A: user signs up and buys Professional plan
        db_a = Database(tmp_path / "instance_a.db")
        subs_a = SubscriptionService(db_a)
        user_a = db_a.create_user("buyer@lexgov.com.bd", "hash", "salt", "Buyer")
        ws_a = db_a.create_workspace("Buyer Corp")
        db_a.create_membership(user_a["id"], ws_a["id"], role="owner")
        subs_a.ensure_free_subscription(ws_a["id"])
        upgraded = subs_a.upgrade_plan(ws_a["id"], "professional")
        assert upgraded["plan_id"] == "professional"
        db_a.close()

        # Instance B: brand-new empty SQLite DB (Vercel cold start)
        db_b = Database(tmp_path / "instance_b.db")
        subs_b = SubscriptionService(db_b)
        user_b = db_b.create_user("buyer@lexgov.com.bd", "hash", "salt", "Buyer")
        ws_b = db_b.create_workspace("Buyer Corp")
        db_b.create_membership(user_b["id"], ws_b["id"], role="owner")

        # Must restore 'professional' instead of resetting to 'free'
        restored = subs_b.ensure_free_subscription(ws_b["id"])
        assert restored["plan_id"] == "professional"
        assert restored["status"] == "active"

        # Explicit sync also preserves cancellation state
        subs_a_canceled = subs_b.cancel_subscription(ws_b["id"])
        assert subs_a_canceled["cancel_at_period_end"] == 1
        db_b.close()

        # Instance C: fresh empty SQLite DB sees canceled professional plan
        db_c = Database(tmp_path / "instance_c.db")
        subs_c = SubscriptionService(db_c)
        user_c = db_c.create_user("buyer@lexgov.com.bd", "hash", "salt", "Buyer")
        ws_c = db_c.create_workspace("Buyer Corp")
        db_c.create_membership(user_c["id"], ws_c["id"], role="owner")
        synced = subs_c.sync_from_durable(ws_c["id"])
        assert synced["plan_id"] == "professional"
        assert bool(synced["cancel_at_period_end"]) is True
        db_c.close()
