"""Markdown export of a Compliance Audit Report with full source verification traceability."""

from __future__ import annotations


def _quote(text: str) -> str:
    return "\n".join(f"> {line}" for line in (text or "").splitlines() or [""])


def _pct(value: object) -> str:
    try:
        return f"{round(float(value) * 100)}%"
    except (TypeError, ValueError):
        return "N/A"


def render_markdown(plan: dict, level: str = "advanced") -> str:
    lines = [
        f"# Compliance Audit Report: {plan['regulation']}",
        "",
    ]

    if plan.get("is_demo_regulation"):
        lines += [
            "> **DEMO / HYPOTHETICAL SCENARIO NOTICE:** This report benchmarks against illustrative sample data, "
            "NOT a verified official Bangladesh Gazette or NBR Statutory Regulatory Order (SRO). "
            "All findings require independent legal verification.",
            "",
        ]

    lines += [
        f"- **Organization:** {plan['company']}",
        f"- **SOP document:** {plan['document_name']}",
        f"- **Impact risk score:** {plan['impact_score']}/100",
        f"- **Urgency:** {plan['urgency'].upper()}",
        f"- **Regulation version hash:** `{plan['regulation_version_hash']}`",
        f"- **Generated:** {plan['created_at']} (model: {plan['model']})",
    ]

    gate = plan.get("human_review_gate_summary") or {}
    if gate:
        lines.append(
            f"- **Human Legal Review Gate:** `{gate.get('gate_status', 'MANDATORY_LEGAL_REVIEW_PENDING')}` "
            f"({gate.get('pending_legal_reviews', 0)} finding(s) pending counsel review)"
        )

    lines += [
        "",
        "## Regulatory change summary",
        "",
        plan["change_summary"],
        "",
    ]

    # Separate mandatory section: LEGAL SOURCE VERIFICATION SUMMARY
    summary = plan.get("legal_source_verification_summary") or {}
    if summary:
        lines += [
            "## LEGAL SOURCE VERIFICATION SUMMARY",
            "",
            "| Metric | Count |",
            "|---|---|",
            f"| Total legal references identified | {summary.get('total_legal_references', 0)} |",
            f"| Verified references | {summary.get('verified_references', 0)} |",
            f"| Partially verified references | {summary.get('partially_verified_references', 0)} |",
            f"| Unverified / Legal Verification Required | {summary.get('unverified_references', 0)} |",
            f"| Citation mismatches | {summary.get('citation_mismatches', 0)} |",
            f"| Outdated references | {summary.get('outdated_references', 0)} |",
            f"| Pending legal reviews | {summary.get('pending_legal_reviews', 0)} |",
            f"| Demo / hypothetical references | {summary.get('demo_or_hypothetical_references', 0)} |",
            "",
        ]

    lines += ["## 1. Compliance Findings & Legal Verification Status", ""]
    if not plan["findings"]:
        lines += ["No compliance gaps were identified.", ""]
    for i, f in enumerate(plan["findings"], 1):
        snippet_status = "NEEDS HUMAN REVIEW" if f.get("flagged_for_review") else "snippet matched"
        ver_status = f.get("verification_status", "LEGAL_VERIFICATION_REQUIRED")
        c = f["citation"]
        src = f.get("source_verification") or {}
        bd = f.get("confidence_breakdown") or {}
        review_req = "MANDATORY LEGAL REVIEW" if f.get("human_review_required", True) else "Not Required"
        review_status = f.get("human_review_status", "PENDING_LEGAL_REVIEW")

        lines += [
            f"### {i}. {f['issue']}",
            "",
            f"- **Finding ID:** `{f.get('id', f'FND-{i:03d}')}`",
            f"- **Finding Title:** {f['issue']}",
            f"- **Finding Description:** {f['explanation']}",
            f"- **Related SOP:** {f.get('related_sop_id') or plan['document_name']}",
            f"- **Related Regulatory Obligation:** {f.get('related_obligation_id') or f'OBL-{i:03d}'}",
            f"- **Supporting Legal Source:** {src.get('exact_legal_instrument_name') or c['source']} "
            f"(Authority: {src.get('issuing_authority') or 'Unknown'}; URL: {src.get('official_source_url') or 'Unavailable'})",
            f"- **Exact Provision:** {c['section']}",
            f"- **Verification Status:** **{ver_status}** (Quote match: {round(f['confidence'] * 100)}% — {snippet_status})",
            f"- **Applicability Assessment:** {f.get('applicability_assessment') or 'Confirm statutory applicability with counsel.'}",
            f"- **Risk Level:** {f['severity'].upper()} (Type: {f['issue_type']})",
            f"- **Recommended Action:** {f.get('recommended_action') or 'Verify applicable provision and update SOP.'}",
            f"- **Action Owner:** {f.get('action_owner') or 'UNASSIGNED — Assign Owner'} ({f.get('responsible_department') or 'Compliance & Operations'})",
            f"- **Human Review Requirement:** {review_req} (`{review_status}`)",
            "",
            "**Evidence Extract:**",
            "",
            _quote(c["text_snippet"]),
            "",
        ]

        if bd:
            lines += [
                "**Confidence Breakdown (Multi-Dimensional):**",
                "",
                f"- Source verification confidence: {_pct(bd.get('source_verification_confidence'))}",
                f"- Citation accuracy: {_pct(bd.get('citation_accuracy'))}",
                f"- Regulatory applicability confidence: {_pct(bd.get('regulatory_applicability_confidence'))}",
                f"- Legal interpretation confidence: {_pct(bd.get('legal_interpretation_confidence'))}",
                f"- Evidence completeness: {_pct(bd.get('evidence_completeness'))}",
                "",
            ]
            if bd.get("limitations"):
                lines += [f"- *Limitations:* {'; '.join(bd['limitations'])}", ""]

    # Conflicts section
    conflicts = plan.get("requirement_conflicts") or []
    if conflicts:
        lines += ["## Detected Requirement Conflicts", ""]
        for conf in conflicts:
            lines += [
                f"- **`{conf.get('conflict_id')}` ({conf.get('conflict_type')}):** {conf.get('topic')}",
                f"  - *Effective-date comparison:* {conf.get('effective_date_comparison')}",
                f"  - *Precedence note:* {conf.get('precedence_note')}",
            ]
        lines.append("")

    # Basic tier stops after findings and score summary
    if level == "basic":
        lines += ["", "---", "", f"*{plan['disclaimer']}*", ""]
        return "\n".join(lines)

    lines += ["## 2. Policy draft amendments", ""]
    redlines = plan.get("redline_amendments") or []
    if redlines:
        for amd in redlines:
            lines += [
                f"### {amd.get('amendment_id')} — {amd.get('clause_reference')} (`{amd.get('human_legal_review_status')}`)",
                "",
                f"- **Source / Legal Basis:** {amd.get('legal_basis')}",
                f"- **Impacted Department:** {amd.get('impacted_department')}",
                f"- **Approval Requirement:** {amd.get('approval_requirement')}",
                f"- **Original Wording:** {amd.get('original_wording')}",
                f"- **Proposed Wording:** {amd.get('proposed_wording')}",
                "",
            ]
            sem_issues = amd.get("semantic_issues") or []
            if sem_issues:
                lines.append("**Semantic Validation Warnings:**")
                for si in sem_issues:
                    lines.append(f"- [{si.get('severity', 'medium').upper()}] `{si.get('issue_type')}`: {si.get('description')}")
                lines.append("")
    else:
        lines += [f"{i}. {d}" for i, d in enumerate(plan.get("policy_draft", []), 1)] or ["None required."]

    if level in ("on", "advanced"):
        lines += ["", "## 3. Technical and operational fixes", ""]
        lines += [f"- [ ] {fix}" for fix in plan.get("technical_fixes", [])] or ["None required."]

        actions = plan.get("corrective_actions") or []
        if actions:
            lines += [
                "",
                "## 4. Structured Corrective Action Plan",
                "",
                "| Action ID | Finding | Risk | Owner / Dept | Deadline Type | Target Date | Required Evidence | Status |",
                "|---|---|---|---|---|---|---|---|",
            ]
            for a in actions:
                lines.append(
                    f"| `{a.get('action_id')}` | {a.get('related_finding_id')} | {str(a.get('risk_level', '')).upper()} "
                    f"| {a.get('action_owner')} ({a.get('responsible_department')}) | `{a.get('deadline_type')}` "
                    f"| {a.get('target_completion_date') or 'Not set'} | {a.get('required_evidence')} | `{a.get('status')}` |"
                )

    limitations = plan.get("limitations") or []
    if limitations:
        lines += ["", "## Limitations & Verification Requirements", ""]
        lines += [f"- {lim}" for lim in limitations]

    lines += ["", "---", "", f"*{plan['disclaimer']}*", ""]
    return "\n".join(lines)
