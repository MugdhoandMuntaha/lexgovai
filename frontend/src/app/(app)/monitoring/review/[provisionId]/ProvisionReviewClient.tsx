'use client';

import React, { useState } from 'react';
import Link from 'next/link';
import {
  ArrowLeft,
  CheckCircle2,
  ExternalLink,
  FileText,
  History,
  ShieldCheck,
} from 'lucide-react';
import {
  getProvisionDetail,
  recordComplianceEvidence,
  reviewProvisionFull,
  updateVerifiedCorrectiveAction,
} from '@/lib/api';

/* eslint-disable @typescript-eslint/no-explicit-any */

interface Props {
  initialData: Record<string, any>;
}

function fmtTs(iso?: string | null): string {
  if (!iso) return '—';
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

export function ProvisionReviewClient({ initialData }: Props) {
  const [data, setData] = useState<Record<string, any>>(initialData);
  const prov = data.provision || {};
  const intel = data.intelligence || {};
  const reviewLogs: any[] = data.review_logs || [];
  const auditLogs: any[] = data.audit_logs || [];
  const persistedActions: any[] = data.corrective_actions || [];
  const findings: any[] = intel.E_compliance_findings || [];
  const chain: any[] = intel.traceability_chain || [];

  const [sectionNumber, setSectionNumber] = useState<string>(prov.section_number || '');
  const [subsectionNumber, setSubsectionNumber] = useState<string>(prov.subsection_number || '');
  const [clauseNumber, setClauseNumber] = useState<string>(prov.clause_number || '');
  const [amendmentStatus, setAmendmentStatus] = useState<string>(prov.amendment_status || 'UNKNOWN');
  const [inForceStatus, setInForceStatus] = useState<string>(prov.in_force_status || 'UNKNOWN');
  const [effectiveDate, setEffectiveDate] = useState<string>(prov.effective_date || '');
  const [supersededBy, setSupersededBy] = useState<string>(prov.superseded_by_provision_id || '');
  const [correctedText, setCorrectedText] = useState<string>(prov.corrected_text || '');
  const [docIdVerified, setDocIdVerified] = useState(false);
  const [provNumVerified, setProvNumVerified] = useState(false);
  const [extConfirmed, setExtConfirmed] = useState(false);
  const [reviewNote, setReviewNote] = useState('');
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ kind: 'ok' | 'err'; text: string } | null>(null);

  const [evStatus, setEvStatus] = useState('EVIDENCE REQUIRED');
  const [evNote, setEvNote] = useState('');
  const [evFindingId, setEvFindingId] = useState<string>(findings[0]?.finding_id || '');
  const [caNote, setCaNote] = useState('');

  const reload = async () => {
    const fresh = await getProvisionDetail(prov.id);
    setData(fresh);
  };

  const handleReview = async (targetStatus: string) => {
    if (!reviewNote.trim()) {
      setMsg({ kind: 'err', text: 'A written review rationale is required for the audit log.' });
      return;
    }
    setBusy(true);
    setMsg(null);
    try {
      await reviewProvisionFull(prov.id, {
        review_status: targetStatus,
        note: reviewNote.trim(),
        document_identity_verified: docIdVerified,
        provision_number_verified: provNumVerified,
        extraction_confirmed: extConfirmed,
        corrected_text: correctedText.trim() || undefined,
        section_number: sectionNumber.trim() || undefined,
        subsection_number: subsectionNumber.trim() || undefined,
        clause_number: clauseNumber.trim() || undefined,
        amendment_status: amendmentStatus,
        in_force_status: inForceStatus,
        effective_date: effectiveDate.trim() || undefined,
        superseded_by_provision_id: supersededBy.trim() || undefined,
      });
      await reload();
      setReviewNote('');
      setMsg({ kind: 'ok', text: `Provision saved with status ${targetStatus}. Audit trail updated.` });
    } catch (err) {
      setMsg({ kind: 'err', text: err instanceof Error ? err.message : 'Failed to save review.' });
    } finally {
      setBusy(false);
    }
  };

  const handleEvidenceSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!evFindingId || !evNote.trim()) return;
    setBusy(true);
    setMsg(null);
    try {
      await recordComplianceEvidence(prov.id, {
        finding_id: evFindingId,
        evidence_status: evStatus,
        evidence_note: evNote.trim(),
      });
      await reload();
      setEvNote('');
      setMsg({ kind: 'ok', text: `Evidence status for ${evFindingId} recorded as ${evStatus}.` });
    } catch (err) {
      setMsg({ kind: 'err', text: err instanceof Error ? err.message : 'Failed to record evidence.' });
    } finally {
      setBusy(false);
    }
  };

  const handleActionUpdate = async (actionId: string, nextStatus: string) => {
    if (!caNote.trim()) {
      setMsg({ kind: 'err', text: 'Enter an action note before updating corrective action status.' });
      return;
    }
    setBusy(true);
    setMsg(null);
    try {
      await updateVerifiedCorrectiveAction(actionId, { status: nextStatus, note: caNote.trim() });
      await reload();
      setCaNote('');
      setMsg({ kind: 'ok', text: `Corrective action ${actionId} updated to ${nextStatus}.` });
    } catch (err) {
      setMsg({ kind: 'err', text: err instanceof Error ? err.message : 'Failed to update action.' });
    } finally {
      setBusy(false);
    }
  };

  const fileUrl = `/api/monitoring/acquired-documents/${encodeURIComponent(prov.document_id)}/file`;

  return (
    <div className="mx-auto max-w-[1440px] space-y-6 py-4 sm:py-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link
          href="/monitoring"
          className="inline-flex items-center gap-2 text-xs font-semibold text-slate-600 hover:text-[#0d6e6e]"
        >
          <ArrowLeft className="h-4 w-4" />
          <span>Back to Regulatory Intelligence</span>
        </Link>
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <span className="rounded-full border border-[#c7dfdd] bg-[#e8f5f4] px-3 py-1 font-bold text-[#0d6e6e]">
            {prov.review_status}
          </span>
          <span className="font-mono text-[11px] text-slate-500">{prov.id}</span>
        </div>
      </div>

      {/* Header */}
      <div className="rounded-2xl border border-[#dce9e7] bg-white p-6 space-y-2">
        <h1 className="text-xl sm:text-2xl font-extrabold text-slate-900">
          Legal Review Workspace — {prov.section_number || 'Unnumbered Provision'}
          {prov.heading ? ` · ${prov.heading}` : ''}
        </h1>
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-slate-600">
          <span>Document: <strong className="text-slate-900">{prov.document_title}</strong></span>
          {prov.document_number && <span>No.: <strong className="text-slate-900">{prov.document_number}</strong></span>}
          <span>Authority: <strong className="text-slate-900">{prov.issuing_authority}</strong></span>
          <a href={prov.doc_final_url || prov.source_url} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 font-mono text-[#0d6e6e] hover:underline">
            <span>Official URL</span>
            <ExternalLink className="h-3 w-3" />
          </a>
        </div>
      </div>

      {msg && (
        <div
          className={`rounded-2xl border px-4 py-3 text-xs font-medium ${
            msg.kind === 'ok'
              ? 'border-[#b7d6d4] bg-[#e8f5f4] text-[#0d6e6e]'
              : 'border-rose-200 bg-rose-50 text-rose-800'
          }`}
        >
          {msg.text}
        </div>
      )}

      {/* Side-by-Side Original Document & Extracted Text / Review Form */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-6 items-start">
        {/* LEFT: Original Preserved Document Viewer */}
        <div className="rounded-2xl border border-[#dce9e7] bg-white overflow-hidden">
          <div className="px-4 py-3 border-b border-[#dce9e7] bg-[#f6fbfa] flex items-center justify-between text-xs">
            <span className="inline-flex items-center gap-2 font-bold text-slate-900">
              <FileText className="h-4 w-4 text-[#0d6e6e]" />
              <span>Original Preserved Document ({String(prov.file_format || 'file').toUpperCase()})</span>
            </span>
            <a href={fileUrl} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 font-semibold text-[#0d6e6e] hover:underline">
              <span>Open Fullscreen</span>
              <ExternalLink className="h-3 w-3" />
            </a>
          </div>
          <iframe
            src={fileUrl}
            title="Original government document"
            className="w-full h-[680px] bg-slate-50"
          />
          <div className="px-4 py-2.5 border-t border-slate-100 text-[10px] font-mono text-slate-500 flex flex-wrap justify-between gap-2">
            <span>sha256:{String(prov.sha256_hash || '').slice(0, 24)}</span>
            <span>p.{prov.page_number} · v{prov.document_version} · {prov.extraction_method}</span>
          </div>
        </div>

        {/* RIGHT: Extracted Text, Section/Amendment Fields, 3-Check Gate */}
        <div className="space-y-5">
          <div className="rounded-2xl border border-[#dce9e7] bg-white p-5 space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-bold text-slate-900">Extracted Verbatim Text ({String(prov.language || '').toUpperCase()})</h2>
              <span className="font-mono text-[10px] text-slate-500">
                Confidence: {((prov.extraction_confidence || 0) * 100).toFixed(0)}%
              </span>
            </div>
            <pre className="max-h-60 overflow-y-auto whitespace-pre-wrap rounded-xl border border-slate-200 bg-slate-50 p-3 font-mono text-xs leading-relaxed text-slate-800">
              {prov.corrected_text || prov.verbatim_text}
            </pre>
            <textarea
              rows={3}
              value={correctedText}
              onChange={(e) => setCorrectedText(e.target.value)}
              placeholder="Optional verbatim correction (logged in audit history; original extraction is preserved)..."
              className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-800 focus-visible:outline-2 focus-visible:outline-[#0d6e6e]"
            />
          </div>

          <div className="rounded-2xl border border-[#dce9e7] bg-white p-5 space-y-4 text-xs">
            <h2 className="text-sm font-bold text-slate-900">Provision Identifiers &amp; Amendment Intelligence</h2>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <label className="space-y-1">
                <span className="text-[10px] font-semibold text-slate-500">Section</span>
                <input value={sectionNumber} onChange={(e) => setSectionNumber(e.target.value)} className="w-full rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs" />
              </label>
              <label className="space-y-1">
                <span className="text-[10px] font-semibold text-slate-500">Subsection</span>
                <input value={subsectionNumber} onChange={(e) => setSubsectionNumber(e.target.value)} className="w-full rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs" />
              </label>
              <label className="space-y-1">
                <span className="text-[10px] font-semibold text-slate-500">Clause</span>
                <input value={clauseNumber} onChange={(e) => setClauseNumber(e.target.value)} className="w-full rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs" />
              </label>
              <label className="space-y-1">
                <span className="text-[10px] font-semibold text-slate-500">Amendment Status</span>
                <select value={amendmentStatus} onChange={(e) => setAmendmentStatus(e.target.value)} className="w-full rounded-lg border border-slate-200 px-2 py-1.5 text-xs bg-white">
                  {['UNKNOWN', 'UNAMENDED_VERIFIED', 'AMENDED', 'REPEALED', 'SUPERSEDED'].map((s) => <option key={s} value={s}>{s}</option>)}
                </select>
              </label>
              <label className="space-y-1">
                <span className="text-[10px] font-semibold text-slate-500">In-Force Status</span>
                <select value={inForceStatus} onChange={(e) => setInForceStatus(e.target.value)} className="w-full rounded-lg border border-slate-200 px-2 py-1.5 text-xs bg-white">
                  {['UNKNOWN', 'IN_FORCE', 'NOT_YET_IN_FORCE', 'REPEALED', 'SUPERSEDED'].map((s) => <option key={s} value={s}>{s}</option>)}
                </select>
              </label>
              <label className="space-y-1">
                <span className="text-[10px] font-semibold text-slate-500">Effective Date</span>
                <input value={effectiveDate} onChange={(e) => setEffectiveDate(e.target.value)} placeholder="YYYY-MM-DD" className="w-full rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs" />
              </label>
            </div>
            <label className="block space-y-1">
              <span className="text-[10px] font-semibold text-slate-500">Superseded By Provision ID (if applicable)</span>
              <input value={supersededBy} onChange={(e) => setSupersededBy(e.target.value)} placeholder="prov_..." className="w-full rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-mono" />
            </label>

            <div className="border-t border-slate-100 pt-3 space-y-2.5">
              <div className="font-bold text-slate-900 flex items-center gap-1.5">
                <ShieldCheck className="h-4 w-4 text-[#0d6e6e]" />
                <span>Mandatory Three-Check Legal Review Gate</span>
              </div>
              <div className="flex flex-col gap-2">
                <label className="inline-flex items-center gap-2 cursor-pointer">
                  <input type="checkbox" checked={docIdVerified} onChange={(e) => setDocIdVerified(e.target.checked)} className="accent-[#0d6e6e]" />
                  <span>Document identity verified against original government file</span>
                </label>
                <label className="inline-flex items-center gap-2 cursor-pointer">
                  <input type="checkbox" checked={provNumVerified} onChange={(e) => setProvNumVerified(e.target.checked)} className="accent-[#0d6e6e]" />
                  <span>Exact section / subsection / clause number verified</span>
                </label>
                <label className="inline-flex items-center gap-2 cursor-pointer">
                  <input type="checkbox" checked={extConfirmed} onChange={(e) => setExtConfirmed(e.target.checked)} className="accent-[#0d6e6e]" />
                  <span>Verbatim extraction confirmed (or corrected above)</span>
                </label>
              </div>
              <input
                value={reviewNote}
                onChange={(e) => setReviewNote(e.target.value)}
                placeholder="Required reviewer rationale..."
                className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs"
              />
              <div className="flex flex-wrap items-center gap-2 pt-1">
                <button type="button" disabled={busy} onClick={() => handleReview('VERIFIED')} className="inline-flex h-9 items-center gap-1.5 rounded-full bg-[#0d6e6e] px-5 text-xs font-semibold text-white hover:bg-[#0a5959] disabled:opacity-50">
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  <span>Verify &amp; Approve</span>
                </button>
                <button type="button" disabled={busy} onClick={() => handleReview('EXTRACTION_REVIEW_REQUIRED')} className="inline-flex h-9 items-center rounded-full border border-amber-300 bg-amber-50 px-4 text-xs font-semibold text-amber-900 disabled:opacity-50">
                  Flag Extraction Issue
                </button>
                <button type="button" disabled={busy} onClick={() => handleReview('SUPERSEDED')} className="inline-flex h-9 items-center rounded-full border border-slate-200 bg-slate-50 px-4 text-xs font-semibold text-slate-700 disabled:opacity-50">
                  Mark Superseded
                </button>
                <button type="button" disabled={busy} onClick={() => handleReview('REJECTED')} className="inline-flex h-9 items-center rounded-full border border-rose-200 bg-rose-50 px-4 text-xs font-semibold text-rose-700 disabled:opacity-50">
                  Reject
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* 10-Step Traceability Chain (only populated for VERIFIED provisions) */}
      {intel.is_verified && chain.length > 0 && (
        <section className="rounded-2xl border border-[#b7d6d4] bg-white p-6 space-y-4">
          <h2 className="text-base font-bold text-slate-900">10-Step Verified Legal Traceability Chain</h2>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-3 text-xs">
            {chain.map((step) => (
              <div key={step.step} className="rounded-xl border border-[#e3efee] bg-[#f6fbfa] p-3 space-y-1">
                <div className="text-[10px] font-bold uppercase tracking-wider text-[#0d6e6e]">
                  {step.step}. {step.stage}
                </div>
                <div className="font-semibold text-slate-900 line-clamp-3">{step.value}</div>
                {step.detail && <div className="text-[10px] text-slate-500 line-clamp-3">{step.detail}</div>}
              </div>
            ))}
          </div>

          {/* Evidence Assessment Form */}
          {findings.length > 0 && (
            <form onSubmit={handleEvidenceSubmit} className="border-t border-slate-100 pt-4 grid grid-cols-1 md:grid-cols-4 gap-3 text-xs items-end">
              <label className="space-y-1">
                <span className="text-[10px] font-semibold text-slate-500">Finding ID</span>
                <select value={evFindingId} onChange={(e) => setEvFindingId(e.target.value)} className="w-full rounded-lg border border-slate-200 px-2 py-2 bg-white">
                  {findings.map((f) => <option key={f.finding_id} value={f.finding_id}>{f.finding_id}</option>)}
                </select>
              </label>
              <label className="space-y-1">
                <span className="text-[10px] font-semibold text-slate-500">Evidence Status</span>
                <select value={evStatus} onChange={(e) => setEvStatus(e.target.value)} className="w-full rounded-lg border border-slate-200 px-2 py-2 bg-white">
                  {[
                    'CONTROL VERIFIED',
                    'EVIDENCE REQUIRED',
                    'POTENTIAL GAP',
                    'CONFIRMED GAP — EVIDENCE SUPPORTS THE FINDING',
                    'LEGAL REVIEW REQUIRED',
                  ].map((s) => <option key={s} value={s}>{s}</option>)}
                </select>
              </label>
              <label className="space-y-1">
                <span className="text-[10px] font-semibold text-slate-500">Evidence Note</span>
                <input value={evNote} onChange={(e) => setEvNote(e.target.value)} placeholder="Reviewed register/policy..." className="w-full rounded-lg border border-slate-200 px-2.5 py-2" />
              </label>
              <button type="submit" disabled={busy} className="h-9 rounded-full bg-[#0d6e6e] px-4 text-xs font-semibold text-white hover:bg-[#0a5959] disabled:opacity-50">
                Save Evidence Assessment
              </button>
            </form>
          )}

          {/* Persistent Corrective Action Management */}
          {persistedActions.length > 0 && (
            <div className="border-t border-slate-100 pt-4 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-sm font-bold text-slate-900">Corrective Actions ({persistedActions.length})</h3>
                <input value={caNote} onChange={(e) => setCaNote(e.target.value)} placeholder="Action update / closure note..." className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs w-72" />
              </div>
              {persistedActions.map((ca) => (
                <div key={ca.action_id} className="rounded-xl border border-slate-200 p-4 text-xs space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-mono font-bold text-[#0d6e6e]">{ca.action_id} · {ca.finding_id}</span>
                    <span className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-0.5 font-semibold">{ca.status}</span>
                  </div>
                  <div className="text-slate-900 font-medium">{ca.required_action}</div>
                  <div className="text-[11px] text-slate-600">
                    Owner: <strong>{ca.responsible_role}</strong> · Evidence: {ca.required_evidence} · Statutory deadline: {ca.statutory_deadline || 'Unverified'}
                  </div>
                  <div className="flex flex-wrap gap-2">
                    {['IN_PROGRESS', 'PENDING_CLOSURE_REVIEW', 'CLOSED'].map((st) => (
                      <button key={st} type="button" disabled={busy} onClick={() => handleActionUpdate(ca.action_id, st)} className="rounded-full border border-[#c7dfdd] bg-[#f4fafa] px-3 py-1 text-[10px] font-semibold text-[#0d6e6e] hover:bg-[#e8f5f4]">
                        Mark {st.replace(/_/g, ' ')}
                      </button>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>
      )}

      {/* Audit & Review History */}
      <section className="rounded-2xl border border-[#dce9e7] bg-white p-6 space-y-3 text-xs">
        <div className="flex items-center gap-2 font-bold text-slate-900 text-sm">
          <History className="h-4 w-4 text-[#0d6e6e]" />
          <h2>Reviewer &amp; Audit History ({reviewLogs.length + auditLogs.length})</h2>
        </div>
        {reviewLogs.length === 0 && auditLogs.length === 0 ? (
          <p className="text-slate-500">No review decisions recorded yet for this provision.</p>
        ) : (
          <ul className="divide-y divide-slate-100">
            {reviewLogs.map((l) => (
              <li key={l.id} className="py-2 flex flex-wrap justify-between gap-2">
                <span><strong>{l.new_status}</strong> by {l.reviewer} — {l.note}</span>
                <span className="font-mono text-[10px] text-slate-400">{fmtTs(l.reviewed_at)}</span>
              </li>
            ))}
            {auditLogs.map((l) => (
              <li key={l.id} className="py-2 flex flex-wrap justify-between gap-2 text-slate-600">
                <span><span className="font-mono text-[10px]">{l.event_type}</span> ({l.verification_status || '—'}) by {l.actor_id || 'system'}</span>
                <span className="font-mono text-[10px] text-slate-400">{fmtTs(l.created_at)}</span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
