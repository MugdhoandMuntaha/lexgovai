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


def test_company_document_action_plan_survive_cold_start_and_enforce_isolation(tmp_path: Path):
    """Proves company profiles, SOPs, and action plans survive Vercel cold starts with strict tenant isolation."""
    companies_store: dict[str, dict] = {}
    docs_store: dict[str, dict] = {}
    plans_store: dict[str, dict] = {}

    import json

    def save_comp(owner_email, record):
        companies_store[record["id"]] = {**record, "owner_email": owner_email.lower()}
        return True

    def load_comp(company_id, owner_email=None):
        r = companies_store.get(company_id)
        if not r:
            return None
        if owner_email and r["owner_email"] != owner_email.lower():
            return None
        return r

    def list_comps(owner_email):
        return [r for r in companies_store.values() if r["owner_email"] == owner_email.lower()]

    def save_doc(owner_email, record):
        docs_store[record["id"]] = {**record, "owner_email": owner_email.lower()}
        return True

    def load_doc(doc_id, owner_email=None):
        r = docs_store.get(doc_id)
        if not r:
            return None
        if owner_email and r["owner_email"] != owner_email.lower():
            return None
        return r

    def list_docs(owner_email):
        return [r for r in docs_store.values() if r["owner_email"] == owner_email.lower()]

    def save_plan(owner_email, plan, company_profile_id, document_id):
        plans_store[plan["id"]] = {
            "id": plan["id"],
            "owner_email": owner_email.lower(),
            "company_profile_id": company_profile_id,
            "document_id": document_id,
            "data_json": json.dumps(plan),
            "created_at": plan["created_at"],
        }
        return True

    def load_plan(plan_id, owner_email=None):
        r = plans_store.get(plan_id)
        if not r:
            return None
        if owner_email and r["owner_email"] != owner_email.lower():
            return None
        return r

    def list_plans(owner_email, cutoff_date=None):
        rows = [r for r in plans_store.values() if r["owner_email"] == owner_email.lower()]
        if cutoff_date:
            rows = [r for r in rows if r["created_at"] >= cutoff_date]
        return rows

    with (
        patch("app.pg_store.save_company_profile", side_effect=save_comp),
        patch("app.pg_store.load_company_profile", side_effect=load_comp),
        patch("app.pg_store.list_company_profiles", side_effect=list_comps),
        patch("app.pg_store.save_document", side_effect=save_doc),
        patch("app.pg_store.load_document", side_effect=load_doc),
        patch("app.pg_store.list_documents", side_effect=list_docs),
        patch("app.pg_store.save_action_plan", side_effect=save_plan),
        patch("app.pg_store.load_action_plan", side_effect=load_plan),
        patch("app.pg_store.list_action_plans", side_effect=list_plans),
    ):
        # Instance A: User A creates company, uploads SOP, and saves Action Plan
        db_a = Database(tmp_path / "cold_a.db")
        u_a = db_a.create_user("alice@company-a.com", "h", "s", "Alice")
        ws_a = db_a.create_workspace("Company A")
        db_a.create_membership(u_a["id"], ws_a["id"], role="owner")
        comp = db_a.create_company("Company A Ltd.", "Manufacturing", "Bangladesh", "Factory", workspace_id=ws_a["id"])
        doc = db_a.create_document(comp["id"], "HR_SOP.pdf", "Section 1 Leave policy.", 1, "doc_alice_1", workspace_id=ws_a["id"])
        plan_obj = {
            "id": "plan_alice_999",
            "impact_score": 78,
            "urgency": "high",
            "created_at": "2026-12-25T17:00:00+00:00",
            "findings": [],
        }
        db_a.save_action_plan(plan_obj, comp["id"], doc["id"], workspace_id=ws_a["id"])
        db_a.close()

        # Instance B: brand-new empty SQLite DB with a NEW workspace_id for Alice
        db_b = Database(tmp_path / "cold_b.db")
        u_a2 = db_b.create_user("alice@company-a.com", "h", "s", "Alice")
        ws_a2 = db_b.create_workspace("Company A (New Lambda)")
        db_b.create_membership(u_a2["id"], ws_a2["id"], role="owner")

        assert db_b.get_company(comp["id"], workspace_id=ws_a2["id"]) is not None
        assert db_b.get_document(doc["id"], workspace_id=ws_a2["id"]) is not None
        loaded_plan = db_b.get_action_plan("plan_alice_999", workspace_id=ws_a2["id"])
        assert loaded_plan is not None and loaded_plan["id"] == "plan_alice_999"
        assert len(db_b.list_action_plans(ws_a2["id"])) == 1

        # Tenant isolation: User B MUST NOT read Alice's action plan or SOP
        u_b = db_b.create_user("bob@company-b.com", "h", "s", "Bob")
        ws_b = db_b.create_workspace("Company B")
        db_b.create_membership(u_b["id"], ws_b["id"], role="owner")
        assert db_b.get_action_plan("plan_alice_999", workspace_id=ws_b["id"]) is None
        assert db_b.get_document(doc["id"], workspace_id=ws_b["id"]) is None
        assert db_b.get_company(comp["id"], workspace_id=ws_b["id"]) is None
        db_b.close()
