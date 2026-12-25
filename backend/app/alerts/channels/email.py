"""Email Channel Adapter & Extensible Provider Interface for LexGOV AI.

Primary provider: **Resend API** (``ResendEmailProvider``).
Alternative provider: **Gmail SMTP** (``GmailSmtpProvider``).
Designed behind the ``EmailProvider`` protocol so providers can be swapped
without rebuilding ``AlertRouter``.

Honesty & security guarantees:
- Never silently fakes success when unconfigured (returns ``not_configured``).
- Never reports API/SMTP acceptance as ``delivered``:
  - Resend API accept -> ``sent`` (upgraded to ``delivered`` only via Resend webhook).
  - Gmail SMTP accept -> ``smtp_accepted`` (inbox delivery not confirmed by SMTP alone).
- Strips CR/LF header injection attempts.
- Never leaks API keys, passwords, or raw tokens in responses, exceptions, or logs.
"""

from __future__ import annotations

import logging
import os
import re
import smtplib
import ssl
import uuid
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formataddr, formatdate, make_msgid, parseaddr
from typing import Any, Protocol, runtime_checkable

import httpx

logger = logging.getLogger("complianceos.alerts.email")

_EMAIL_ADDRESS_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
_RESEND_KEY_RE = re.compile(r"\bre_[A-Za-z0-9_]{8,}\b")


def sanitize_header_value(value: str | None) -> str:
    """Prevents email header injection by removing CR/LF characters."""
    if not value:
        return ""
    return value.replace("\r", " ").replace("\n", " ").strip()


def mask_email_address(email: str | None) -> str | None:
    """Masks an email address for safe UI/status display (e.g. a***t@gmail.com)."""
    if not email:
        return None
    _, addr = parseaddr(email.strip())
    target = addr or email.strip()
    if "@" not in target:
        return None
    user, domain = target.split("@", 1)
    if len(user) <= 2:
        masked_user = (user[0] if user else "") + "*"
    else:
        masked_user = user[0] + "*" * (len(user) - 2) + user[-1]
    return f"{masked_user}@{domain}"


def sanitize_smtp_error(exc: Exception | str, secrets: tuple[str, ...] = ()) -> str:
    """Removes API keys, credentials, App Passwords, and raw tokens from error strings."""
    msg = str(exc) if not isinstance(exc, str) else exc
    for secret in secrets:
        if secret:
            msg = msg.replace(secret, "[REDACTED]")
            compact = "".join(secret.split())
            if compact and compact != secret:
                msg = msg.replace(compact, "[REDACTED]")
    # Redact Resend API keys and 16-char Google App Password patterns
    msg = _RESEND_KEY_RE.sub("[REDACTED_RESEND_KEY]", msg)
    msg = re.sub(r"\b[a-zA-Z]{4}\s[a-zA-Z]{4}\s[a-zA-Z]{4}\s[a-zA-Z]{4}\b", "[REDACTED]", msg)
    return msg[:350]


sanitize_email_error = sanitize_smtp_error


