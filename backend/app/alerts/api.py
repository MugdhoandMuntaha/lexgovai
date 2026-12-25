"""API Endpoints for LexGOV AI Alert Center.

Provides workspace-scoped endpoints for alert inbox, acknowledgment, preference matrix,
phone OTP verification, compliance owner assignments, workspace settings, live SMS segment
calculation, test sends, delivery stats, and external webhook receivers.
"""

from __future__ import annotations

import hmac
import logging
from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Header, Query, Request, Response, status
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field

from ..services import Services
from .events import AlertSeverity, EVENT_CATALOG, render_event_template
from .router import AlertRouter, GMAIL_ONLY_MODE
from .verification import VerificationService, mask_email, normalize_email
from .channels.email import EmailChannelAdapter
from .channels.sms import count_sms_segments, mask_phone_number, normalize_bd_phone
from .short_links import ShortLinkService

logger = logging.getLogger("complianceos.alerts.api")


# ---------------------------------------------------------------------------
# Pydantic Request & Response Schemas
# ---------------------------------------------------------------------------

class AckAlertRequest(BaseModel):
    acked_via: str = Field(default="in_app", description="'in_app', 'email', 'sms', or 'whatsapp'")


class SetPreferenceItem(BaseModel):
    event_type: str
    channel: str
    enabled: bool


class BatchPreferencesRequest(BaseModel):
    preferences: list[SetPreferenceItem]


class OtpRequest(BaseModel):
    phone_number: str


class OtpVerifyRequest(BaseModel):
    phone_number: str
    code: str


class WhatsAppOptInRequest(BaseModel):
    phone_number: str


class SmsPreviewRequest(BaseModel):
    text: str


class ComplianceOwnerRequest(BaseModel):
    domain_tag: str
    primary_user_id: str
    backup_user_id: str | None = None


class WorkspaceAlertSettingsUpdate(BaseModel):
    quiet_hours_start: str | None = None
    quiet_hours_end: str | None = None
    timezone: str | None = None
    weekend_days: list[int] | None = None
    escalation_critical_hours: int | None = None
    escalation_high_hours: int | None = None
    monthly_sms_cap: int | None = None
    monthly_whatsapp_cap: int | None = None
    digest_hour_bst: int | None = None


class TestSendRequest(BaseModel):
    channel: str
    recipient_address: str
    subject: str
    body: str


class EmailVerifyRequestBody(BaseModel):
    email: str | None = None


class EmailVerifyConfirmBody(BaseModel):
    email: str
    code: str


class TestEmailRequest(BaseModel):
    recipient_email: str | None = None
    recipient_id: str | None = None
    severity: str = Field(default="high")


class WorkspaceRecipientCreateRequest(BaseModel):
    email: str
    label: str = Field(default="Company Contact")
    recipient_type: str = Field(default="additional")  # company | primary | additional
    categories: list[str] = Field(
        default_factory=lambda: ["regulatory_updates", "sop_gaps", "deadlines", "critical_findings"]
    )
    frequency: str = Field(default="immediate")  # immediate | daily_digest | weekly_digest
    critical_immediate: bool = True


class WorkspaceRecipientUpdateRequest(BaseModel):
    email: str | None = None
    label: str | None = None
    recipient_type: str | None = None
    categories: list[str] | None = None
    frequency: str | None = None
    critical_immediate: bool | None = None
    opted_out: bool | None = None


class WorkspaceRecipientVerifyConfirmRequest(BaseModel):
    code: str


class RegulatoryDispatchRequest(BaseModel):
    provision_id: str | None = None
    source_id: str | None = None
    trigger_event: str = Field(default="regulatory_update")
    change_summary: str | None = None
    version_hash: str | None = None


# ---------------------------------------------------------------------------
# Protected Alerts Router
# ---------------------------------------------------------------------------

