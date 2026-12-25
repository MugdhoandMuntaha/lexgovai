'use client';

import React, { useState } from 'react';
import Link from 'next/link';
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  ExternalLink,
  FileText,
  GitCompare,
  Scale,
  Send,
  ShieldAlert,
  ShieldCheck,
} from 'lucide-react';
import { submitMonitoringReview } from '@/lib/api';

/* eslint-disable @typescript-eslint/no-explicit-any */

interface Props {
  initialItem: Record<string, any>;
}

function fmtTs(iso?: string | null): string {
  if (!iso) return 'Not available';
  try {
    return `${new Date(iso).toLocaleString('en-GB', {
      timeZone: 'Asia/Dhaka',
      year: 'numeric',
      month: 'short',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
    })} BST`;
  } catch {
    return iso;
  }
}

export function RegulatoryItemClient({ initialItem }: Props) {
  const [item, setItem] = useState<Record<string, any>>(initialItem);
  const [reviewAction, setReviewAction] = useState<string>('flag_legal_review');
  const [reviewNote, setReviewNote] = useState<string>('');
  const [submitting, setSubmitting] = useState(false);
  const [reviewMsg, setReviewMsg] = useState<string | null>(null);
  const [reviewErr, setReviewErr] = useState<string | null>(null);

  const ov = item.overview || {};
  const src = item.original_source || {};
  const legalText = item.exact_legal_text || {};
  const exp = item.explanation || {};
  const app = item.applicability_assessment || {};
  const mappings: any[] = item.sop_mappings || [];
  const controls: any[] = item.existing_controls || [];
  const vulns: any[] = item.vulnerabilities || [];
  const priority = item.priority_assessment || {};
  const actions: any[] = item.corrective_actions || [];
  const evidence: string[] = item.required_evidence || [];
  const verDetails = item.verification_details || {};
  const confDims: Record<string, { status: string; note: string }> = verDetails.confidence_dimensions || {};
  const changeImpact = item.change_impact || {};
  const history: any[] = item.review_history || [];

  const handleSubmitReview = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!reviewNote.trim()) {
      setReviewErr('Please enter a written rationale for the audit log.');
      return;
    }
    setSubmitting(true);
    setReviewErr(null);
    setReviewMsg(null);
    try {
      const res = await submitMonitoringReview(item.source_id, reviewAction, reviewNote.trim());
      setItem((prev) => ({
        ...prev,
        review_history: [res.review_event, ...(prev.review_history || [])],
      }));
      setReviewNote('');
      setReviewMsg('Review decision recorded in the append-only legal audit log.');
    } catch (err) {
      setReviewErr(err instanceof Error ? err.message : 'Failed to submit review decision.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto max-w-6xl space-y-6 py-4 sm:py-6">
      <Link
        href="/monitoring"
        className="inline-flex items-center gap-2 text-xs font-semibold text-slate-600 hover:text-[#0d6e6e]"
      >
        <ArrowLeft className="h-4 w-4" />
        <span>Back to Compliance Impact Center</span>
      </Link>

      {/* Demo / Mismatch Alert Banner */}
      {(item.is_demo_benchmark || src.error_details) && (
        <div className="rounded-2xl border border-amber-300 bg-amber-50 p-4 flex items-start gap-3 text-xs text-amber-900">
          <AlertTriangle className="h-5 w-5 shrink-0 text-amber-600 mt-0.5" />
          <div className="space-y-1">
            {item.is_demo_benchmark && (
              <p>
                <strong>DEMO / HYPOTHETICAL BENCHMARK:</strong> The stored comparison text is illustrative sample data,
                NOT a verified official Gazette SRO clause. Inspect the official portal below and obtain legal review before acting.
              </p>
            )}
            {src.error_details && (
              <p>
                <strong>Source Check Note:</strong> {src.error_details}
              </p>
            )}
          </div>
        </div>
      )}

      {/* 1. Regulatory Overview */}
      <section className="rounded-[24px] border border-[#dce9e7] bg-white p-6 sm:p-8 shadow-2xs space-y-5">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="space-y-2 max-w-3xl">
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded-full border border-[#c7dfdd] bg-[#e8f5f4] px-3 py-0.5 text-[11px] font-semibold text-[#0d6e6e]">
                1. Regulatory Overview
              </span>
              <span className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-0.5 text-[11px] font-semibold text-slate-700">
                {ov.sector}
              </span>
              <span
                className={`rounded-full border px-2.5 py-0.5 text-[11px] font-bold ${
                  priority.priority === 'CRITICAL'
                    ? 'border-rose-300 bg-rose-50 text-rose-800'
                    : priority.priority === 'HIGH'
                    ? 'border-amber-300 bg-amber-50 text-amber-900'
                    : 'border-[#c7dfdd] bg-[#f4fafa] text-[#0d6e6e]'
                }`}
              >
                Priority: {priority.priority}
              </span>
            </div>
            <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-slate-900">
              {ov.title}
            </h1>
            <p className="text-sm text-slate-600 leading-relaxed">{ov.description}</p>
          </div>

          {src.official_source_url && (
            <a
              href={src.official_source_url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex h-11 shrink-0 items-center gap-2 rounded-full bg-[#0d6e6e] hover:bg-[#0a5959] px-5 text-xs font-semibold text-white shadow-xs transition-colors"
            >
              <span>Inspect Official Source</span>
              <ExternalLink className="h-3.5 w-3.5" />
            </a>
          )}
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 pt-2">
          {[
            { label: 'Obligations', value: ov.obligations_count ?? 0 },
            { label: 'Related SOPs', value: ov.related_sops_count ?? 0 },
            { label: 'Findings / Gaps', value: ov.vulnerabilities_count ?? 0 },
            { label: 'Applicability', value: String(ov.applicability || 'REVIEW').split('—')[0].trim() },
          ].map((k) => (
            <div key={k.label} className="rounded-2xl border border-[#e3efee] bg-[#f8fbfb] p-3.5">
              <div className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">{k.label}</div>
              <div className="mt-1 text-sm font-bold text-slate-900">{k.value}</div>
            </div>
          ))}
        </div>
      </section>

      {/* 2. Original Government Source */}
      <section className="rounded-[24px] border border-[#dce9e7] bg-white p-6 sm:p-7 shadow-2xs space-y-4">
        <div className="flex items-center gap-2 text-base font-bold text-slate-900">
          <ShieldCheck className="h-5 w-5 text-[#0d6e6e]" />
          <h2>2. Original Government Source &amp; Traceability</h2>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-x-8 gap-y-2.5 text-xs">
          {[
            ['Official Authority', src.official_source_authority],
            ['Identity Type', src.document_identity_type || 'UNSPECIFIED'],
            ['Official Source Portal', src.official_source_portal || 'Not separately configured'],
            ['Specific Legal Document', src.exact_legal_instrument_title],
            ['Retrieved Document Title', src.retrieved_document_title || 'Not fetched yet'],
            ['Document / SRO Number', src.document_number],
            ['Relevant Provision', src.relevant_provision],
            ['Publication Date', src.publication_date || 'Not yet verified'],
            ['Effective Date', src.effective_date || 'Not yet verified'],
            ['Amendment Status', src.amendment_status || 'unknown'],
            ['HTTP Status', src.http_response_status ? `HTTP ${src.http_response_status}` : 'Not fetched yet'],
            ['Last Verified Fetch', fmtTs(src.last_successful_fetch)],
            ['Document Version', src.document_version || 'No verified version'],
            ['Content Hash', src.content_hash ? `sha256:${String(src.content_hash).slice(0, 16)}` : 'Unavailable'],
            ['Access Status', src.source_accessible ? 'Accessible' : 'Limited / Unverified'],
          ].map(([label, val]) => (
            <div key={String(label)} className="flex items-start justify-between gap-4 border-b border-slate-100 py-2">
              <span className="text-slate-500 shrink-0">{label}</span>
              <span className="font-medium text-slate-900 text-right break-all">{String(val)}</span>
            </div>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-3 pt-1 text-xs">
          {src.official_source_url && (
            <a
              href={src.official_source_url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1.5 font-mono text-[#0d6e6e] underline"
            >
              <span>Official Source URL: {src.official_source_url}</span>
              <ExternalLink className="h-3 w-3" />
            </a>
          )}
          {src.direct_document_url && src.direct_document_url !== src.official_source_url && (
            <a
              href={src.direct_document_url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1.5 font-mono text-[#0d6e6e] underline"
            >
              <span>Direct Document URL: {src.direct_document_url}</span>
              <ExternalLink className="h-3 w-3" />
            </a>
          )}
        </div>
      </section>

      {/* 3. Exact Legal Text (Strictly Separated!) */}
      <section className="rounded-[24px] border border-[#dce9e7] bg-white p-6 sm:p-7 shadow-2xs space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2 text-base font-bold text-slate-900">
            <FileText className="h-5 w-5 text-[#0d6e6e]" />
            <h2>3. Exact Legal Text (Separated from AI Explanation)</h2>
          </div>
          <span
            className={`rounded-full border px-2.5 py-0.5 text-[10px] font-bold ${
              legalText.is_sample_demo_text
                ? 'border-amber-300 bg-amber-50 text-amber-900'
                : 'border-[#c7dfdd] bg-[#e8f5f4] text-[#0d6e6e]'
            }`}
          >
            {legalText.is_sample_demo_text ? 'DEMO / HYPOTHETICAL TEXT' : 'REFERENCE EXTRACT'}
          </span>
        </div>
        <p className="text-[11px] text-slate-500">{legalText.source_note}</p>
        {legalText.is_sample_demo_text ? (
          <div className="rounded-2xl border border-amber-300 bg-amber-50 p-4 text-xs text-amber-900 space-y-2">
            <p className="font-bold">
              Legal requirement not yet verified — professional review required.
            </p>
            <p>
              Hypothetical sample text is intentionally withheld from statutory requirement displays so it cannot be mistaken for enacted law.
            </p>
          </div>
        ) : (
          <pre className="max-h-80 overflow-y-auto whitespace-pre-wrap rounded-2xl border border-slate-200 bg-slate-50 p-4 font-mono text-xs leading-relaxed text-slate-800">
            {legalText.text || 'No legal text extract is stored yet. Open the official government URL above.'}
          </pre>
        )}
      </section>

      {/* 4, 5, 6. Plain-Language Explanation (A–J) */}
      <section className="rounded-[24px] border border-[#dce9e7] bg-white p-6 sm:p-7 shadow-2xs space-y-4">
        <div className="flex items-center gap-2 text-base font-bold text-slate-900">
          <Scale className="h-5 w-5 text-[#0d6e6e]" />
          <h2>4–6. Structured Explanation, Why Identified &amp; Business Relevance</h2>
        </div>
        <p className="text-[11px] text-slate-500">
          Assistive plain-language interpretation only — never treat this section as binding legal text.
        </p>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
          {[
            ['A. What the regulation says', exp.A_what_regulation_says],
            ['B. Plain-language explanation', exp.B_plain_language_explanation],
            ['D. Who must comply', exp.D_who_must_comply],
            ['E. Conditions for applicability', exp.E_conditions_for_applicability],
            ['F. Why LexGOV AI identified it', exp.F_why_lexgov_identified_it],
            ['G. Why it matters to this company', exp.G_why_it_matters_to_company],
            ['H. Consequences if unfulfilled', exp.H_consequences_if_unfulfilled],
          ].map(([title, content]) => (
            <div key={String(title)} className="rounded-2xl border border-slate-100 bg-[#f8fbfb] p-4 space-y-1.5">
              <div className="font-bold text-[#0d6e6e]">{title}</div>
              <p className="text-slate-700 leading-relaxed">{String(content || '—')}</p>
            </div>
          ))}

          <div className="rounded-2xl border border-slate-100 bg-[#f8fbfb] p-4 space-y-1.5">
            <div className="font-bold text-[#0d6e6e]">C. What the company is required to do</div>
            <ul className="list-disc pl-4 space-y-1 text-slate-700">
              {(exp.C_what_company_must_do || []).map((o: string, i: number) => (
                <li key={i}>{o}</li>
              ))}
            </ul>
          </div>

          <div className="rounded-2xl border border-amber-200 bg-amber-50/70 p-4 space-y-1.5">
            <div className="font-bold text-amber-900">I. Information still missing</div>
            <ul className="list-disc pl-4 space-y-1 text-amber-900">
              {(exp.I_information_still_missing || []).map((o: string, i: number) => (
                <li key={i}>{o}</li>
              ))}
            </ul>
          </div>

          <div className="rounded-2xl border border-rose-200 bg-rose-50/70 p-4 space-y-1.5">
            <div className="font-bold text-rose-900">J. Requires professional legal verification</div>
            <ul className="list-disc pl-4 space-y-1 text-rose-900">
              {(exp.J_requires_professional_legal_verification || []).map((o: string, i: number) => (
                <li key={i}>{o}</li>
              ))}
            </ul>
          </div>
        </div>
      </section>

      {/* 7. Applicability Assessment */}
      <section className="rounded-[24px] border border-[#dce9e7] bg-white p-6 sm:p-7 shadow-2xs space-y-3">
        <h2 className="text-base font-bold text-slate-900">7. Applicability Assessment</h2>
        <div className="inline-flex rounded-full border border-amber-300 bg-amber-50 px-3 py-1 text-xs font-bold text-amber-900">
          {app.classification}
        </div>
        <p className="text-xs text-slate-700 leading-relaxed">{app.rationale}</p>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-1 text-xs">
          <div className="rounded-xl border border-slate-100 bg-slate-50 p-3.5">
            <div className="font-semibold text-slate-800 mb-1">Supporting Facts</div>
            <ul className="list-disc pl-4 space-y-1 text-slate-600">
              {(app.supporting_facts || []).map((f: string, i: number) => (
                <li key={i}>{f}</li>
              ))}
            </ul>
          </div>
          <div className="rounded-xl border border-slate-100 bg-slate-50 p-3.5">
            <div className="font-semibold text-slate-800 mb-1">Missing Company Inputs</div>
            <ul className="list-disc pl-4 space-y-1 text-slate-600">
              {(app.missing_company_inputs || []).map((f: string, i: number) => (
                <li key={i}>{f}</li>
              ))}
            </ul>
          </div>
        </div>
      </section>

      {/* 8 & 9. Related SOPs & Existing Controls */}
      <section className="rounded-[24px] border border-[#dce9e7] bg-white p-6 sm:p-7 shadow-2xs space-y-4">
        <h2 className="text-base font-bold text-slate-900">8–9. Related SOPs, Procedure Chain &amp; Existing Controls</h2>
        {mappings.length === 0 ? (
          <p className="text-xs text-slate-500">
            No matching SOP procedure was mapped yet. Upload your SOPs on <Link href="/upload" className="text-[#0d6e6e] underline font-semibold">/upload</Link> to enable semantic SOP mapping.
          </p>
        ) : (
          <div className="space-y-3">
            {mappings.map((m) => (
              <div key={m.mapping_id} className="rounded-2xl border border-[#e3efee] bg-[#f8fbfb] p-4 space-y-2 text-xs">
                <div className="flex flex-wrap items-center gap-2 font-semibold text-slate-900">
                  <span className="font-mono text-[10px] rounded bg-white border border-slate-200 px-1.5 py-0.5 text-[#0d6e6e]">{m.obligation_id}</span>
                  <span>→</span>
                  <span>{m.sop_name}</span>
                  <span>→</span>
                  <span className="text-[#0d6e6e]">{m.sop_section}</span>
                </div>
                <p className="text-slate-700"><strong>Requirement:</strong> {m.legal_requirement}</p>
                <p className="text-slate-600"><strong>Existing Control:</strong> {m.existing_control}</p>
                <p className="text-slate-600"><strong>Why Related:</strong> {m.why_related}</p>
                <p className="text-[#0d6e6e]"><strong>Required Action:</strong> {m.required_action}</p>
              </div>
            ))}
          </div>
        )}
        {controls.length > 0 && (
          <div className="text-[11px] text-slate-500">
            Controls reviewed: {controls.length} mapped procedure reference(s) (human verification pending).
          </div>
        )}
      </section>

      {/* 10. Detected Vulnerabilities */}
      <section className="rounded-[24px] border border-[#dce9e7] bg-white p-6 sm:p-7 shadow-2xs space-y-4">
        <div className="flex items-center gap-2 text-base font-bold text-slate-900">
          <ShieldAlert className="h-5 w-5 text-amber-600" />
          <h2>10. Detected Compliance Vulnerabilities &amp; Evidence Gaps</h2>
        </div>
        <div className="space-y-3">
          {vulns.map((v) => (
            <div key={v.vulnerability_id} className="rounded-2xl border border-slate-200 bg-white p-4 space-y-2 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-mono text-[10px] font-bold text-slate-500">{v.vulnerability_id}</span>
                  <span className="rounded-full border border-slate-200 bg-slate-50 px-2 py-0.5 text-[10px] font-semibold">{v.category}</span>
                  <span className="rounded-full border border-amber-200 bg-amber-50 px-2 py-0.5 text-[10px] font-bold text-amber-900 uppercase">{v.severity}</span>
                </div>
                <span className="rounded-full border border-amber-300 bg-amber-50 px-2.5 py-0.5 text-[10px] font-bold text-amber-900">
                  {v.status}
                </span>
              </div>
              <div className="font-bold text-slate-900">{v.title}</div>
              <p className="text-slate-600">{v.description}</p>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-2 text-[11px] text-slate-600 pt-1">
                <div><strong>Classification:</strong> {v.finding_classification || v.category}</div>
                <div><strong>Affected provision:</strong> {v.affected_provision || v.related_legal_provision}</div>
                <div><strong>Affected SOP &amp; section:</strong> {v.affected_sop_and_section || v.related_procedure_step}</div>
                <div><strong>Severity rationale:</strong> {v.severity_rationale || '—'}</div>
                <div><strong>Evidence reviewed:</strong> {v.evidence_reviewed}</div>
                <div><strong>Missing evidence:</strong> {v.missing_evidence}</div>
                <div><strong>Owner / Reviewer:</strong> {v.responsible_role} / {v.reviewer}</div>
                <div><strong>Required next action:</strong> {v.recommended_action}</div>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* 11. Risk & Priority Assessment */}
      <section className="rounded-[24px] border border-[#dce9e7] bg-white p-6 sm:p-7 shadow-2xs space-y-3">
        <h2 className="text-base font-bold text-slate-900">11. Risk &amp; Priority Assessment</h2>
        <div className="flex flex-wrap items-center gap-3 text-xs">
          <span className="rounded-full bg-[#0d6e6e] px-3 py-1 font-bold text-white">{priority.priority}</span>
          <span className="text-slate-700">{priority.justification}</span>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3 pt-2 text-[11px]">
          {Object.entries(priority.factors || {}).map(([k, v]) => (
            <div key={k} className="rounded-xl border border-slate-100 bg-slate-50 p-3">
              <div className="font-semibold text-slate-800 capitalize">{k.replace(/_/g, ' ')}</div>
              <div className="text-slate-600 mt-0.5">{String(v)}</div>
            </div>
          ))}
        </div>
      </section>

      {/* 12 & 13. Recommended Corrective Actions & Required Evidence */}
      <section className="rounded-[24px] border border-[#dce9e7] bg-white p-6 sm:p-7 shadow-2xs space-y-4">
        <h2 className="text-base font-bold text-slate-900">12–13. SME Corrective Actions &amp; Required Evidence</h2>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[720px] text-left text-xs border-collapse">
            <thead>
              <tr className="border-b border-slate-200 text-[10px] uppercase tracking-wider text-slate-500">
                <th className="py-2 pr-3">ID</th>
                <th className="py-2 pr-3">Required Action</th>
                <th className="py-2 pr-3">SME Role / Approver</th>
                <th className="py-2 pr-3">Deadline Guidance</th>
                <th className="py-2">Required Evidence</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {actions.map((a) => (
                <tr key={a.action_id} className="align-top">
                  <td className="py-3 pr-3 font-mono text-[11px]">{a.action_id}</td>
                  <td className="py-3 pr-3 font-medium text-slate-900 max-w-xs">{a.required_action}</td>
                  <td className="py-3 pr-3 text-[11px] text-slate-600">
                    <div>Owner: <strong className="text-slate-800">{a.responsible_role}</strong></div>
                    <div>Approver: {a.approval_authority}</div>
                  </td>
                  <td className="py-3 pr-3 text-[11px] text-slate-600">
                    <div>Statutory: {a.statutory_deadline || 'Unverified'}</div>
                    <div className="text-slate-500">{a.internal_target_deadline}</div>
                  </td>
                  <td className="py-3 text-[11px] text-slate-600 max-w-xs">{a.required_evidence}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="rounded-xl border border-[#e3efee] bg-[#f8fbfb] p-4 text-xs">
          <div className="font-semibold text-slate-900 mb-1.5">Consolidated Required Evidence Checklist</div>
          <ul className="list-disc pl-4 space-y-1 text-slate-600">
            {evidence.map((ev, i) => (
              <li key={i}>{ev}</li>
            ))}
          </ul>
        </div>
      </section>

      {/* Change Impact Diff (if versions exist) */}
      {changeImpact.changed_lines && changeImpact.changed_lines.length > 0 && (
        <section className="rounded-[24px] border border-[#dce9e7] bg-white p-6 sm:p-7 shadow-2xs space-y-3">
          <div className="flex items-center gap-2 text-base font-bold text-slate-900">
            <GitCompare className="h-5 w-5 text-[#0d6e6e]" />
            <h2>Regulatory Change Diff ({changeImpact.previous_version} → {changeImpact.current_version})</h2>
          </div>
          <div className="space-y-1 rounded-2xl border border-slate-200 bg-slate-50 p-4 font-mono text-[11px] max-h-64 overflow-y-auto">
            {changeImpact.changed_lines.map((line: any, idx: number) => (
              <div
                key={idx}
                className={
                  line.op === 'added'
                    ? 'bg-emerald-50 text-emerald-900 px-2 py-0.5 rounded'
                    : 'bg-rose-50 text-rose-900 px-2 py-0.5 rounded line-through'
                }
              >
                {line.op === 'added' ? '+ ' : '- '}
                {line.text}
              </div>
            ))}
          </div>
        </section>
      )}

      {/* 14. Legal Verification Details (8-Dimension Confidence Separation) */}
      <section className="rounded-[24px] border border-[#dce9e7] bg-white p-6 sm:p-7 shadow-2xs space-y-4">
        <h2 className="text-base font-bold text-slate-900">14. Source &amp; AI Confidence Separation (8 Dimensions)</h2>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
          {Object.entries(confDims).map(([k, info]) => (
            <div key={k} className="rounded-xl border border-slate-200 bg-slate-50 p-3.5 space-y-1">
              <div className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">
                {k.replace(/_/g, ' ')}
              </div>
              <div className="font-mono text-[11px] font-bold text-slate-900">{info.status}</div>
              <p className="text-[11px] text-slate-500 leading-snug">{info.note}</p>
            </div>
          ))}
        </div>
        <ul className="list-disc pl-4 text-[11px] text-slate-500 space-y-1">
          {(verDetails.limitations || []).map((lim: string, i: number) => (
            <li key={i}>{lim}</li>
          ))}
        </ul>
      </section>

      {/* 15. Review & Approval History + Challenge False Positive Form */}
      <section className="rounded-[24px] border border-[#dce9e7] bg-white p-6 sm:p-7 shadow-2xs space-y-5">
        <h2 className="text-base font-bold text-slate-900">15. Review &amp; Approval History (Challenge False Positives)</h2>

        <form onSubmit={handleSubmitReview} className="rounded-2xl border border-[#e3efee] bg-[#f8fbfb] p-4 space-y-3 text-xs">
          <div className="font-semibold text-slate-800">Record Review Decision / Challenge False Positive</div>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            <select
              value={reviewAction}
              onChange={(e) => setReviewAction(e.target.value)}
              className="h-10 rounded-xl border border-slate-300 bg-white px-3 text-xs font-medium text-slate-900 outline-none focus:border-[#0d6e6e]"
            >
              <option value="challenge_false_positive">Challenge False Positive</option>
              <option value="flag_legal_review">Flag for External Legal Counsel</option>
              <option value="request_evidence">Request Additional Evidence</option>
              <option value="confirm_applicable">Confirm Applicable</option>
              <option value="mark_not_applicable">Mark Not Applicable</option>
            </select>
            <input
              type="text"
              value={reviewNote}
              onChange={(e) => setReviewNote(e.target.value)}
              placeholder="Written rationale (required for audit log)..."
              className="md:col-span-2 h-10 rounded-xl border border-slate-300 bg-white px-3 text-xs text-slate-900 outline-none focus:border-[#0d6e6e]"
            />
          </div>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              {reviewMsg && (
                <span className="inline-flex items-center gap-1 text-[#0d6e6e] font-semibold">
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  {reviewMsg}
                </span>
              )}
              {reviewErr && <span className="text-rose-700 font-medium">{reviewErr}</span>}
            </div>
            <button
              type="submit"
              disabled={submitting}
              className="inline-flex h-9 items-center gap-1.5 rounded-full bg-[#0d6e6e] hover:bg-[#0a5959] px-5 text-xs font-semibold text-white disabled:opacity-50"
            >
              <Send className="h-3.5 w-3.5" />
              <span>{submitting ? 'Logging...' : 'Log Review Decision'}</span>
            </button>
          </div>
        </form>

        <div className="divide-y divide-slate-100 text-xs">
          {history.length === 0 ? (
            <p className="text-slate-500 py-2">No review or polling audit events logged yet.</p>
          ) : (
            history.map((h) => (
              <div key={h.id} className="py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                <div className="space-y-0.5">
                  <div className="font-semibold text-slate-900">
                    {h.event_type}{' '}
                    <span className="ml-1 rounded-full bg-slate-100 px-2 py-0.5 font-mono text-[10px] text-slate-700">
                      {h.verification_status}
                    </span>
                  </div>
                  <div className="text-[11px] text-slate-600">
                    {h.details?.note ||
                      (h.details?.http_response_status
                        ? `HTTP ${h.details.http_response_status} · change=${h.details.change_status} · title=${h.details.retrieved_document_title || 'N/A'}`
                        : '')}
                  </div>
                </div>
                <div className="text-[11px] font-mono text-slate-400 shrink-0">
                  {fmtTs(h.created_at)}
                </div>
              </div>
            ))
          )}
        </div>
      </section>
    </div>
  );
}
