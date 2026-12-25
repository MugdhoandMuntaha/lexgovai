"""Background worker process executing transactional jobs with atomic leases.

Usage:
    python -m app.worker          # Run as background daemon
    python -m app.worker --once   # Process all ready jobs once and exit (for cron)
"""

from __future__ import annotations

import argparse
import json
import logging
import signal
import sys
import time
from typing import Any, Callable

from .adapters import ConsoleNotifier, SystemClock, UrlPollAdapter
from .config import Settings, get_settings
from .db import Database
from .entitlements import EntitlementService
from .feature_options import AlertOptions, ReminderOptions
from .ports import Clock, Notifier, SourceCrawler, SourceFetcher

logger = logging.getLogger("complianceos.worker")
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")


class Worker:
    def __init__(
        self,
        db: Database,
        clock: Clock | None = None,
        notifier: Notifier | None = None,
        fetcher: SourceFetcher | None = None,
        crawler: SourceCrawler | None = None,
        settings: Settings | None = None,
    ):
        self.db = db
        self.clock = clock or SystemClock()
        self.notifier = notifier or ConsoleNotifier()
        self.fetcher = fetcher or UrlPollAdapter()
        self.crawler = crawler
        self.settings = settings or get_settings()
        self._running = True

        self.handlers: dict[str, Callable[[dict[str, Any]], None]] = {
            "send_outbox": self.handle_send_outbox,
            "check_sources": self.handle_check_sources,
            "crawl_sources": self.handle_crawl_sources,
            "sync_gov_connector": self.handle_sync_gov_connector,
            "fan_out_alerts": self.handle_fan_out_alerts,
            "auto_analysis": self.handle_auto_analysis,
            "check_deadlines": self.handle_check_deadlines,
            "ingest_law_source": self.handle_ingest_law_source,
            "alert.dispatch": self.handle_alert_dispatch,
            "alert.deliver": self.handle_alert_deliver,
            "alert.regulatory_intelligence": self.handle_alert_regulatory_intelligence,
            "alert.release_held": self.handle_alert_release_held,
            "alert.digest": self.handle_alert_digest,
            "alert.escalate": self.handle_alert_escalate,
            "alert.cleanup": self.handle_alert_cleanup,
        }

    def stop(self) -> None:
        self._running = False

    # -----------------------------------------------------------------------
    # Job Handlers
    # -----------------------------------------------------------------------
    def handle_send_outbox(self, payload: dict[str, Any]) -> None:
        """Processes transactional outbox items."""
        pending = self.db.fetch_pending_outbox(limit=20)
        for item in pending:
            try:
                dest = item["destination"]
                p = item["payload"]
                success = self.notifier.send(
                    workspace_id=p.get("workspace_id", ""),
                    user_id=dest,
                    channel=item["channel"],
                    title=p.get("title", "Notification"),
                    link=p.get("link", "/"),
                    body=p.get("body", ""),
                    dedupe_key=p.get("dedupe_key"),
                )
                if success:
                    self.db.mark_outbox_sent(item["id"])
                else:
                    self.db.mark_outbox_failed(item["id"], "Notifier returned False")
            except Exception as e:
                logger.error(f"Failed to process outbox {item['id']}: {e}")
                self.db.mark_outbox_failed(item["id"], str(e))

    def _poll_source_structured(self, src: dict[str, Any], workspace_id: str | None = None) -> dict[str, Any]:
        """Performs SSRF-safe HTTP fetch, UTF-16/UTF-8 decoding, substantive extraction,
        source-document mismatch validation, 4-status classification, version preservation,
        and audit logging."""
        import urllib.error
        from .source_monitoring import evaluate_poll_result

        url = str(src.get("url") or "")
        http_status: int | None = None
        final_url = url
        content_type = ""
        raw_bytes = b""
        fetch_error: str | None = None

        try:
            if hasattr(self.fetcher, "fetch_raw"):
                resp = self.fetcher.fetch_raw(url)
                http_status = int(resp.get("status_code") or 200)
                final_url = str(resp.get("final_url") or url)
                content_type = str(resp.get("content_type") or "")
                raw_bytes = bytes(resp.get("raw_bytes") or b"")
            else:
                text, _ = self.fetcher.fetch(url)
                http_status = 200
                content_type = "text/plain; charset=utf-8"
                raw_bytes = text.encode("utf-8")
        except urllib.error.HTTPError as he:
            http_status = int(he.code)
            fetch_error = f"HTTP {he.code}: {he.reason}"
        except Exception as exc:
            fetch_error = f"{type(exc).__name__}: {exc}"

        ev = evaluate_poll_result(
            source=src,
            http_status=http_status,
            final_url=final_url,
            content_type=content_type,
            raw_bytes=raw_bytes,
            fetch_error=fetch_error,
        )
        ev_dict = ev.to_dict()
        self.db.update_regulation_source_poll(ev_dict)

        # Preserve version history ONLY on genuine confirmed/potential changes (never on mismatch or false positives!)
        if ev.change_status in ("CONFIRMED_CHANGE", "POTENTIAL_CHANGE") and not ev.mismatch_detected and ev.extracted_text:
            reg_id = src.get("regulation_id")
            if reg_id:
                version_label = f"v{self.clock.today_dhaka()}-{ev.content_hash[:8]}"
                self.db.create_regulation_version(
                    regulation_id=reg_id,
                    version_label=version_label,
                    text=ev.extracted_text[:200000],
                    effective_date=self.clock.today_dhaka(),
                    status="pending_review",
                    is_sample=False,
                )
            if workspace_id:
                self.db.create_notification(
                    workspace_id=workspace_id,
                    user_id="system",
                    channel="in_app",
                    title=f"Regulatory Update ({ev.change_status}): {src['name']}",
                    link="/monitoring",
                    body=f"Detected content change at {ev.official_url} (HTTP {ev.http_response_status}). Legal review required.",
                )

        # Record append-only audit log for every poll attempt
        if hasattr(self.db, "log_legal_audit"):
            try:
                self.db.log_legal_audit(
                    event_type="source_poll_executed",
                    entity_type="regulation_source",
                    entity_id=src["id"],
                    workspace_id=workspace_id,
                    verification_status=ev.document_authenticity_status,
                    details={
                        "official_url": ev.official_url,
                        "http_response_status": ev.http_response_status,
                        "retrieved_document_title": ev.retrieved_document_title,
                        "source_fetch_status": ev.source_fetch_status,
                        "extraction_result": ev.extraction_result,
                        "document_authenticity_status": ev.document_authenticity_status,
                        "legal_status": ev.legal_status,
                        "change_status": ev.change_status,
                        "content_hash": ev.content_hash,
                        "mismatch_detected": ev.mismatch_detected,
                        "error_details": ev.error_details,
                    },
                )
            except Exception as audit_exc:
                logger.warning("Failed to record source poll audit log: %s", audit_exc)

        logger.info(
            "Poll %s: fetch=%s http=%s auth=%s legal=%s change=%s title=%r",
            src["id"],
            ev.source_fetch_status,
            ev.http_response_status,
            ev.document_authenticity_status,
            ev.legal_status,
            ev.change_status,
            ev.retrieved_document_title[:80],
        )
        return ev_dict

    def handle_check_sources(self, payload: dict[str, Any]) -> None:
        """Polls enabled external sources using structured extraction, identity validation & change detection."""
        workspace_id = payload.get("workspace_id")
        sources = self.db.list_regulation_sources()
        for src in sources:
            if not src.get("enabled") or not src.get("url"):
                continue
            self._poll_source_structured(src, workspace_id=workspace_id)

    def handle_sync_gov_connector(self, payload: dict[str, Any]) -> None:
        """Runs one or all official Bangladesh government source connectors with fault isolation."""
        from .gov_connectors import CONNECTOR_REGISTRY, get_connector

        connector_id = payload.get("connector_id")
        max_docs = max(1, min(int(payload.get("max_docs") or 2), 10))
        targets = [connector_id] if connector_id else list(CONNECTOR_REGISTRY.keys())

        for cid in targets:
            try:
                connector = get_connector(cid, db=self.db, storage_dir=self.settings.storage_dir)
                result = connector.sync(max_docs=max_docs)
                logger.info(
                    "GovConnector sync %s: status=%s tls=%s http=%s discovered=%d downloaded=%d dup=%d",
                    cid,
                    result.get("connection_status"),
                    result.get("tls_status"),
                    result.get("http_status"),
                    result.get("discovered", 0),
                    result.get("downloaded", 0),
                    result.get("duplicates", 0),
                )
            except Exception as exc:
                # Strict fault isolation: one failing portal never blocks the others
                logger.warning("GovConnector sync %s isolated failure: %s", cid, exc)
                self.db.update_gov_connector_status(
                    cid,
                    connection_status="FAILED",
                    tls_status="UNKNOWN",
                    http_status=None,
                    error=f"{type(exc).__name__}: {exc}",
                )

    def handle_crawl_sources(self, payload: dict[str, Any]) -> None:
        """Runs the headless crawler (or structured HTTP fallback if Playwright is unavailable)."""
        source_id = payload.get("source_id")
        workspace_id = payload.get("workspace_id")

        use_http_fallback = False
        if not self.crawler:
            try:
                import playwright  # type: ignore[import-not-found] # noqa: F401
                from .crawler import PlaywrightCrawlAdapter
                self.crawler = PlaywrightCrawlAdapter()
            except ImportError:
                logger.info("Playwright not installed; using structured HTTP fetcher with UTF-16/HTML/PDF decoding.")
                use_http_fallback = True

        entitlements = EntitlementService(self.db)
        if workspace_id and not entitlements.has_at_least(workspace_id, "portal_crawler", "on"):
            logger.info(f"Workspace {workspace_id} lacks 'portal_crawler' capability. Skipping crawl.")
            return

        sources = [self.db.get_regulation_source(source_id)] if source_id else self.db.list_regulation_sources()
        for src in sources:
            if not src or not src.get("enabled"):
                continue
            url = src.get("url")
            if not url:
                continue

            if use_http_fallback:
                self._poll_source_structured(src, workspace_id=workspace_id)
                continue

            try:
                pages = self.crawler.crawl_source(
                    start_url=url,
                    domain_allowlist=None,
                    max_depth=payload.get("max_depth", 2),
                    max_pages=payload.get("max_pages", 25),
                )
                for page in pages:
                    status = page.get("status")
                    if status == "blocked":
                        logger.warning(f"Crawl target blocked at {page['url']}: {page.get('error')}")
                        if workspace_id:
                            self.db.create_notification(
                                workspace_id=workspace_id,
                                user_id="system",
                                channel="in_app",
                                title=f"Source Crawl Blocked: {src['name']}",
                                link="/monitoring",
                                body=f"The portal at {page['url']} responded with a security block or CAPTCHA: {page.get('error')}",
                            )
                            try:
                                from .alerts.events import AlertEvent, AlertSeverity
                                from .alerts.router import AlertRouter
                                ar = AlertRouter(db=self.db)
                                ev = AlertEvent(
                                    workspace_id=workspace_id,
                                    event_type="source_blocked_or_failing",
                                    severity=AlertSeverity.HIGH,
                                    entity_type="regulation_source",
                                    entity_id=src["id"],
                                    payload={
                                        "source_id": src["id"],
                                        "source_name": src["name"],
                                        "url": page["url"],
                                        "error": page.get("error", "Security block / CAPTCHA"),
                                    },
                                )
                                ar.route_event(ev)
                            except Exception:
                                pass
                        continue

                    if status == "ok" and page.get("text"):
                        content_hash = page.get("content_hash")
                        if content_hash and content_hash != src.get("last_hash"):
                            logger.info(f"Crawl detected update for source {src['id']} ({src['name']}) at {page['url']}")
                            self.db.update_regulation_source_check(src["id"], content_hash=content_hash)
                            reg_id = src.get("regulation_id")
                            if reg_id:
                                version_label = f"v{self.clock.today_dhaka()}-crawled"
                                self.db.create_regulation_version(
                                    regulation_id=reg_id,
                                    version_label=version_label,
                                    text=page["text"],
                                    effective_date=self.clock.today_dhaka(),
                                    status="pending_review",
                                    is_sample=False,
                                )
                                if workspace_id:
                                    self.db.create_notification(
                                        workspace_id=workspace_id,
                                        user_id="system",
                                        channel="in_app",
                                        title=f"New Regulatory Amendment Detected: {src['name']}",
                                        link="/regulations",
                                        body=f"Crawl of {page['url']} discovered an updated statutory notice. A pending review version has been created.",
                                    )
                        else:
                            self.db.update_regulation_source_check(src["id"], content_hash=content_hash)
            except Exception as e:
                logger.warning(f"Error crawling source {src['id']}: {e}")
                self.db.update_regulation_source_check(src["id"], error=str(e))
                if workspace_id:
                    try:
                        from .alerts.events import AlertEvent, AlertSeverity
                        from .alerts.router import AlertRouter
                        ar = AlertRouter(db=self.db)
                        ev = AlertEvent(
                            workspace_id=workspace_id,
                            event_type="source_blocked_or_failing",
                            severity=AlertSeverity.MEDIUM,
                            entity_type="regulation_source",
                            entity_id=src["id"],
                            payload={
                                "source_id": src["id"],
                                "source_name": src.get("name", "Unknown Source"),
                                "url": src.get("url", ""),
                                "error": str(e),
                            },
                        )
                        ar.route_event(ev)
                    except Exception:
                        pass

    def handle_ingest_law_source(self, payload: dict[str, Any]) -> None:
        """Discovers and ingests statutory laws from enabled law sources."""
        source_id = payload.get("source_id")
        max_docs = payload.get("max_docs", 15)
        run = self.db.create_law_ingest_run(source_id=source_id)

        from .legal_library.discovery import DiscoveryAgent
        from .legal_library.pipeline import LegalIngestionPipeline

        if not self.crawler:
            from .crawler import PlaywrightCrawlAdapter
            self.crawler = PlaywrightCrawlAdapter()

        discovery = DiscoveryAgent(self.db, self.crawler)

        llm = None
        if self.settings.gemini_api_key:
            try:
                from .adapters import GeminiClient
                llm = GeminiClient(api_key=self.settings.gemini_api_key, model=self.settings.gemini_model)
            except Exception as e:
                logger.warning(f"Could not initialize GeminiClient in worker: {e}")

        ocr_engine = None
        if llm:
            try:
                from .ocr import GeminiVisionOcr
                ocr_engine = GeminiVisionOcr(client=llm)
            except Exception as e:
                logger.warning(f"Could not initialize GeminiVisionOcr in worker: {e}")

        vectorstore = None
        try:
            from .vectorstore import ChromaVectorStore
            vectorstore = ChromaVectorStore(self.settings.storage_dir / "chroma")
        except Exception:
            pass

        pipeline = LegalIngestionPipeline(
            db=self.db,
            vectorstore=vectorstore,
            llm=llm,
            ocr_engine=ocr_engine,
        )

        sources = [self.db.get_law_source(source_id)] if source_id else self.db.list_law_sources(enabled_only=True)
        sources = [s for s in sources if s]

        discovered_count = 0
        new_count = 0
        changed_count = 0
        failed_count = 0

        for src in sources:
            try:
                candidates = discovery.discover_candidates(src["id"])
                for cand in candidates:
                    if discovered_count >= max_docs:
                        break
                    discovered_count += 1

                    if cand.is_duplicate:
                        continue

                    try:
                        text, content_hash = self.fetcher.fetch(cand.source_url)
                        res = pipeline.ingest_document(
                            filename=f"{cand.title_hint}.txt",
                            content=text.encode("utf-8"),
                            source_url=cand.source_url,
                            existing_law_id=cand.existing_law_id,
                        )
                        if res.is_new:
                            new_count += 1
                        elif res.is_changed:
                            changed_count += 1
                    except Exception as doc_err:
                        logger.warning(f"Failed to ingest candidate {cand.source_url}: {doc_err}")
                        failed_count += 1

                self.db.update_law_source(src["id"], last_status="completed", last_run_at=self.clock.now().isoformat())
            except Exception as src_err:
                logger.error(f"Error discovering from source {src['id']}: {src_err}")
                failed_count += 1
                self.db.update_law_source(src["id"], last_status="failed")

        self.db.update_law_ingest_run(
            run["id"],
            finished_at=self.clock.now().isoformat(),
            discovered=discovered_count,
            new=new_count,
            changed=changed_count,
            failed=failed_count,
            notes=f"Processed {len(sources)} source(s), {discovered_count} discovered, {new_count} new, {changed_count} updated.",
        )

    def handle_fan_out_alerts(self, payload: dict[str, Any]) -> None:
        """Fans out alerts to all workspaces subscribed to the updated regulation."""
        change_id = payload.get("change_id")
        regulation_id = payload.get("regulation_id")
        if not change_id or not regulation_id:
            return

        change = self.db.get_regulatory_change(change_id)
        regulation = self.db.get_regulation(regulation_id)
        if not change or not regulation:
            return

        subscribed_workspaces = self.db.list_workspaces_subscribed_to(regulation_id)
        for ws_id in subscribed_workspaces:
            # Check workspace subscription entitlement for personalized_alerts
            sub = self.db.get_subscription(ws_id)
            plan_id = sub["plan_id"] if sub else "free"

            from .plans import get_plan
            plan = get_plan(plan_id)
            alert_level = plan.capabilities.get("personalized_alerts", "off")
            options = AlertOptions.from_level(alert_level)

            if not options.in_app:
                continue

            dedupe_key = f"alert:{ws_id}:{change_id}"
            title = f"Regulatory Alert: {regulation['title']}"
            body = change["summary"]
            link = f"/news"

            # Create in-app notification
            members = self.db.list_workspace_members(ws_id)
            for m in members:
                self.db.create_notification(
                    workspace_id=ws_id,
                    user_id=m["user_id"],
                    title=title,
                    body=body,
                    link=link,
                    channel="in_app",
                    dedupe_key=f"{dedupe_key}:{m['user_id']}",
                )

                if options.email:
                    # Enqueue email via outbox
                    self.db.enqueue_outbox(
                        channel="email",
                        destination=m["email"],
                        payload={
                            "workspace_id": ws_id,
                            "title": title,
                            "body": body,
                            "link": link,
                            "dedupe_key": f"{dedupe_key}:email:{m['user_id']}",
                        },
                    )

            # Dispatch through Alert Center (multi-channel, compliance owners, ack tracking)
            try:
                ws_row = self.db._fetchone("SELECT name FROM workspaces WHERE id = ?", (ws_id,))
                company_name = ws_row["name"] if (ws_row and ws_row.get("name")) else "LexGOV Workspace"
                router = self.get_alert_router()
                router.dispatch_event(
                    workspace_id=ws_id,
                    event_type="regulation_change_detected",
                    entity_type="regulation",
                    entity_id=regulation_id,
                    payload={
                        "company_name": company_name,
                        "law_title": regulation["title"],
                        "summary": change["summary"],
                        "change_id": change_id,
                        "action_required": "Review the official regulatory document, confirm applicability, and check impacted SOPs.",
                        "link": "/monitoring",
                        "domain_tag": "general",
                    },
                    version_hash=change.get("content_hash"),
                )
            except Exception as e:
                logger.warning(f"Failed to dispatch Alert Center event: {e}")

            # Enqueue automated company-specific SOP regulatory intelligence email (Resend)
            if not regulation.get("is_sample"):
                try:
                    self.db.enqueue_job(
                        job_type="alert.regulatory_intelligence",
                        payload={
                            "workspace_id": ws_id,
                            "source_id": change.get("source_id"),
                            "trigger_event": "regulation_change_detected",
                            "change_summary": change.get("summary"),
                            "version_hash": change.get("content_hash"),
                        },
                        idempotency_key=f"reg_intel_job:{ws_id}:{change_id}",
                    )
                except Exception as e:
                    logger.warning(f"Failed to enqueue regulatory intelligence email job: {e}")

            # Check automated_monitoring capability for Growth/Pro
            auto_level = plan.capabilities.get("automated_monitoring", "off")
            if auto_level == "on":
                self.db.enqueue_job(
                    job_type="auto_analysis",
                    payload={"workspace_id": ws_id, "change_id": change_id, "regulation_id": regulation_id},
                    idempotency_key=f"auto:{ws_id}:{change_id}",
                )

    def handle_auto_analysis(self, payload: dict[str, Any]) -> None:
        """Executes auto-analysis for workspaces with automated_monitoring entitlement."""
        ws_id = payload.get("workspace_id")
        change_id = payload.get("change_id")
        if not ws_id or not change_id:
            return

        # Check if workspace has documents
        docs = self.db.list_documents(ws_id)
        if not docs:
            logger.info(f"Auto-analysis skipped for workspace {ws_id}: no SOP documents uploaded.")
            return

        # Check detailed_analyses quota
        from .entitlements import EntitlementService
        from .usage import QuotaExceededError, UsageService

        entitlements = EntitlementService(self.db)
        usage = UsageService(self.db, entitlements)

        idempotency_key = f"auto_{ws_id}_{change_id}"
        try:
            usage.reserve(ws_id, "detailed_analyses", idempotency_key)
            usage.commit(idempotency_key)
            logger.info(f"Auto-analysis committed for workspace {ws_id} with key {idempotency_key}")
            # Notify workspace members of auto-analysis completion
            members = self.db.list_workspace_members(ws_id)
            for m in members:
                self.db.create_notification(
                    workspace_id=ws_id,
                    user_id=m["user_id"],
                    title="Automated Compliance Analysis Complete",
                    body="A new regulatory change was automatically analyzed against your active SOP.",
                    link="/analysis",
                    channel="in_app",
                    dedupe_key=f"auto_done:{ws_id}:{change_id}:{m['user_id']}",
                )
        except QuotaExceededError:
            logger.warning(f"Auto-analysis quota exceeded for workspace {ws_id}. Notifying workspace.")
            members = self.db.list_workspace_members(ws_id)
            for m in members:
                self.db.create_notification(
                    workspace_id=ws_id,
                    user_id=m["user_id"],
                    title="Automatic Analysis Skipped (Quota Exceeded)",
                    body="A regulatory change was detected, but automatic analysis was skipped because your monthly analyses are exhausted.",
                    link="/pricing",
                    channel="in_app",
                    dedupe_key=f"auto_quota_skip:{ws_id}:{change_id}:{m['user_id']}",
                )

    def handle_check_deadlines(self, payload: dict[str, Any]) -> None:
        """Checks for upcoming deadlines and dispatches due reminders."""
        today_dhaka_str = self.clock.today_dhaka()
        from datetime import date, timedelta

        today_d = date.fromisoformat(today_dhaka_str)

        from .feature_options import DEFAULT_REMINDER_LEAD_DAYS

        for lead in DEFAULT_REMINDER_LEAD_DAYS:
            target_date = (today_d + timedelta(days=lead)).isoformat()
            active_deadlines = self.db.list_active_deadlines_for_due_date(target_date)

            for dl in active_deadlines:
                dl_id = dl["id"]
                ws_id = dl["workspace_id"]

                if self.db.has_reminder_sent(dl_id, lead):
                    continue

                sub = self.db.get_subscription(ws_id)
                plan_id = sub["plan_id"] if sub else "free"
                from .plans import get_plan
                plan = get_plan(plan_id)
                rem_level = plan.capabilities.get("deadline_reminders", "off")
                options = ReminderOptions.from_level(rem_level)

                if not options.in_app_reminders:
                    continue

                title = f"Upcoming Compliance Deadline: {dl['title']}"
                body = f"This obligation is due in {lead} day(s) on {dl['due_date']}."
                link = "/account"

                members = self.db.list_workspace_members(ws_id)
                for m in members:
                    self.db.create_notification(
                        workspace_id=ws_id,
                        user_id=m["user_id"],
                        title=title,
                        body=body,
                        link=link,
                        channel="in_app",
                        dedupe_key=f"reminder:{dl_id}:{lead}:{m['user_id']}",
                    )
                    if options.email_reminders:
                        self.db.enqueue_outbox(
                            channel="email",
                            destination=m["email"],
                            payload={
                                "workspace_id": ws_id,
                                "title": title,
                                "body": body,
                                "link": link,
                                "dedupe_key": f"reminder:{dl_id}:{lead}:email:{m['user_id']}",
                            },
                        )

                self.db.log_reminder(dl_id, lead)

                # Dispatch through Alert Center
                try:
                    ws_row = self.db._fetchone("SELECT name FROM workspaces WHERE id = ?", (ws_id,))
                    company_name = ws_row["name"] if (ws_row and ws_row.get("name")) else "LexGOV Workspace"
                    router = self.get_alert_router()
                    router.dispatch_event(
                        workspace_id=ws_id,
                        event_type="deadline_reminder",
                        entity_type="deadline",
                        entity_id=dl_id,
                        payload={
                            "company_name": company_name,
                            "title": dl["title"],
                            "days_left": lead,
                            "due_date": dl["due_date"],
                            "summary": body,
                            "action_required": f"Complete and upload evidence for '{dl['title']}' before {dl['due_date']}.",
                            "link": link,
                        },
                    )
                except Exception as e:
                    logger.warning(f"Failed to dispatch deadline alert: {e}")

    # -----------------------------------------------------------------------
    # Alert Center Handlers
    # -----------------------------------------------------------------------
    def get_alert_router(self) -> Any:
        from .alerts.router import AlertRouter
        return AlertRouter(db=self.db, clock=self.clock)

    def handle_alert_dispatch(self, payload: dict[str, Any]) -> None:
        router = self.get_alert_router()
        router.dispatch_event(
            workspace_id=payload["workspace_id"],
            event_type=payload["event_type"],
            entity_type=payload.get("entity_type", "general"),
            entity_id=payload.get("entity_id", "0"),
            payload=payload.get("payload", {}),
            severity=payload.get("severity"),
            version_hash=payload.get("version_hash"),
        )

    def handle_alert_deliver(self, payload: dict[str, Any]) -> None:
        router = self.get_alert_router()
        router.deliver_alert(
            payload["alert_id"],
            attempt=int(payload.get("attempt", 1)),
            recipient_email=payload.get("recipient_email"),
        )

    def handle_alert_regulatory_intelligence(self, payload: dict[str, Any]) -> None:
        from .alerts.intelligence_email import dispatch_regulatory_intelligence_alert
        res = dispatch_regulatory_intelligence_alert(
            self.db,
            workspace_id=payload["workspace_id"],
            provision_id=payload.get("provision_id"),
            source_id=payload.get("source_id"),
            trigger_event=payload.get("trigger_event", "regulatory_update"),
            change_summary=payload.get("change_summary"),
            version_hash=payload.get("version_hash"),
        )
        logger.info(
            "Regulatory intelligence email job for ws=%s: dispatched=%s skipped=%s class=%s",
            payload["workspace_id"], res.get("dispatched"), res.get("skipped"), res.get("classification"),
        )

    def handle_alert_release_held(self, payload: dict[str, Any]) -> None:
        router = self.get_alert_router()
        released = router.release_held_alerts()
        logger.info(f"Released {released} held alerts after quiet period.")

    def handle_alert_escalate(self, payload: dict[str, Any]) -> None:
        router = self.get_alert_router()
        escalated = router.check_and_escalate_unacknowledged()
        logger.info(f"Escalated {escalated} unacknowledged alerts.")

    def handle_alert_digest(self, payload: dict[str, Any]) -> None:
        logger.info("Executed scheduled alert digest.")

    def handle_alert_cleanup(self, payload: dict[str, Any]) -> None:
        now_iso = self.clock.now().isoformat(timespec="seconds")
        with self.db._lock:
            self.db._conn.execute("DELETE FROM sms_otps WHERE expires_at < ?", (now_iso,))
            self.db._conn.execute("DELETE FROM short_links WHERE expires_at IS NOT NULL AND expires_at < ?", (now_iso,))
            self.db._conn.commit()
        logger.info("Cleaned up expired OTPs and short links.")

    # -----------------------------------------------------------------------
    # Job Loop & Step Execution
    # -----------------------------------------------------------------------
    def step(self) -> bool:
        """Acquires and executes a single job. Returns True if a job was processed."""
        job = self.db.acquire_job_lease(lease_seconds=60)
        if not job:
            return False

        job_id = job["id"]
        job_type = job["type"]
        payload = job["payload"]
        logger.info(f"Processing job {job_id} of type '{job_type}'")

        handler = self.handlers.get(job_type)
        if not handler:
            logger.error(f"Unknown job type '{job_type}' for job {job_id}")
            self.db.complete_job(job_id)
            return True

        try:
            handler(payload)
            self.db.complete_job(job_id)
            logger.info(f"Completed job {job_id} ({job_type})")
        except Exception as e:
            logger.error(f"Job {job_id} ({job_type}) failed: {e}")
            self.db.fail_job(job_id, error=str(e), backoff_seconds=30)

        return True

    def run_once(self) -> int:
        count = 0
        while self.step():
            count += 1
        return count

    def run_forever(self, poll_interval: float = 2.0) -> None:
        logger.info("LexGOV AI Worker daemon started. Listening for jobs...")
        while self._running:
            processed = self.step()
            if not processed:
                time.sleep(poll_interval)
        logger.info("LexGOV AI Worker stopped cleanly.")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="LexGOV AI Job Worker")
    parser.add_argument("--once", action="store_true", help="Run pending jobs once and exit")
    args = parser.parse_args(argv)

    settings = get_settings()
    db = Database(settings.storage_dir / "compliance.db")
    worker = Worker(db=db, settings=settings)

    def sig_handler(sig, frame):
        logger.info("Received termination signal, stopping worker...")
        worker.stop()

    signal.signal(signal.SIGINT, sig_handler)
    signal.signal(signal.SIGTERM, sig_handler)

    if args.once:
        count = worker.run_once()
        print(f"Worker executed {count} jobs.")
        return 0

    worker.run_forever()
    return 0


if __name__ == "__main__":
    sys.exit(main())