def create_alerts_router(
    svc: Services,
    get_current_user_dep: Any,
    get_current_workspace_dep: Any,
) -> APIRouter:
    router = APIRouter(prefix="/api/alerts", tags=["alerts"])
    verification_svc = VerificationService(svc.db)
    alert_router = AlertRouter(db=svc.db)

    def require_admin(workspace: dict[str, Any]) -> None:
        if workspace.get("role") not in ("owner", "admin"):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Administrative permissions required to manage workspace alert routing.",
            )

    @router.get("")
    def list_alerts(
        workspace: dict[str, Any] = Depends(get_current_workspace_dep),
        user: dict[str, Any] = Depends(get_current_user_dep),
        status_filter: str | None = Query(None, alias="status"),
        severity_filter: str | None = Query(None, alias="severity"),
        limit: int = Query(50, ge=1, le=100),
        offset: int = Query(0, ge=0),
    ):
        """Lists alerts for the current workspace. Viewers only see their own alerts."""
        recipient_filter = user["id"] if workspace.get("role") == "viewer" else None
        alerts = svc.db.list_alerts(
            workspace_id=workspace["id"],
            recipient_user_id=recipient_filter,
            status=status_filter,
            severity=severity_filter,
            limit=limit,
            offset=offset,
        )
        return {"alerts": alerts, "count": len(alerts)}

    @router.post("/{alert_id}/ack")
    def acknowledge_alert(
        alert_id: str,
        body: AckAlertRequest,
        workspace: dict[str, Any] = Depends(get_current_workspace_dep),
        user: dict[str, Any] = Depends(get_current_user_dep),
    ):
        """Acknowledges a high/critical compliance alert."""
        alert = svc.db.get_alert(alert_id)
        if not alert or alert["workspace_id"] != workspace["id"]:
            raise HTTPException(status_code=404, detail="Alert not found.")

        updated = svc.db.acknowledge_alert(alert_id, user["id"], acked_via=body.acked_via)
        return {"status": "ok", "alert": updated}

    @router.get("/{alert_id}/deliveries")
    def get_alert_deliveries(
        alert_id: str,
        workspace: dict[str, Any] = Depends(get_current_workspace_dep),
        user: dict[str, Any] = Depends(get_current_user_dep),
    ):
        """Gets full delivery attempt audit logs for an alert."""
        alert = svc.db.get_alert(alert_id)
        if not alert or alert["workspace_id"] != workspace["id"]:
            raise HTTPException(status_code=404, detail="Alert not found.")
        deliveries = svc.db.get_alert_deliveries(alert_id)
        return {"deliveries": deliveries}

    @router.get("/preferences")
    def get_user_preferences(
        user: dict[str, Any] = Depends(get_current_user_dep),
    ):
        """Returns the user's event-type x channel preference toggles."""
        prefs = svc.db.get_alert_preferences(user["id"])
        # Format as dictionary mapping: {event_type: {channel: bool}}
        matrix: dict[str, dict[str, bool]] = {}
        for r in prefs:
            ev = r["event_type"]
            if ev not in matrix:
                matrix[ev] = {}
            matrix[ev][r["channel"]] = bool(r["enabled"])
        return {"preferences": matrix, "catalog": list(EVENT_CATALOG.keys())}

    @router.put("/preferences")
    def update_user_preferences(
        body: BatchPreferencesRequest,
        user: dict[str, Any] = Depends(get_current_user_dep),
    ):
        """Batch saves the user's notification preference matrix."""
        tuples = [(p.event_type, p.channel, p.enabled) for p in body.preferences]
        svc.db.batch_set_alert_preferences(user["id"], tuples)
        return {"status": "ok"}

    @router.get("/channels")
    def get_user_channels(
        user: dict[str, Any] = Depends(get_current_user_dep),
    ):
        """Returns the user's configured notification addresses with privacy masking and honest statuses."""
        channels = svc.db.get_user_channels(user["id"])
        email_record = next((c for c in channels if c["channel"] == "email"), None)
        email_addr = email_record["address"] if email_record else user.get("email", "")
        email_adapter = EmailChannelAdapter()
        smtp_status = email_adapter.get_status(probe=False)

        return {
            "email": {
                "address": mask_email(email_addr) if email_addr else "",
                "raw_hint": email_addr if not email_record else email_record.get("display_address", mask_email(email_addr)),
                "verified": bool(email_record.get("verified_at")) if email_record else False,
                "opted_out": bool(email_record.get("opted_out_at")) if email_record else False,
                "smtp_status": smtp_status["status"],
                "sender_masked": smtp_status.get("sender_masked"),
                "provider": smtp_status.get("provider", "gmail_smtp"),
            },
            "sms": {
                "status": "coming_soon" if GMAIL_ONLY_MODE else "available",
                "available": not GMAIL_ONLY_MODE,
                **(next((
                    {
                        "address": c["display_address"],
                        "verified": bool(c["verified_at"]),
                        "opted_out": bool(c["opted_out_at"]),
                        "locale": c.get("locale", "en"),
                    }
                    for c in channels if c["channel"] == "sms"
                ), {"address": None, "verified": False, "opted_out": False, "locale": "en"})),
            },
            "whatsapp": {
                "status": "coming_soon" if GMAIL_ONLY_MODE else "available",
                "available": not GMAIL_ONLY_MODE,
                **(next((
                    {
                        "address": c["display_address"],
                        "verified": bool(c["verified_at"]),
                        "opted_in": bool(c["whatsapp_opt_in_at"]),
                        "opted_out": bool(c["opted_out_at"]),
                    }
                    for c in channels if c["channel"] == "whatsapp"
                ), {"address": None, "verified": False, "opted_in": False, "opted_out": False})),
            },
        }

    @router.get("/email/status")
    def get_email_notification_status(
        probe: bool = Query(False),
        workspace: dict[str, Any] = Depends(get_current_workspace_dep),
        user: dict[str, Any] = Depends(get_current_user_dep),
    ):
        """Returns Gmail SMTP configuration/connection status without exposing any secrets."""
        adapter = EmailChannelAdapter()
        st = adapter.get_status(probe=probe)
        if probe:
            svc.db.log_legal_audit(
                event_type="gmail_connection_checked",
                entity_type="notification_provider",
                entity_id="gmail_smtp",
                workspace_id=workspace["id"],
                actor_id=user["id"],
                verification_status=st.get("status"),
                details={
                    "provider": st.get("provider"),
                    "status": st.get("status"),
                    "sender_masked": st.get("sender_masked"),
                    "error": st.get("error"),
                },
            )
        stats = svc.db.get_delivery_stats(workspace["id"]).get("email", {})
        return {
            **st,
            "delivery_summary": {
                "queued": stats.get("queued", 0),
                "sending": stats.get("sending", 0),
                "sent": stats.get("sent", 0),
                "smtp_accepted": stats.get("smtp_accepted", 0),
                "delivered": stats.get("delivered", 0),
                "failed": stats.get("failed", 0),
                "bounced": stats.get("bounced", 0),
                "complained": stats.get("complained", 0),
                "rate_limited": stats.get("rate_limited", 0),
                "last_successful_delivery": stats.get("last_successful_delivery"),
                "last_failed_delivery": stats.get("last_failed_delivery"),
            },
            "channels_availability": {
                "email": st.get("status"),
                "sms": "coming_soon" if GMAIL_ONLY_MODE else "available",
                "whatsapp": "coming_soon" if GMAIL_ONLY_MODE else "available",
            },
        }

    # Workspace Company Email Recipients (Schema V14)
    @router.get("/recipients")
    def list_workspace_recipients(
        workspace: dict[str, Any] = Depends(get_current_workspace_dep),
    ):
        recs = svc.db.list_workspace_email_recipients(workspace["id"])
        return {"recipients": recs, "count": len(recs)}

    @router.post("/recipients")
    def create_workspace_recipient(
        body: WorkspaceRecipientCreateRequest,
        workspace: dict[str, Any] = Depends(get_current_workspace_dep),
        user: dict[str, Any] = Depends(get_current_user_dep),
    ):
        require_admin(workspace)
        try:
            norm_email = normalize_email(body.email)
        except ValueError as ve:
            raise HTTPException(status_code=400, detail=str(ve))
        if body.recipient_type not in ("company", "primary", "additional"):
            raise HTTPException(status_code=400, detail="Invalid recipient_type.")
        if body.frequency not in ("immediate", "daily_digest", "weekly_digest"):
            raise HTTPException(status_code=400, detail="Invalid frequency.")
        try:
            rec = svc.db.create_workspace_email_recipient(
                workspace_id=workspace["id"],
                email=norm_email,
                label=body.label,
                recipient_type=body.recipient_type,
                categories=body.categories,
                frequency=body.frequency,
                critical_immediate=body.critical_immediate,
                created_by=user["id"],
            )
        except Exception as exc:
            if "UNIQUE" in str(exc).upper():
                raise HTTPException(status_code=409, detail="This email address is already registered for this workspace.")
            raise HTTPException(status_code=400, detail=str(exc))

        svc.db.log_legal_audit(
            event_type="workspace_recipient_added",
            entity_type="workspace_email_recipient",
            entity_id=rec["id"],
            workspace_id=workspace["id"],
            actor_id=user["id"],
            verification_status="unverified",
            details={"masked_email": mask_email(norm_email), "recipient_type": body.recipient_type},
        )
        return {"recipient": rec}

    @router.put("/recipients/{recipient_id}")
    def update_workspace_recipient(
        recipient_id: str,
        body: WorkspaceRecipientUpdateRequest,
        workspace: dict[str, Any] = Depends(get_current_workspace_dep),
        user: dict[str, Any] = Depends(get_current_user_dep),
    ):
        require_admin(workspace)
        norm_email = None
        if body.email is not None:
            try:
                norm_email = normalize_email(body.email)
            except ValueError as ve:
                raise HTTPException(status_code=400, detail=str(ve))
        updated = svc.db.update_workspace_email_recipient(
            workspace["id"],
            recipient_id,
            email=norm_email,
            label=body.label,
            recipient_type=body.recipient_type,
            categories=body.categories,
            frequency=body.frequency,
            critical_immediate=body.critical_immediate,
            opted_out=body.opted_out,
        )
        if not updated:
            raise HTTPException(status_code=404, detail="Recipient not found in this workspace.")
        svc.db.log_legal_audit(
            event_type="workspace_recipient_updated",
            entity_type="workspace_email_recipient",
            entity_id=recipient_id,
            workspace_id=workspace["id"],
            actor_id=user["id"],
            verification_status="verified" if updated["verified"] else "unverified",
            details={"masked_email": mask_email(updated["email"])},
        )
        return {"recipient": updated}

    @router.delete("/recipients/{recipient_id}")
    def delete_workspace_recipient(
        recipient_id: str,
        workspace: dict[str, Any] = Depends(get_current_workspace_dep),
        user: dict[str, Any] = Depends(get_current_user_dep),
    ):
        require_admin(workspace)
        deleted = svc.db.delete_workspace_email_recipient(workspace["id"], recipient_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Recipient not found in this workspace.")
        svc.db.log_legal_audit(
            event_type="workspace_recipient_removed",
            entity_type="workspace_email_recipient",
            entity_id=recipient_id,
            workspace_id=workspace["id"],
            actor_id=user["id"],
            verification_status="removed",
            details={"recipient_id": recipient_id},
        )
        return {"ok": True}

    @router.post("/recipients/{recipient_id}/verify/request")
    def request_workspace_recipient_verification_ep(
        recipient_id: str,
        workspace: dict[str, Any] = Depends(get_current_workspace_dep),
        user: dict[str, Any] = Depends(get_current_user_dep),
    ):
        require_admin(workspace)
        try:
            res = verification_svc.request_workspace_recipient_verification(
                workspace_id=workspace["id"],
                recipient_id=recipient_id,
                actor_id=user["id"],
                email_adapter=alert_router.channels.get("email") if isinstance(alert_router.channels.get("email"), EmailChannelAdapter) else None,
            )
            return res
        except KeyError as ke:
            raise HTTPException(status_code=404, detail=str(ke))
        except ValueError as ve:
            raise HTTPException(status_code=400, detail=str(ve))

    @router.post("/recipients/{recipient_id}/verify/confirm")
    def confirm_workspace_recipient_verification_ep(
        recipient_id: str,
        body: WorkspaceRecipientVerifyConfirmRequest,
        workspace: dict[str, Any] = Depends(get_current_workspace_dep),
        user: dict[str, Any] = Depends(get_current_user_dep),
    ):
        require_admin(workspace)
        try:
            updated = verification_svc.verify_workspace_recipient_code(
                workspace_id=workspace["id"],
                recipient_id=recipient_id,
                code=body.code,
                actor_id=user["id"],
            )
            if not updated:
                raise HTTPException(status_code=400, detail="Invalid verification code.")
            return {"status": "verified", "recipient": updated}
        except KeyError as ke:
            raise HTTPException(status_code=404, detail=str(ke))
        except ValueError as ve:
            raise HTTPException(status_code=400, detail=str(ve))

    @router.post("/regulatory-dispatch")
    def trigger_regulatory_intelligence_email(
        body: RegulatoryDispatchRequest,
        workspace: dict[str, Any] = Depends(get_current_workspace_dep),
        user: dict[str, Any] = Depends(get_current_user_dep),
    ):
        """Runs the real regulatory-to-SOP-to-email pipeline for the current workspace."""
        require_admin(workspace)
        if not body.provision_id and not body.source_id:
            raise HTTPException(status_code=400, detail="Provide provision_id or source_id.")
        from .intelligence_email import dispatch_regulatory_intelligence_alert
        adapter = alert_router.channels.get("email") if isinstance(alert_router.channels.get("email"), EmailChannelAdapter) else None
        result = dispatch_regulatory_intelligence_alert(
            svc.db,
            workspace_id=workspace["id"],
            provision_id=body.provision_id,
            source_id=body.source_id,
            trigger_event=body.trigger_event,
            change_summary=body.change_summary,
            version_hash=body.version_hash,
            email_adapter=adapter,
        )
        return result

    @router.post("/email/verify/request")
    def request_email_verification(
        body: EmailVerifyRequestBody,
        workspace: dict[str, Any] = Depends(get_current_workspace_dep),
        user: dict[str, Any] = Depends(get_current_user_dep),
    ):
        """Sends a 6-digit verification code to the recipient email via Gmail SMTP."""
        target_email = body.email or user.get("email") or ""
        try:
            res = verification_svc.request_email_verification(
                user_id=user["id"],
                email=target_email,
                email_adapter=alert_router.channels.get("email") if isinstance(alert_router.channels.get("email"), EmailChannelAdapter) else None,
                workspace_id=workspace["id"],
            )
            return res
        except ValueError as ve:
            raise HTTPException(status_code=400, detail=str(ve))

    @router.post("/email/verify/confirm")
    def confirm_email_verification(
        body: EmailVerifyConfirmBody,
        workspace: dict[str, Any] = Depends(get_current_workspace_dep),
        user: dict[str, Any] = Depends(get_current_user_dep),
    ):
        """Confirms the 6-digit recipient email verification code."""
        try:
            ok = verification_svc.verify_email_code(
                user_id=user["id"],
                email=body.email,
                code=body.code,
                workspace_id=workspace["id"],
            )
            if not ok:
                raise HTTPException(status_code=400, detail="Invalid verification code.")
            return {"status": "verified", "masked_email": mask_email(normalize_email(body.email))}
        except ValueError as ve:
            raise HTTPException(status_code=400, detail=str(ve))

    @router.post("/email/test")
    def send_test_email(
        body: TestEmailRequest,
        workspace: dict[str, Any] = Depends(get_current_workspace_dep),
        user: dict[str, Any] = Depends(get_current_user_dep),
    ):
        """Sends a real test email (Resend or Gmail SMTP) to a verified recipient and logs the attempt."""
        norm_target = ""
        if body.recipient_id:
            ws_rec = svc.db.get_workspace_email_recipient(workspace["id"], body.recipient_id)
            if not ws_rec:
                raise HTTPException(status_code=404, detail="Company email recipient not found in this workspace.")
            if not ws_rec.get("verified"):
                raise HTTPException(status_code=400, detail="Recipient email must be verified before sending notifications.")
            if ws_rec.get("opted_out"):
                raise HTTPException(status_code=400, detail="This recipient has opted out of email notifications.")
            norm_target = ws_rec["email"]
        else:
            email_rec = svc.db.get_user_channel(user["id"], "email")
            if body.recipient_email:
                try:
                    norm_target = normalize_email(body.recipient_email)
                except ValueError as ve:
                    raise HTTPException(status_code=400, detail=str(ve))
            else:
                norm_target = (email_rec.get("address") if email_rec else "") or ""

            if not norm_target:
                raise HTTPException(
                    status_code=400,
                    detail="No recipient email found. Register and verify an email address first.",
                )

            if not email_rec or not email_rec.get("verified_at") or email_rec.get("address") != norm_target:
                raise HTTPException(
                    status_code=400,
                    detail="Recipient email must be verified before sending notifications.",
                )

            if email_rec.get("opted_out_at"):
                raise HTTPException(
                    status_code=400,
                    detail="Email notifications are currently opted out for this account.",
                )

        adapter = alert_router.channels.get("email")
        if not isinstance(adapter, EmailChannelAdapter):
            adapter = EmailChannelAdapter()

        ws_row = svc.db._fetchone("SELECT name FROM workspaces WHERE id = ?", (workspace["id"],))
        company_name = ws_row["name"] if (ws_row and ws_row.get("name")) else "LexGOV Workspace"
        severity_val = body.severity.lower() if body.severity.lower() in ("info", "low", "medium", "high", "critical") else "high"
        prov_status = adapter.get_status(probe=False)

        rendered = render_event_template(
            event_type="high_risk_finding" if severity_val == "critical" else "regulation_change_detected",
            channel="email",
            locale="en",
            payload={
                "company_name": company_name,
                "severity": severity_val,
                "law_title": f"LexGOV AI {prov_status.get('provider', 'email').upper()} Test Alert",
                "finding_title": f"LexGOV AI {prov_status.get('provider', 'email').upper()} Test Alert",
                "summary": "This is a live test notification sent from the LexGOV AI Alert Center to confirm your email provider configuration and verified recipient routing.",
                "action_required": "No compliance action required. Confirm this message appeared in your inbox and review notification preferences as needed.",
                "link": "/settings/notifications",
            },
        )
        subject_line = f"[LexGOV AI] Test Notification — {company_name}"

        ev = svc.db.create_alert_event(
            workspace_id=workspace["id"],
            event_type="test_email",
            severity=severity_val,
            entity_type="notification_test",
            entity_id=f"test_{user['id']}",
            payload={
                "company_name": company_name,
                "title": "Email Provider Test Alert",
                "summary": "Test email dispatched from LexGOV AI Email Notification Settings.",
                "link": "/settings/notifications",
            },
        )
        alert_rec = svc.db.create_alert(
            alert_event_id=ev["id"],
            workspace_id=workspace["id"],
            recipient_user_id=user["id"],
            status="pending",
            ack_required=False,
        )

        del_row = svc.db.create_alert_delivery(
            alert_id=alert_rec["id"],
            channel="email",
            provider=prov_status.get("provider", "resend"),
            status="queued",
            attempt=1,
            recipient_email=norm_target,
            subject=subject_line,
            related_regulation="System Test Notification",
            related_company=company_name,
            related_sop="—",
        )
        svc.db.update_alert_delivery(del_row["id"], "sending")

        res = adapter.send(
            alert_id=alert_rec["id"],
            recipient_address=norm_target,
            subject=subject_line,
            body=rendered["body"],
            metadata={"html_body": rendered.get("html_body"), "workspace_id": workspace["id"]},
        )
        res_status = res.get("status", "failed")
        svc.db.update_alert_delivery(
            del_row["id"],
            status=res_status,
            provider_message_id=res.get("provider_message_id"),
            error_code=res.get("error") or res.get("error_code"),
        )
        svc.db.update_alert_status(
            alert_rec["id"],
            "sent" if res_status in ("sent", "smtp_accepted") else "failed",
        )

        svc.db.log_legal_audit(
            event_type="email_test_sent",
            entity_type="alert",
            entity_id=alert_rec["id"],
            workspace_id=workspace["id"],
            actor_id=user["id"],
            verification_status=res_status,
            details={
                "provider": res.get("provider"),
                "recipient_masked": mask_email(norm_target),
                "provider_message_id": res.get("provider_message_id"),
                "error_code": res.get("error_code"),
            },
        )

        return {
            "status": res_status,
            "delivery_stage": res.get("delivery_stage", res_status.upper()),
            "provider": res.get("provider", "resend"),
            "domain_status": prov_status.get("domain_status"),
            "recipient_masked": mask_email(norm_target),
            "provider_message_id": res.get("provider_message_id"),
            "error": res.get("error"),
            "error_code": res.get("error_code"),
            "alert_id": alert_rec["id"],
            "note": res.get("note"),
        }

    @router.get("/email/history")
    def get_email_notification_history(
        limit: int = Query(50, ge=1, le=200),
        workspace: dict[str, Any] = Depends(get_current_workspace_dep),
    ):
        """Returns workspace email delivery history with full regulatory/SOP/delivery metadata."""
        rows = svc.db.list_email_delivery_history(workspace["id"], limit=limit)
        safe_rows = []
        for r in rows:
            safe_rows.append({
                "id": r["id"],
                "alert_id": r["alert_id"],
                "event_type": r["event_type"],
                "severity": r["severity"],
                "provider": r["provider"],
                "status": r["status"],
                "provider_message_id": r["provider_message_id"],
                "error_code": r["error_code"],
                "attempt": r["attempt"],
                "recipient_name": r.get("recipient_name"),
                "recipient_masked": mask_email(r.get("recipient_email") or ""),
                "subject": r.get("subject"),
                "related_regulation": r.get("related_regulation"),
                "related_company": r.get("related_company"),
                "related_sop": r.get("related_sop"),
                "sent_at": r.get("sent_at"),
                "delivered_at": r.get("delivered_at"),
                "created_at": r["created_at"],
                "updated_at": r["updated_at"],
            })
        return {"history": safe_rows, "count": len(safe_rows)}

    @router.post("/channels/otp/request")
    def request_phone_otp(
        body: OtpRequest,
        user: dict[str, Any] = Depends(get_current_user_dep),
    ):
        """Generates and dispatches a 6-digit verification code via the configured SMS adapter."""
        try:
            code, norm_phone = verification_svc.request_phone_otp(user["id"], body.phone_number)
            # Dispatch SMS OTP
            sms_adapter = alert_router.channels.get("sms")
            is_mock = True
            if sms_adapter:
                provider_inst = getattr(sms_adapter, "provider", None)
                from .channels.sms import MockSmsProvider
                is_mock = isinstance(provider_inst, MockSmsProvider)
                msg = f"Your LexGOV AI verification code is: {code}. Valid for 10 minutes."
                sms_adapter.send(
                    alert_id=f"otp_{user['id']}",
                    recipient_address=norm_phone,
                    subject="Verification Code",
                    body=msg,
                )
            result: dict[str, Any] = {"status": "ok", "masked_phone": mask_phone_number(norm_phone)}
            if is_mock:
                result["dev_code"] = code
            return result
        except ValueError as ve:
            raise HTTPException(status_code=400, detail=str(ve))

    @router.post("/channels/otp/verify")
    def verify_phone_otp(
        body: OtpVerifyRequest,
        user: dict[str, Any] = Depends(get_current_user_dep),
    ):
        """Verifies the submitted SMS OTP code and activates the SMS channel."""
        try:
            success = verification_svc.verify_phone_otp(user["id"], body.phone_number, body.code)
            if not success:
                raise HTTPException(status_code=400, detail="Invalid verification code.")
            return {"status": "verified"}
        except ValueError as ve:
            raise HTTPException(status_code=400, detail=str(ve))

    @router.post("/channels/whatsapp/opt-in")
    def opt_in_whatsapp(
        body: WhatsAppOptInRequest,
        user: dict[str, Any] = Depends(get_current_user_dep),
    ):
        """Records explicit opt-in for WhatsApp business compliance notifications."""
        try:
            verification_svc.opt_in_whatsapp(user["id"], body.phone_number)
            return {"status": "opted_in"}
        except ValueError as ve:
            raise HTTPException(status_code=400, detail=str(ve))

    @router.post("/channels/{channel}/opt-out")
    def opt_out_channel(
        channel: str,
        user: dict[str, Any] = Depends(get_current_user_dep),
    ):
        """Provides one-click opt-out for any non-essential communication channel."""
        if channel not in ("sms", "whatsapp", "email", "telegram"):
            raise HTTPException(status_code=400, detail="Invalid channel.")
        verification_svc.opt_out_channel(user["id"], channel)
        return {"status": "opted_out", "channel": channel}

    @router.post("/channels/{channel}/re-opt-in")
    def re_opt_in_channel(
        channel: str,
        user: dict[str, Any] = Depends(get_current_user_dep),
    ):
        """Re-enables an opted-out communication channel."""
        if channel not in ("sms", "whatsapp", "email", "telegram"):
            raise HTTPException(status_code=400, detail="Invalid channel.")
        verification_svc.re_opt_in_channel(user["id"], channel)
        return {"status": "opted_in", "channel": channel}

    @router.post("/sms/preview-segments")
    def preview_sms_segments(
        body: SmsPreviewRequest,
        user: dict[str, Any] = Depends(get_current_user_dep),
    ):
        """Computes live GSM-7 vs Unicode (Bangla) character count, segments, and cost estimate."""
        info = count_sms_segments(body.text)
        cost_non_masking = round(info["segments"] * 0.35, 2)
        cost_masking = round(info["segments"] * 0.55, 2)
        return {
            **info,
            "cost_non_masking_bdt": cost_non_masking,
            "cost_masking_bdt": cost_masking,
        }

    # Administrative Alert Routing & Owners
    @router.get("/compliance-owners")
    def list_compliance_owners(
        workspace: dict[str, Any] = Depends(get_current_workspace_dep),
    ):
        owners = svc.db.list_compliance_owners(workspace["id"])
        return {"compliance_owners": owners}

    @router.put("/compliance-owners")
    def set_compliance_owner(
        body: ComplianceOwnerRequest,
        workspace: dict[str, Any] = Depends(get_current_workspace_dep),
    ):
        require_admin(workspace)
        updated = svc.db.set_compliance_owner(
            workspace_id=workspace["id"],
            domain_tag=body.domain_tag,
            primary_user_id=body.primary_user_id,
            backup_user_id=body.backup_user_id,
        )
        return {"status": "ok", "compliance_owner": updated}

    @router.delete("/compliance-owners/{domain_tag}")
    def delete_compliance_owner(
        domain_tag: str,
        workspace: dict[str, Any] = Depends(get_current_workspace_dep),
    ):
        require_admin(workspace)
        svc.db.delete_compliance_owner(workspace["id"], domain_tag)
        return {"status": "ok"}

    @router.get("/workspace-settings")
    def get_workspace_alert_settings(
        workspace: dict[str, Any] = Depends(get_current_workspace_dep),
    ):
        settings = svc.db.get_workspace_alert_settings(workspace["id"])
        return {"settings": settings}

    @router.put("/workspace-settings")
    def update_workspace_alert_settings(
        body: WorkspaceAlertSettingsUpdate,
        workspace: dict[str, Any] = Depends(get_current_workspace_dep),
    ):
        require_admin(workspace)
        updates = body.model_dump(exclude_unset=True)
        updated = svc.db.update_workspace_alert_settings(workspace["id"], **updates)
        return {"status": "ok", "settings": updated}

    @router.post("/test-send")
    def test_send_alert(
        body: TestSendRequest,
        workspace: dict[str, Any] = Depends(get_current_workspace_dep),
        user: dict[str, Any] = Depends(get_current_user_dep),
    ):
        require_admin(workspace)
        if GMAIL_ONLY_MODE and body.channel in ("sms", "whatsapp"):
            return {
                "result": {
                    "status": "coming_soon",
                    "channel": body.channel,
                    "error": f"{body.channel.upper()} alerts are coming soon. Only Gmail email alerts are enabled.",
                }
            }
        adapter = alert_router.channels.get(body.channel)
        if not adapter:
            raise HTTPException(status_code=400, detail=f"Unsupported channel {body.channel}")

        result = adapter.send(
            alert_id=f"test_{workspace['id']}",
            recipient_address=body.recipient_address,
            subject=body.subject,
            body=body.body,
            metadata={"workspace_id": workspace["id"]},
        )
        svc.db.log_legal_audit(
            event_type="alert_test_send",
            entity_type="notification_test",
            entity_id=body.channel,
            workspace_id=workspace["id"],
            actor_id=user["id"],
            verification_status=result.get("status"),
            details={
                "channel": body.channel,
                "provider": result.get("provider"),
                "status": result.get("status"),
                "error_code": result.get("error_code"),
            },
        )
        return {"result": result}

    @router.get("/stats")
    def get_delivery_stats(
        workspace: dict[str, Any] = Depends(get_current_workspace_dep),
    ):
        require_admin(workspace)
        stats = svc.db.get_delivery_stats(workspace["id"])
        return {"delivery_stats": stats}

    return router


# ---------------------------------------------------------------------------
# Public Webhooks & Short Links Router
# ---------------------------------------------------------------------------

def create_alerts_webhook_router(svc: Services) -> APIRouter:
    router = APIRouter(tags=["alert-webhooks"])
    short_link_svc = ShortLinkService(svc.db)

    @router.get("/l/{code}")
    def resolve_short_link(code: str):
        """Resolves signed, expiring short link codes and redirects to the application target."""
        target_url = short_link_svc.resolve(code)
        if not target_url:
            raise HTTPException(status_code=404, detail="Short link expired or invalid.")
        return RedirectResponse(url=target_url, status_code=302)

    @router.post("/webhooks/alerts/sms")
    @router.post("/api/webhooks/alerts/sms")
    def sms_dlr_webhook(request: Request, payload: dict[str, Any]):
        """Receives Delivery Reports (DLR) from Bangladesh SMS Gateways (e.g. SSL Wireless)."""
        logger.info(f"Received SMS DLR: {payload}")
        sms_id = payload.get("sms_id") or payload.get("csms_id") or payload.get("message_id")
        status_val = str(payload.get("status", "")).upper()
        norm_status = "delivered" if status_val in ("DELIVRD", "SUCCESS", "DELIVERED") else "failed"

        if sms_id:
            row = svc.db._fetchone("SELECT id FROM alert_deliveries WHERE provider_message_id = ?", (sms_id,))
            if row:
                svc.db.update_alert_delivery(row["id"], norm_status)
        return {"status": "received"}

    @router.get("/webhooks/alerts/whatsapp")
    @router.get("/api/webhooks/alerts/whatsapp")
    def whatsapp_verify_webhook(
        hub_mode: str = Query(None, alias="hub.mode"),
        hub_challenge: str = Query(None, alias="hub.challenge"),
        hub_verify_token: str = Query(None, alias="hub.verify_token"),
    ):
        """Meta WhatsApp Cloud API webhook challenge verification."""
        expected_token = "complianceos_wa_verify_token"
        if hub_mode == "subscribe" and hub_verify_token == expected_token:
            return Response(content=hub_challenge, media_type="text/plain")
        raise HTTPException(status_code=403, detail="Verification token mismatch.")

    @router.post("/webhooks/alerts/resend")
    @router.post("/api/webhooks/alerts/resend")
    def resend_delivery_webhook(
        payload: dict[str, Any],
        svix_signature: str | None = Header(None, alias="svix-signature"),
    ):
        """Receives Resend delivery/bounce/complaint webhooks and syncs alert_deliveries."""
        import os
        expected_secret = (os.getenv("RESEND_WEBHOOK_SECRET") or "").strip()
        if expected_secret and not svix_signature:
            raise HTTPException(status_code=401, detail="Missing webhook signature.")

        adapter = EmailChannelAdapter()
        parsed = adapter.parse_delivery_webhook(payload, {})
        msg_id = parsed.get("provider_message_id")
        norm_status = parsed.get("status") or "sent"
        err = parsed.get("error")

        updated = False
        if msg_id:
            row = svc.db._fetchone(
                "SELECT d.id, d.alert_id, a.workspace_id FROM alert_deliveries d JOIN alerts a ON a.id = d.alert_id WHERE d.provider_message_id = ?",
                (msg_id,),
            )
            if row:
                svc.db.update_alert_delivery(row["id"], norm_status, error_code=err)
                svc.db.log_legal_audit(
                    event_type=f"resend_webhook_{norm_status}",
                    entity_type="alert",
                    entity_id=row["alert_id"],
                    workspace_id=row["workspace_id"],
                    verification_status=norm_status,
                    details={"provider_message_id": msg_id, "event_type": parsed.get("event_type"), "error": err},
                )
                updated = True

        return {"status": "received", "matched": updated, "delivery_status": norm_status}

    @router.post("/webhooks/alerts/whatsapp")
    @router.post("/api/webhooks/alerts/whatsapp")
    def whatsapp_status_webhook(
        request: Request,
        payload: dict[str, Any],
        x_hub_signature_256: str | None = Header(None, alias="X-Hub-Signature-256"),
    ):
        """Receives WhatsApp message status webhooks (sent, delivered, read, failed)."""
        logger.info(f"Received WhatsApp webhook event")
        try:
            entry = payload.get("entry", [{}])[0]
            change = entry.get("changes", [{}])[0]
            statuses = change.get("value", {}).get("statuses", [])
            for st in statuses:
                wamid = st.get("id")
                status_raw = st.get("status")
                norm_status = "read" if status_raw == "read" else ("delivered" if status_raw == "delivered" else status_raw)
                if wamid:
                    row = svc.db._fetchone("SELECT id FROM alert_deliveries WHERE provider_message_id = ?", (wamid,))
                    if row:
                        svc.db.update_alert_delivery(row["id"], norm_status)
        except Exception as e:
            logger.warning(f"Error processing WhatsApp status: {e}")

        return {"status": "received"}

    return router