@runtime_checkable
class EmailProvider(Protocol):
    """Extensible interface for outbound email providers."""

    provider_name: str

    def is_configured(self) -> bool:
        ...

    def masked_sender(self) -> str | None:
        ...

    def verify_connection(self) -> dict[str, Any]:
        ...

    def send(
        self,
        to_email: str,
        subject: str,
        text_body: str,
        html_body: str | None = None,
        message_id: str | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        ...


# ---------------------------------------------------------------------------
# Primary Provider: Resend API
# ---------------------------------------------------------------------------

class ResendEmailProvider:
    """Resend HTTP API provider using server-side ``RESEND_API_KEY``."""

    provider_name = "resend"

    def __init__(
        self,
        api_key: str | None = None,
        from_email: str | None = None,
        api_base: str | None = None,
        timeout: int = 12,
    ):
        self._api_key = (
            api_key if api_key is not None else (os.getenv("RESEND_API_KEY") or "")
        ).strip()
        self.from_email = sanitize_header_value(
            from_email
            if from_email is not None
            else (os.getenv("RESEND_FROM_EMAIL") or "LexGOV AI <onboarding@resend.dev>")
        )
        self.api_base = (api_base or os.getenv("RESEND_API_BASE") or "https://api.resend.com").rstrip("/")
        self.timeout = timeout

    @property
    def sender_address(self) -> str:
        _, addr = parseaddr(self.from_email)
        return (addr or self.from_email).strip().lower()

    @property
    def sender_domain(self) -> str:
        addr = self.sender_address
        return addr.split("@", 1)[1].lower() if "@" in addr else ""

    def _secrets(self) -> tuple[str, ...]:
        return (self._api_key,) if self._api_key else ()

    def is_configured(self) -> bool:
        return bool(self._api_key and self.sender_address)

    def masked_sender(self) -> str | None:
        if not self.sender_address:
            return None
        if self.sender_domain == "resend.dev":
            return self.from_email
        return mask_email_address(self.sender_address)

    def list_domains(self) -> tuple[bool, list[dict[str, Any]], str | None]:
        """Queries Resend GET /domains to verify API auth and sender domain status."""
        if not self._api_key:
            return False, [], "RESEND_API_KEY is not configured on the server."
        try:
            with httpx.Client(timeout=self.timeout) as client:
                resp = client.get(
                    f"{self.api_base}/domains",
                    headers={"Authorization": f"Bearer {self._api_key}"},
                )
            if resp.status_code in (401, 403):
                return False, [], "Resend API authentication failed. Verify RESEND_API_KEY."
            if resp.status_code >= 400:
                err_txt = sanitize_email_error(resp.text, self._secrets())
                return False, [], f"Resend API error ({resp.status_code}): {err_txt}"
            payload = resp.json()
            data = payload.get("data", []) if isinstance(payload, dict) else []
            return True, data if isinstance(data, list) else [], None
        except Exception as exc:
            err_txt = sanitize_email_error(exc, self._secrets())
            return False, [], f"Unable to reach Resend API: {err_txt}"

    def _evaluate_domain_state(self, domains: list[dict[str, Any]]) -> dict[str, Any]:
        verified_domains = [
            str(d.get("name", "")).lower()
            for d in domains
            if isinstance(d, dict) and str(d.get("status", "")).lower() == "verified"
        ]
        pending_domains = [
            {"name": d.get("name"), "status": d.get("status")}
            for d in domains
            if isinstance(d, dict) and str(d.get("status", "")).lower() != "verified"
        ]

        if self.sender_domain == "resend.dev":
            return {
                "domain_verified": False,
                "domain_status": "sandbox_only",
                "verified_domains": verified_domains,
                "pending_domains": pending_domains,
                "warning": (
                    "Using Resend sandbox sender (onboarding@resend.dev). "
                    "Resend only allows sending to the Resend account owner's email until a custom domain is verified."
                ),
            }
        if self.sender_domain in verified_domains:
            return {
                "domain_verified": True,
                "domain_status": "verified",
                "verified_domains": verified_domains,
                "pending_domains": pending_domains,
                "warning": None,
            }
        return {
            "domain_verified": False,
            "domain_status": "unverified_domain",
            "verified_domains": verified_domains,
            "pending_domains": pending_domains,
            "warning": (
                f"Sender domain '{self.sender_domain}' is not verified in Resend. "
                "Add and verify DNS records in Resend before sending production alerts."
            ),
        }

    def get_config_status(self) -> dict[str, Any]:
        if not self.is_configured():
            return {
                "status": "not_configured",
                "provider": self.provider_name,
                "api_authenticated": False,
                "sender_identity": None,
                "sender_masked": None,
                "sender_domain": None,
                "domain_verified": False,
                "domain_status": "not_configured",
                "verified_domains": [],
                "auth_method": "resend_api_key",
                "warning": None,
                "error": "RESEND_API_KEY is not configured on the server.",
            }
        is_sandbox = self.sender_domain == "resend.dev"
        return {
            "status": "configured",
            "provider": self.provider_name,
            "api_authenticated": None,
            "sender_identity": self.from_email,
            "sender_masked": self.masked_sender(),
            "sender_domain": self.sender_domain,
            "domain_verified": not is_sandbox,
            "domain_status": "sandbox_only" if is_sandbox else "pending_check",
            "verified_domains": [],
            "auth_method": "resend_api_key",
            "warning": (
                "Using Resend sandbox sender (onboarding@resend.dev). Click Check Connection to inspect verified domains."
                if is_sandbox
                else None
            ),
            "error": None,
        }

    def verify_connection(self) -> dict[str, Any]:
        if not self.is_configured():
            return self.get_config_status()

        auth_ok, domains, err = self.list_domains()
        if not auth_ok:
            return {
                "status": "connection_error",
                "provider": self.provider_name,
                "api_authenticated": False,
                "connection_verified": False,
                "sender_identity": self.from_email,
                "sender_masked": self.masked_sender(),
                "sender_domain": self.sender_domain,
                "domain_verified": False,
                "domain_status": "error",
                "verified_domains": [],
                "auth_method": "resend_api_key",
                "warning": None,
                "error": err,
            }

        dom_info = self._evaluate_domain_state(domains)
        return {
            "status": "configured",
            "provider": self.provider_name,
            "api_authenticated": True,
            "connection_verified": True,
            "sender_identity": self.from_email,
            "sender_masked": self.masked_sender(),
            "sender_domain": self.sender_domain,
            "auth_method": "resend_api_key",
            "error": None,
            **dom_info,
        }

    def send(
        self,
        to_email: str,
        subject: str,
        text_body: str,
        html_body: str | None = None,
        message_id: str | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        if not self.is_configured():
            return {
                "status": "not_configured",
                "provider": self.provider_name,
                "provider_message_id": None,
                "delivery_stage": "NOT_CONFIGURED",
                "cost_estimate": 0.0,
                "segments": 1,
                "error": "Resend API key is not configured on the server.",
                "error_code": "RESEND_NOT_CONFIGURED",
                "retryable": False,
            }

        clean_to = sanitize_header_value(to_email).lower()
        clean_subject = sanitize_header_value(subject)
        if not _EMAIL_ADDRESS_RE.match(clean_to):
            return {
                "status": "failed",
                "provider": self.provider_name,
                "provider_message_id": None,
                "delivery_stage": "FAILED",
                "cost_estimate": 0.0,
                "segments": 1,
                "error": "Invalid recipient email address.",
                "error_code": "INVALID_RECIPIENT",
                "retryable": False,
            }

        headers: dict[str, str] = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }
        if idempotency_key:
            headers["Idempotency-Key"] = sanitize_header_value(idempotency_key)[:250]

        payload: dict[str, Any] = {
            "from": self.from_email,
            "to": [clean_to],
            "subject": clean_subject,
            "text": text_body,
        }
        if html_body:
            payload["html"] = html_body

        try:
            with httpx.Client(timeout=self.timeout) as client:
                resp = client.post(
                    f"{self.api_base}/emails",
                    headers=headers,
                    json=payload,
                )

            if resp.status_code in (200, 201):
                data = resp.json() if resp.content else {}
                resend_id = data.get("id") if isinstance(data, dict) else None
                return {
                    "status": "sent",
                    "provider": self.provider_name,
                    "provider_message_id": resend_id or message_id,
                    "delivery_stage": "SENT",
                    "http_status": resp.status_code,
                    "cost_estimate": 0.0,
                    "segments": 1,
                    "error": None,
                    "error_code": None,
                    "retryable": False,
                    "note": "Accepted by Resend API (status: SENT). Confirmed inbox delivery is updated asynchronously via Resend webhook.",
                }

            # Parse structured error body cleanly
            err_msg = ""
            err_name = ""
            try:
                err_json = resp.json()
                if isinstance(err_json, dict):
                    err_msg = str(err_json.get("message") or err_json.get("error") or "")
                    err_name = str(err_json.get("name") or "")
            except Exception:
                err_msg = resp.text[:300]

            sanitized_msg = sanitize_email_error(err_msg or f"HTTP {resp.status_code}", self._secrets())

            if resp.status_code == 401:
                return {
                    "status": "failed",
                    "provider": self.provider_name,
                    "provider_message_id": None,
                    "delivery_stage": "FAILED",
                    "http_status": 401,
                    "cost_estimate": 0.0,
                    "segments": 1,
                    "error": "Resend API authentication failed. Verify RESEND_API_KEY.",
                    "error_code": "RESEND_AUTH_FAILED",
                    "retryable": False,
                }

            if resp.status_code in (403, 422):
                low = sanitized_msg.lower()
                is_domain_err = any(
                    tok in low for tok in ("verify a domain", "domain is not verified", "only send testing emails", "validation_error")
                ) or err_name == "validation_error"
                return {
                    "status": "failed",
                    "provider": self.provider_name,
                    "provider_message_id": None,
                    "delivery_stage": "FAILED",
                    "http_status": resp.status_code,
                    "cost_estimate": 0.0,
                    "segments": 1,
                    "error": sanitized_msg,
                    "error_code": "RESEND_DOMAIN_UNVERIFIED" if is_domain_err else f"RESEND_{resp.status_code}",
                    "retryable": False,
                }

            if resp.status_code == 429 or resp.status_code >= 500:
                return {
                    "status": "failed",
                    "provider": self.provider_name,
                    "provider_message_id": None,
                    "delivery_stage": "FAILED",
                    "http_status": resp.status_code,
                    "cost_estimate": 0.0,
                    "segments": 1,
                    "error": sanitized_msg,
                    "error_code": f"RESEND_{resp.status_code}",
                    "retryable": True,
                }

            return {
                "status": "failed",
                "provider": self.provider_name,
                "provider_message_id": None,
                "delivery_stage": "FAILED",
                "http_status": resp.status_code,
                "cost_estimate": 0.0,
                "segments": 1,
                "error": sanitized_msg,
                "error_code": f"RESEND_{resp.status_code}",
                "retryable": False,
            }

        except (httpx.TimeoutException, httpx.RequestError) as exc:
            sanitized = sanitize_email_error(exc, self._secrets())
            logger.error("Transient Resend API error for %s: %s", mask_email_address(clean_to), sanitized)
            return {
                "status": "failed",
                "provider": self.provider_name,
                "provider_message_id": None,
                "delivery_stage": "FAILED",
                "cost_estimate": 0.0,
                "segments": 1,
                "error": f"Transient Resend network error: {sanitized}",
                "error_code": "RESEND_TRANSIENT_ERROR",
                "retryable": True,
            }

        except Exception as exc:
            sanitized = sanitize_email_error(exc, self._secrets())
            logger.error("Unexpected Resend error for %s: %s", mask_email_address(clean_to), sanitized)
            return {
                "status": "failed",
                "provider": self.provider_name,
                "provider_message_id": None,
                "delivery_stage": "FAILED",
                "cost_estimate": 0.0,
                "segments": 1,
                "error": f"Resend error: {sanitized}",
                "error_code": "RESEND_ERROR",
                "retryable": False,
            }


# ---------------------------------------------------------------------------
# Alternative Provider: Gmail SMTP (App Password)
# ---------------------------------------------------------------------------

class GmailSmtpProvider:
    """Gmail SMTP provider using a server-side Google App Password."""

    provider_name = "gmail_smtp"

    def __init__(
        self,
        smtp_user: str | None = None,
        app_password: str | None = None,
        smtp_host: str | None = None,
        smtp_port: int | None = None,
        from_name: str | None = None,
        timeout: int = 12,
    ):
        self.smtp_user = sanitize_header_value(
            smtp_user
            if smtp_user is not None
            else (os.getenv("GMAIL_SMTP_USER") or os.getenv("SMTP_USER") or "")
        )
        raw_pass = (
            app_password
            if app_password is not None
            else (os.getenv("GMAIL_APP_PASSWORD") or os.getenv("SMTP_PASSWORD") or "")
        )
        self._app_password = "".join(raw_pass.split())
        self.smtp_host = (
            smtp_host
            if smtp_host is not None
            else (os.getenv("GMAIL_SMTP_HOST") or os.getenv("SMTP_HOST") or "smtp.gmail.com")
        ).strip()
        port_raw = smtp_port if smtp_port is not None else (os.getenv("GMAIL_SMTP_PORT") or os.getenv("SMTP_PORT") or "587")
        try:
            self.smtp_port = int(port_raw)
        except (TypeError, ValueError):
            self.smtp_port = 587
        self.from_name = sanitize_header_value(
            from_name or os.getenv("GMAIL_FROM_NAME") or "LexGOV AI Compliance"
        )
        self.timeout = timeout

    def _secrets(self) -> tuple[str, ...]:
        items = [self._app_password]
        if self.smtp_user:
            items.append(self.smtp_user)
        return tuple(s for s in items if s)

    def is_configured(self) -> bool:
        return bool(self.smtp_user and self._app_password and self.smtp_host)

    def masked_sender(self) -> str | None:
        return mask_email_address(self.smtp_user) if self.smtp_user else None

    def get_config_status(self) -> dict[str, Any]:
        if not self.is_configured():
            return {
                "status": "not_configured",
                "provider": self.provider_name,
                "api_authenticated": False,
                "sender_identity": None,
                "sender_masked": self.masked_sender(),
                "sender_domain": None,
                "domain_verified": False,
                "domain_status": "not_configured",
                "smtp_host": self.smtp_host,
                "smtp_port": self.smtp_port,
                "auth_method": "gmail_app_password",
                "warning": None,
                "error": "GMAIL_SMTP_USER and GMAIL_APP_PASSWORD are not configured on the server.",
            }
        return {
            "status": "configured",
            "provider": self.provider_name,
            "api_authenticated": None,
            "sender_identity": self.masked_sender(),
            "sender_masked": self.masked_sender(),
            "sender_domain": self.smtp_user.split("@", 1)[1] if "@" in self.smtp_user else None,
            "domain_verified": True,
            "domain_status": "verified",
            "smtp_host": self.smtp_host,
            "smtp_port": self.smtp_port,
            "auth_method": "gmail_app_password",
            "warning": None,
            "error": None,
        }

    def verify_connection(self) -> dict[str, Any]:
        if not self.is_configured():
            return self.get_config_status()
        try:
            context = ssl.create_default_context()
            with smtplib.SMTP(self.smtp_host, self.smtp_port, timeout=self.timeout) as server:
                server.ehlo()
                server.starttls(context=context)
                server.ehlo()
                server.login(self.smtp_user, self._app_password)
                server.noop()
            return {
                **self.get_config_status(),
                "api_authenticated": True,
                "connection_verified": True,
            }
        except smtplib.SMTPAuthenticationError as exc:
            sanitized = sanitize_smtp_error(exc, self._secrets())
            logger.warning("Gmail SMTP authentication failed: %s", sanitized)
            return {
                **self.get_config_status(),
                "status": "connection_error",
                "api_authenticated": False,
                "connection_verified": False,
                "error": "Gmail SMTP authentication failed. Verify 2-Step Verification and your 16-character App Password.",
            }
        except Exception as exc:
            sanitized = sanitize_smtp_error(exc, self._secrets())
            logger.warning("Gmail SMTP connection check failed: %s", sanitized)
            return {
                **self.get_config_status(),
                "status": "connection_error",
                "api_authenticated": False,
                "connection_verified": False,
                "error": f"SMTP connection error: {sanitized}",
            }

    def send(
        self,
        to_email: str,
        subject: str,
        text_body: str,
        html_body: str | None = None,
        message_id: str | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        if not self.is_configured():
            return {
                "status": "not_configured",
                "provider": self.provider_name,
                "provider_message_id": None,
                "smtp_response": None,
                "cost_estimate": 0.0,
                "segments": 1,
                "error": "Gmail SMTP is not configured on the server.",
                "error_code": "GMAIL_NOT_CONFIGURED",
                "retryable": False,
            }

        clean_to = sanitize_header_value(to_email)
        clean_subject = sanitize_header_value(subject)
        domain = self.smtp_user.split("@", 1)[1] if "@" in self.smtp_user else "lexgov.ai"
        rfc_msg_id = message_id or make_msgid(domain=domain)

        msg = MIMEMultipart("alternative")
        msg["Subject"] = clean_subject
        msg["From"] = formataddr((self.from_name, self.smtp_user))
        msg["To"] = clean_to
        msg["Date"] = formatdate(localtime=False)
        msg["Message-ID"] = rfc_msg_id
        msg.attach(MIMEText(text_body, "plain", "utf-8"))
        if html_body:
            msg.attach(MIMEText(html_body, "html", "utf-8"))

        try:
            context = ssl.create_default_context()
            with smtplib.SMTP(self.smtp_host, self.smtp_port, timeout=self.timeout) as server:
                server.ehlo()
                server.starttls(context=context)
                server.ehlo()
                server.login(self.smtp_user, self._app_password)
                refused = server.sendmail(self.smtp_user, [clean_to], msg.as_string())

            if refused:
                sanitized = sanitize_smtp_error(f"Recipient refused: {list(refused.keys())}", self._secrets())
                return {
                    "status": "failed",
                    "provider": self.provider_name,
                    "provider_message_id": rfc_msg_id,
                    "smtp_response": sanitized,
                    "cost_estimate": 0.0,
                    "segments": 1,
                    "error": sanitized,
                    "error_code": "SMTP_RECIPIENT_REFUSED",
                    "retryable": False,
                }

            return {
                "status": "smtp_accepted",
                "provider": self.provider_name,
                "provider_message_id": rfc_msg_id,
                "smtp_response": "250 Accepted by Gmail SMTP (inbox delivery not confirmed by SMTP acceptance alone)",
                "cost_estimate": 0.0,
                "segments": 1,
                "error": None,
                "error_code": None,
                "retryable": False,
            }
        except (smtplib.SMTPServerDisconnected, smtplib.SMTPConnectError, smtplib.SMTPHeloError, TimeoutError, OSError) as exc:
            sanitized = sanitize_smtp_error(exc, self._secrets())
            return {
                "status": "failed",
                "provider": self.provider_name,
                "provider_message_id": None,
                "smtp_response": sanitized,
                "cost_estimate": 0.0,
                "segments": 1,
                "error": f"Transient SMTP error: {sanitized}",
                "error_code": "SMTP_TRANSIENT_ERROR",
                "retryable": True,
            }
        except smtplib.SMTPAuthenticationError as exc:
            sanitized = sanitize_smtp_error(exc, self._secrets())
            return {
                "status": "failed",
                "provider": self.provider_name,
                "provider_message_id": None,
                "smtp_response": sanitized,
                "cost_estimate": 0.0,
                "segments": 1,
                "error": "Gmail SMTP authentication failed. Check server App Password configuration.",
                "error_code": "SMTP_AUTH_FAILED",
                "retryable": False,
            }
        except smtplib.SMTPResponseException as exc:
            code = int(getattr(exc, "smtp_code", 0) or 0)
            sanitized = sanitize_smtp_error(exc, self._secrets())
            return {
                "status": "failed",
                "provider": self.provider_name,
                "provider_message_id": None,
                "smtp_response": sanitized,
                "cost_estimate": 0.0,
                "segments": 1,
                "error": f"SMTP error ({code}): {sanitized}",
                "error_code": f"SMTP_{code}",
                "retryable": 400 <= code < 500,
            }
        except Exception as exc:
            sanitized = sanitize_smtp_error(exc, self._secrets())
            return {
                "status": "failed",
                "provider": self.provider_name,
                "provider_message_id": None,
                "smtp_response": sanitized,
                "cost_estimate": 0.0,
                "segments": 1,
                "error": f"Email send error: {sanitized}",
                "error_code": "SMTP_ERROR",
                "retryable": False,
            }


# ---------------------------------------------------------------------------
# Channel Adapter Wrapper
# ---------------------------------------------------------------------------

def select_default_email_provider() -> EmailProvider:
    """Selects Resend API when configured or requested, otherwise Gmail SMTP."""
    explicit = (os.getenv("EMAIL_PROVIDER") or "").strip().lower()
    if explicit == "gmail_smtp":
        return GmailSmtpProvider()
    if explicit == "resend" or (os.getenv("RESEND_API_KEY") or "").strip():
        return ResendEmailProvider()
    return GmailSmtpProvider()


class EmailChannelAdapter:
    """Alert Center adapter wrapping an extensible ``EmailProvider``.

    Never silently falls back to mock mode when unconfigured.
    Pass ``use_mock=True`` explicitly only inside offline automated tests.
    """

    def __init__(
        self,
        provider: EmailProvider | None = None,
        smtp_host: str | None = None,
        smtp_port: int | None = None,
        smtp_user: str | None = None,
        smtp_pass: str | None = None,
        from_email: str | None = None,
        use_mock: bool = False,
    ):
        self.use_mock = use_mock
        if provider is not None:
            self.provider = provider
        elif any(v is not None for v in (smtp_host, smtp_port, smtp_user, smtp_pass, from_email)):
            self.provider = GmailSmtpProvider(
                smtp_user=smtp_user or from_email,
                app_password=smtp_pass,
                smtp_host=smtp_host,
                smtp_port=smtp_port,
            )
        else:
            self.provider = select_default_email_provider()
        self.sent_messages: list[dict[str, Any]] = []

    def get_status(self, probe: bool = False) -> dict[str, Any]:
        if self.use_mock:
            return {
                "status": "configured",
                "provider": "mock_email",
                "api_authenticated": True,
                "sender_identity": "LexGOV Mock <mock@lexgov.local>",
                "sender_masked": "m**k@lexgov.local",
                "sender_domain": "lexgov.local",
                "domain_verified": True,
                "domain_status": "verified",
                "verified_domains": ["lexgov.local"],
                "auth_method": "mock",
                "warning": None,
                "error": None,
            }
        if probe:
            return self.provider.verify_connection()
        if hasattr(self.provider, "get_config_status"):
            return self.provider.get_config_status()  # type: ignore[attr-defined]
        if not self.provider.is_configured():
            return {
                "status": "not_configured",
                "provider": self.provider.provider_name,
                "sender_masked": self.provider.masked_sender(),
                "domain_verified": False,
                "domain_status": "not_configured",
                "error": "Email provider is not configured on the server.",
            }
        return {
            "status": "configured",
            "provider": self.provider.provider_name,
            "sender_masked": self.provider.masked_sender(),
            "domain_verified": True,
            "domain_status": "verified",
            "error": None,
        }

    def send(
        self,
        alert_id: str,
        recipient_address: str,
        subject: str,
        body: str,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        meta = metadata or {}
        html_body = meta.get("html_body")
        idempotency_key = meta.get("idempotency_key")
        msg_id = meta.get("message_id") or f"<lexgov-{alert_id[:12]}-{uuid.uuid4().hex[:10]}@lexgov.ai>"

        if self.use_mock:
            logger.info("[MOCK EMAIL] Alert %s to %s | Subject: %s", alert_id, mask_email_address(recipient_address), subject)
            record = {
                "id": msg_id,
                "alert_id": alert_id,
                "to": recipient_address,
                "subject": subject,
                "body": body,
                "html_body": html_body,
            }
            self.sent_messages.append(record)
            return {
                "status": "sent",
                "provider": "mock_email",
                "provider_message_id": msg_id,
                "delivery_stage": "SENT",
                "cost_estimate": 0.0,
                "segments": 1,
                "error": None,
                "error_code": None,
                "retryable": False,
            }

        if not self.provider.is_configured():
            return {
                "status": "not_configured",
                "provider": self.provider.provider_name,
                "provider_message_id": None,
                "delivery_stage": "NOT_CONFIGURED",
                "cost_estimate": 0.0,
                "segments": 1,
                "error": f"{self.provider.provider_name} is not configured on the server.",
                "error_code": "EMAIL_NOT_CONFIGURED",
                "retryable": False,
            }

        return self.provider.send(
            to_email=recipient_address,
            subject=subject,
            text_body=body,
            html_body=html_body,
            message_id=msg_id,
            idempotency_key=idempotency_key,
        )

    def parse_delivery_webhook(self, payload: dict[str, Any], headers: dict[str, str]) -> dict[str, Any]:
        """Normalizes Resend and generic email webhook delivery events."""
        event_type = str(payload.get("type") or payload.get("event") or payload.get("eventType") or "").lower()
        data = payload.get("data") if isinstance(payload.get("data"), dict) else payload
        msg_id = (
            data.get("email_id")
            or data.get("id")
            or payload.get("message_id")
            or (payload.get("mail") or {}).get("messageId")
        )
        mapping = {
            "email.sent": "sent",
            "sent": "sent",
            "email.delivered": "delivered",
            "delivered": "delivered",
            "email.bounced": "bounced",
            "bounce": "bounced",
            "permanentfailure": "bounced",
            "email.complained": "complained",
            "complained": "complained",
            "email.delivery_delayed": "sending",
            "blocked": "failed",
        }
        norm_status = mapping.get(event_type, "sent")
        err = None
        if norm_status in ("bounced", "complained", "failed"):
            bounce_info = data.get("bounce") if isinstance(data.get("bounce"), dict) else {}
            err = bounce_info.get("message") or data.get("reason") or f"Webhook event: {event_type}"
            err = sanitize_email_error(str(err))
        return {
            "status": norm_status,
            "provider_message_id": msg_id,
            "event_type": event_type,
            "error": err,
        }

    def health_check(self) -> dict[str, Any]:
        st = self.get_status(probe=not self.use_mock)
        return {
            "status": "healthy" if st["status"] == "configured" else st["status"],
            "channel": "email",
            "provider": st.get("provider"),
            "domain_status": st.get("domain_status"),
            "error": st.get("error"),
        }

    def estimate_cost(self, text: str, recipient_address: str) -> dict[str, Any]:
        return {"cost_estimate": 0.0, "segments": 1, "currency": "USD"}
