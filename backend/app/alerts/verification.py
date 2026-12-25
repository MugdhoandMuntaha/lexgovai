"""Contact Verification & Consent Management for LexGOV AI Alert Center.

Handles OTP generation and verification for SMS, signed email confirmation tokens,
explicit opt-in timestamps for WhatsApp, and masking helpers.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import random
import re
import time
from datetime import datetime, timedelta, timezone
from typing import Any

from ..db import Database, utcnow
from .channels.email import EmailChannelAdapter
from .channels.sms import normalize_bd_phone, mask_phone_number


_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")


def normalize_email(email: str) -> str:
    """Validates and normalizes an email address."""
    cleaned = (email or "").strip().lower()
    if not cleaned or not _EMAIL_RE.match(cleaned):
        raise ValueError("Please enter a valid email address.")
    return cleaned


def mask_email(email: str) -> str:
    """Masks an email for privacy e.g. j***d@example.com."""
    if "@" not in email:
        return "***"
    user, domain = email.split("@", 1)
    if len(user) <= 2:
        masked_user = user[0] + "*"
    else:
        masked_user = user[0] + "*" * (len(user) - 2) + user[-1]
    return f"{masked_user}@{domain}"


def hash_otp_code(code: str, salt: str = "cos_otp_salt_bd") -> str:
    """Computes a SHA-256 hash of the 6-digit OTP code."""
    return hashlib.sha256(f"{salt}:{code}".encode("utf-8")).hexdigest()


class VerificationService:
    def __init__(self, db: Database):
        self.db = db

    def request_phone_otp(self, user_id: str, phone_number: str) -> tuple[str, str]:
        """Generates a 6-digit OTP, stores hashed code with 10-min expiry, returns (otp_code, normalized_phone)."""
        norm_phone = normalize_bd_phone(phone_number)
        
        # Check rate-limit: 1 OTP request per 60 seconds
        latest = self.db.get_latest_sms_otp(norm_phone, user_id)
        if latest:
            created_dt = datetime.fromisoformat(latest["created_at"])
            now_dt = datetime.now(timezone.utc)
            if (now_dt - created_dt).total_seconds() < 60:
                raise ValueError("Please wait 60 seconds before requesting another verification code.")

        code = f"{random.randint(100000, 999999)}"
        code_hash = hash_otp_code(code)
        expires_at = (datetime.now(timezone.utc) + timedelta(minutes=10)).isoformat(timespec="seconds")

        self.db.create_sms_otp(norm_phone, user_id, code_hash, expires_at)
        return code, norm_phone

    def verify_phone_otp(self, user_id: str, phone_number: str, code: str) -> bool:
        """Verifies the submitted 6-digit OTP. Enforces max 3 attempts and 10-minute expiry."""
        norm_phone = normalize_bd_phone(phone_number)
        latest = self.db.get_latest_sms_otp(norm_phone, user_id)
        if not latest:
            return False

        now_dt = datetime.now(timezone.utc)
        expires_dt = datetime.fromisoformat(latest["expires_at"])
        if now_dt > expires_dt:
            self.db.delete_sms_otp(latest["id"])
            raise ValueError("Verification code has expired. Please request a new code.")

        attempts = self.db.increment_sms_otp_attempts(latest["id"])
        if attempts > 3:
            self.db.delete_sms_otp(latest["id"])
            raise ValueError("Too many invalid attempts. This verification code has been invalidated.")

        expected_hash = latest["code_hash"]
        submitted_hash = hash_otp_code(code.strip())

        if hmac.compare_digest(submitted_hash, expected_hash):
            # Success! Delete OTP record and mark user channel verified
            self.db.delete_sms_otp(latest["id"])
            masked = mask_phone_number(norm_phone)
            self.db.set_user_channel(user_id, "sms", norm_phone, display_address=masked)
            self.db.verify_user_channel(user_id, "sms")
            return True

        return False

    def opt_in_whatsapp(self, user_id: str, phone_number: str | None = None) -> bool:
        """Verifies phone number and records explicit WhatsApp consent."""
        if not phone_number or "*" in phone_number:
            channels = self.db.get_user_channels(user_id)
            sms_ch = next((c for c in channels if c["channel"] == "sms" and c.get("verified_at")), None)
            if not sms_ch:
                raise ValueError("A verified phone number is required before opting in to WhatsApp.")
            norm_phone = sms_ch["address"]
        else:
            norm_phone = normalize_bd_phone(phone_number)

        masked = mask_phone_number(norm_phone)
        self.db.set_user_channel(user_id, "whatsapp", norm_phone, display_address=masked)
        self.db.verify_user_channel(user_id, "whatsapp")
        self.db.opt_in_whatsapp(user_id)
        return True

    def opt_out_channel(self, user_id: str, channel: str) -> bool:
        """Records immediate opt-out for a communication channel."""
        return self.db.opt_out_user_channel(user_id, channel)

    def re_opt_in_channel(self, user_id: str, channel: str) -> bool:
        """Removes opt-out state for a communication channel."""
        return self.db.re_opt_in_user_channel(user_id, channel)

    # -----------------------------------------------------------------------
    # Recipient Email Verification (Gmail-only MVP)
    # -----------------------------------------------------------------------

    def request_email_verification(
        self,
        user_id: str,
        email: str,
        email_adapter: EmailChannelAdapter | None = None,
        workspace_id: str | None = None,
    ) -> dict[str, Any]:
        """Generates a 6-digit verification code and sends it via the configured Gmail SMTP adapter."""
        norm_email = normalize_email(email)
        otp_key = f"email:{norm_email}"

        # Rate-limit: 1 verification email per 60 seconds
        latest = self.db.get_latest_sms_otp(otp_key, user_id)
        if latest:
            created_dt = datetime.fromisoformat(latest["created_at"])
            if created_dt.tzinfo is None:
                created_dt = created_dt.replace(tzinfo=timezone.utc)
            now_dt = datetime.now(timezone.utc)
            if (now_dt - created_dt).total_seconds() < 60:
                raise ValueError("Please wait 60 seconds before requesting another verification code.")

        adapter = email_adapter or EmailChannelAdapter()
        if not adapter.use_mock and not adapter.provider.is_configured():
            self.db.log_legal_audit(
                event_type="email_verification_blocked_unconfigured",
                entity_type="user_channel",
                entity_id=f"{user_id}:email",
                workspace_id=workspace_id,
                actor_id=user_id,
                verification_status="not_configured",
                details={"masked_email": mask_email(norm_email), "reason": "gmail_not_configured"},
            )
            return {
                "status": "not_configured",
                "masked_email": mask_email(norm_email),
                "provider": adapter.provider.provider_name,
                "error": "Gmail SMTP is not configured on the server. Configure GMAIL_SMTP_USER and GMAIL_APP_PASSWORD first.",
            }

        code = f"{random.randint(100000, 999999)}"
        code_hash = hash_otp_code(code)
        expires_at = (datetime.now(timezone.utc) + timedelta(minutes=10)).isoformat(timespec="seconds")

        # Register email channel as unverified until confirmed
        existing = self.db.get_user_channel(user_id, "email")
        if not existing or existing.get("address") != norm_email:
            self.db.set_user_channel(user_id, "email", norm_email, display_address=mask_email(norm_email))
            if existing and existing.get("address") != norm_email:
                with self.db._lock:
                    self.db._conn.execute(
                        "UPDATE user_channels SET verified_at = NULL WHERE user_id = ? AND channel = 'email'",
                        (user_id,),
                    )
                    self.db._conn.commit()

        self.db.create_sms_otp(otp_key, user_id, code_hash, expires_at)

        base_url = os.getenv("APP_BASE_URL", "http://localhost:3000").rstrip("/")
        subject = "LexGOV AI: Verify your alert email address"
        plain_body = (
            f"Your LexGOV AI email verification code is: {code}\n\n"
            f"This code expires in 10 minutes. Enter it on the Notification Preferences page to enable email compliance alerts.\n"
            f"Settings link: {base_url}/settings/notifications\n\n"
            f"If you did not request this verification, you can safely ignore this email."
        )
        html_body = (
            f"<div style=\"font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Arial,sans-serif;max-width:520px;margin:0 auto;padding:24px;color:#0F172A;border:1px solid #E2E8F0;border-radius:12px;background:#FFFFFF;\">"
            f"<div style=\"font-size:18px;font-weight:700;margin-bottom:16px;\">LexGOV <span style=\"color:#0D6E6E;\">AI</span></div>"
            f"<h2 style=\"font-size:16px;font-weight:700;margin:0 0 12px;\">Verify your alert email address</h2>"
            f"<p style=\"font-size:14px;color:#334155;line-height:1.5;\">Enter the verification code below in Notification Preferences to receive LexGOV AI regulatory and compliance alerts.</p>"
            f"<div style=\"margin:20px 0;padding:16px;background:#E8F5F4;border:1px solid #B6DFDC;border-radius:8px;text-align:center;font-size:28px;font-weight:700;letter-spacing:0.25em;color:#0D6E6E;font-family:monospace;\">{code}</div>"
            f"<p style=\"font-size:12px;color:#64748B;\">Expires in 10 minutes. <a href=\"{base_url}/settings/notifications\" style=\"color:#0D6E6E;\">Open Notification Preferences</a></p>"
            f"</div>"
        )

        send_res = adapter.send(
            alert_id=f"email_verify_{user_id[:8]}",
            recipient_address=norm_email,
            subject=subject,
            body=plain_body,
            metadata={"html_body": html_body},
        )

        self.db.log_legal_audit(
            event_type="email_verification_requested",
            entity_type="user_channel",
            entity_id=f"{user_id}:email",
            workspace_id=workspace_id,
            actor_id=user_id,
            verification_status=send_res.get("status"),
            details={
                "masked_email": mask_email(norm_email),
                "provider": send_res.get("provider"),
                "status": send_res.get("status"),
                "error_code": send_res.get("error_code"),
            },
        )

        if send_res.get("status") not in ("smtp_accepted", "sent"):
            # Remove unused OTP on send failure so user can retry promptly
            latest_otp = self.db.get_latest_sms_otp(otp_key, user_id)
            if latest_otp:
                self.db.delete_sms_otp(latest_otp["id"])
            return {
                "status": send_res.get("status", "failed"),
                "masked_email": mask_email(norm_email),
                "provider": send_res.get("provider"),
                "error": send_res.get("error") or "Failed to send verification email.",
            }

        out: dict[str, Any] = {
            "status": send_res.get("status", "sent"),
            "masked_email": mask_email(norm_email),
            "provider": send_res.get("provider"),
            "provider_message_id": send_res.get("provider_message_id"),
            "expires_in_seconds": 600,
            "note": send_res.get("note") or "Verification email accepted by email provider. Check your inbox (and spam folder).",
        }
        if adapter.use_mock:
            out["dev_code"] = code
        return out

    def verify_email_code(
        self,
        user_id: str,
        email: str,
        code: str,
        workspace_id: str | None = None,
    ) -> bool:
        """Verifies the 6-digit email verification code and activates the email channel."""
        norm_email = normalize_email(email)
        otp_key = f"email:{norm_email}"
        latest = self.db.get_latest_sms_otp(otp_key, user_id)
        if not latest:
            return False

        now_dt = datetime.now(timezone.utc)
        expires_dt = datetime.fromisoformat(latest["expires_at"])
        if expires_dt.tzinfo is None:
            expires_dt = expires_dt.replace(tzinfo=timezone.utc)
        if now_dt > expires_dt:
            self.db.delete_sms_otp(latest["id"])
            raise ValueError("Verification code has expired. Please request a new code.")

        attempts = self.db.increment_sms_otp_attempts(latest["id"])
        if attempts > 5:
            self.db.delete_sms_otp(latest["id"])
            raise ValueError("Too many invalid attempts. This verification code has been invalidated.")

        expected_hash = latest["code_hash"]
        submitted_hash = hash_otp_code((code or "").strip())

        if hmac.compare_digest(submitted_hash, expected_hash):
            self.db.delete_sms_otp(latest["id"])
            masked = mask_email(norm_email)
            self.db.set_user_channel(user_id, "email", norm_email, display_address=masked)
            self.db.verify_user_channel(user_id, "email")
            self.db.log_legal_audit(
                event_type="email_recipient_verified",
                entity_type="user_channel",
                entity_id=f"{user_id}:email",
                workspace_id=workspace_id,
                actor_id=user_id,
                verification_status="verified",
                details={"masked_email": masked},
            )
            return True

        return False

    # -----------------------------------------------------------------------
    # Workspace Company Email Recipient Verification (Schema V14)
    # -----------------------------------------------------------------------

    def request_workspace_recipient_verification(
        self,
        workspace_id: str,
        recipient_id: str,
        actor_id: str,
        email_adapter: EmailChannelAdapter | None = None,
    ) -> dict[str, Any]:
        rec = self.db.get_workspace_email_recipient(workspace_id, recipient_id)
        if not rec:
            raise KeyError("Company email recipient not found in this workspace.")

        norm_email = normalize_email(rec["email"])
        otp_key = f"ws_recipient:{workspace_id}:{recipient_id}"

        latest = self.db.get_latest_sms_otp(otp_key, actor_id)
        if latest:
            created_dt = datetime.fromisoformat(latest["created_at"])
            if created_dt.tzinfo is None:
                created_dt = created_dt.replace(tzinfo=timezone.utc)
            if (datetime.now(timezone.utc) - created_dt).total_seconds() < 60:
                raise ValueError("Please wait 60 seconds before requesting another verification code.")

        adapter = email_adapter or EmailChannelAdapter()
        if not adapter.use_mock and not adapter.provider.is_configured():
            return {
                "status": "not_configured",
                "masked_email": mask_email(norm_email),
                "provider": adapter.provider.provider_name,
                "error": f"{adapter.provider.provider_name} is not configured on the server.",
            }

        code = f"{random.randint(100000, 999999)}"
        code_hash = hash_otp_code(code)
        expires_at = (datetime.now(timezone.utc) + timedelta(minutes=10)).isoformat(timespec="seconds")
        self.db.create_sms_otp(otp_key, actor_id, code_hash, expires_at)

        ws_row = self.db._fetchone("SELECT name FROM workspaces WHERE id = ?", (workspace_id,))
        company_name = ws_row["name"] if (ws_row and ws_row.get("name")) else "LexGOV Workspace"
        base_url = os.getenv("APP_BASE_URL", "http://localhost:3000").rstrip("/")
        subject = f"[LexGOV AI] Verify Company Alert Email — {company_name}"
        plain_body = (
            f"Company / Workspace: {company_name}\n"
            f"Contact Label: {rec.get('label', 'Company Contact')}\n\n"
            f"Your LexGOV AI email verification code is: {code}\n\n"
            f"This code expires in 10 minutes. Enter it on the Email Notification Settings page "
            f"to activate regulatory intelligence alerts for this address.\n"
            f"Settings link: {base_url}/settings/notifications\n\n"
            f"If you did not request this verification, you can safely ignore this email."
        )
        html_body = (
            f"<div style=\"font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Arial,sans-serif;max-width:560px;margin:0 auto;padding:24px;background:#FFFFFF;border:1px solid #E2E8F0;border-radius:12px;color:#0F172A;\">"
            f"<div style=\"font-size:18px;font-weight:700;margin-bottom:14px;\">LexGOV <span style=\"color:#0D6E6E;\">AI</span></div>"
            f"<p style=\"font-size:12px;color:#64748B;margin:0 0 8px;\">Company / Workspace: <strong style=\"color:#0F172A;\">{company_name}</strong></p>"
            f"<h2 style=\"font-size:17px;font-weight:700;margin:0 0 12px;\">Verify your regulatory alert email</h2>"
            f"<p style=\"font-size:14px;color:#334155;line-height:1.55;\">Use the 6-digit verification code below to confirm ownership of this email address and enable regulatory intelligence alerts.</p>"
            f"<div style=\"margin:20px 0;padding:16px;background:#E8F5F4;border:1px solid #B6DFDC;border-radius:8px;text-align:center;font-size:28px;font-weight:700;letter-spacing:0.25em;color:#0D6E6E;font-family:monospace;\">{code}</div>"
            f"<p style=\"font-size:12px;color:#64748B;margin:0;\">Expires in 10 minutes. <a href=\"{base_url}/settings/notifications\" style=\"color:#0D6E6E;\">Open Notification Settings</a></p>"
            f"</div>"
        )

        send_res = adapter.send(
            alert_id=f"ws_ver_{recipient_id[:8]}",
            recipient_address=norm_email,
            subject=subject,
            body=plain_body,
            metadata={"html_body": html_body, "idempotency_key": f"ws_ver:{workspace_id}:{recipient_id}:{code_hash[:12]}"},
        )
        res_status = send_res.get("status", "failed")
        self.db.log_legal_audit(
            event_type="workspace_recipient_verification_requested",
            entity_type="workspace_email_recipient",
            entity_id=recipient_id,
            workspace_id=workspace_id,
            actor_id=actor_id,
            verification_status=res_status,
            details={
                "masked_email": mask_email(norm_email),
                "provider": send_res.get("provider"),
                "provider_message_id": send_res.get("provider_message_id"),
                "error_code": send_res.get("error_code"),
            },
        )
        if res_status not in ("sent", "smtp_accepted"):
            latest_otp = self.db.get_latest_sms_otp(otp_key, actor_id)
            if latest_otp:
                self.db.delete_sms_otp(latest_otp["id"])
            return {
                "status": res_status,
                "masked_email": mask_email(norm_email),
                "provider": send_res.get("provider"),
                "error": send_res.get("error") or "Failed to send verification email.",
                "error_code": send_res.get("error_code"),
            }

        out: dict[str, Any] = {
            "status": res_status,
            "masked_email": mask_email(norm_email),
            "provider": send_res.get("provider"),
            "provider_message_id": send_res.get("provider_message_id"),
            "expires_in_seconds": 600,
            "note": send_res.get("note") or "Verification email accepted by provider. Check your inbox.",
        }
        if adapter.use_mock:
            out["dev_code"] = code
        return out

    def verify_workspace_recipient_code(
        self,
        workspace_id: str,
        recipient_id: str,
        code: str,
        actor_id: str,
    ) -> dict[str, Any] | None:
        rec = self.db.get_workspace_email_recipient(workspace_id, recipient_id)
        if not rec:
            raise KeyError("Company email recipient not found in this workspace.")

        otp_key = f"ws_recipient:{workspace_id}:{recipient_id}"
        latest = self.db.get_latest_sms_otp(otp_key, actor_id)
        if not latest:
            return None

        now_dt = datetime.now(timezone.utc)
        expires_dt = datetime.fromisoformat(latest["expires_at"])
        if expires_dt.tzinfo is None:
            expires_dt = expires_dt.replace(tzinfo=timezone.utc)
        if now_dt > expires_dt:
            self.db.delete_sms_otp(latest["id"])
            raise ValueError("Verification code has expired. Please request a new code.")

        attempts = self.db.increment_sms_otp_attempts(latest["id"])
        if attempts > 5:
            self.db.delete_sms_otp(latest["id"])
            raise ValueError("Too many invalid attempts. Please request a new code.")

        if hmac.compare_digest(hash_otp_code((code or "").strip()), latest["code_hash"]):
            self.db.delete_sms_otp(latest["id"])
            updated = self.db.mark_workspace_email_recipient_verified(workspace_id, recipient_id)
            self.db.log_legal_audit(
                event_type="workspace_recipient_verified",
                entity_type="workspace_email_recipient",
                entity_id=recipient_id,
                workspace_id=workspace_id,
                actor_id=actor_id,
                verification_status="verified",
                details={"masked_email": mask_email(rec["email"])},
            )
            return updated

        return None
