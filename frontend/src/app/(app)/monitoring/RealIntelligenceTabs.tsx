'use client';

import React, { useState } from 'react';
import Link from 'next/link';
import {
  AlertTriangle,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  ExternalLink,
  FileText,
  RefreshCw,
  ShieldCheck,
} from 'lucide-react';
import {
  AcquiredDocumentItem,
  ExtractedProvisionItem,
  GovConnectorsResponse,
  ProvisionCounts,
  VerifiedIntelligenceItem,
  reviewExtractedProvision,
} from '@/lib/api';

export type MonitoringTabId =
  | 'sources'
  | 'acquired'
  | 'extracted'
  | 'pending'
  | 'verified'
  | 'demo';

interface Props {
  activeTab: MonitoringTabId;
  onTabChange: (tab: MonitoringTabId) => void;
  connectorsData: GovConnectorsResponse | null;
  acquiredDocs: AcquiredDocumentItem[];
  provisions: ExtractedProvisionItem[];
  provisionCounts: ProvisionCounts | null;
  verifiedIntel: VerifiedIntelligenceItem[];
  demoCount: number;
  syncingConnectorId: string | null;
  onSyncConnector: (connectorId: string, name: string) => void;
  onProvisionReviewed: () => Promise<void>;
  sourcesSlot: React.ReactNode;
  demoSlot: React.ReactNode;
  formatTs: (iso?: string | null) => string;
}

function badgeClass(status: string): string {
  const s = (status || '').toUpperCase();
  if (s === 'VERIFIED' || s === 'CONNECTED' || s === 'SUCCESS' || s === 'IN_FORCE') {
    return 'border-[#b7d6d4] bg-[#e8f5f4] text-[#0d6e6e]';
  }
  if (s === 'REJECTED' || s === 'FAILED' || s === 'TLS_ERROR') {
    return 'border-rose-200 bg-rose-50 text-rose-700';
  }
  if (s.includes('REVIEW') || s === 'PARTIAL' || s === 'PARTIALLY_VERIFIED' || s === 'EXTRACTED') {
    return 'border-amber-300 bg-amber-50 text-amber-900';
  }
  return 'border-slate-200 bg-slate-50 text-slate-600';
}

export function RealIntelligenceTabs({
  activeTab,
  onTabChange,
  connectorsData,
  acquiredDocs,
  provisions,
  provisionCounts,
  verifiedIntel,
  demoCount,
  syncingConnectorId,
  onSyncConnector,
  onProvisionReviewed,
  sourcesSlot,
  demoSlot,
  formatTs,
}: Props) {
  const [expandedProvId, setExpandedProvId] = useState<string | null>(null);
  const [reviewingId, setReviewingId] = useState<string | null>(null);
  const [docIdVerified, setDocIdVerified] = useState(false);
  const [provNumVerified, setProvNumVerified] = useState(false);
  const [extConfirmed, setExtConfirmed] = useState(false);
  const [reviewNote, setReviewNote] = useState('');
  const [correctedText, setCorrectedText] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [reviewFeedback, setReviewFeedback] = useState<{ kind: 'ok' | 'err'; msg: string } | null>(null);

  const pendingProvisions = provisions.filter((p) =>
    ['EXTRACTED', 'EXTRACTION_REVIEW_REQUIRED', 'IDENTITY_VERIFICATION_REQUIRED', 'LEGAL_VERIFICATION_REQUIRED'].includes(
      p.review_status,
    ),
  );
  const realIndividualDocs = acquiredDocs.filter((d) => (d as unknown as { document_kind?: string }).document_kind !== 'portal_index');

  const tabs: Array<{ id: MonitoringTabId; label: string; count: number; accent?: boolean }> = [
    { id: 'acquired', label: 'Acquired Documents', count: acquiredDocs.length },
    { id: 'extracted', label: 'Extracted Legal Provisions', count: provisionCounts?.total ?? provisions.length },
    { id: 'pending', label: 'Pending Legal Verification', count: provisionCounts?.pending_review ?? pendingProvisions.length, accent: true },
    { id: 'verified', label: 'Verified Legal Requirements', count: provisionCounts?.verified ?? verifiedIntel.length },
    { id: 'sources', label: 'Official Sources', count: connectorsData?.connectors.length ?? 0 },
    { id: 'demo', label: 'Demo / Test Data', count: demoCount },
  ];

  const openReview = (p: ExtractedProvisionItem) => {
    setReviewingId(p.id);
    setDocIdVerified(false);
    setProvNumVerified(false);
    setExtConfirmed(false);
    setReviewNote('');
    setCorrectedText('');
    setReviewFeedback(null);
  };

  const handleDecision = async (p: ExtractedProvisionItem, targetStatus: string) => {
    if (!reviewNote.trim()) {
      setReviewFeedback({ kind: 'err', msg: 'Please enter a written review rationale before submitting.' });
      return;
    }
    setSubmitting(true);
    setReviewFeedback(null);
    try {
      await reviewExtractedProvision(p.id, {
        review_status: targetStatus,
        note: reviewNote.trim(),
        document_identity_verified: docIdVerified,
        provision_number_verified: provNumVerified,
        extraction_confirmed: extConfirmed,
        corrected_text: correctedText.trim() || undefined,
      });
      setReviewFeedback({ kind: 'ok', msg: `Provision ${p.id} updated to ${targetStatus}.` });
      setReviewingId(null);
      await onProvisionReviewed();
    } catch (err) {
      setReviewFeedback({ kind: 'err', msg: err instanceof Error ? err.message : 'Failed to save review.' });
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* 6-View Segmented Navigation Bar */}
      <div className="flex flex-wrap items-center gap-2 rounded-2xl border border-[#dce9e7] bg-[#f4f9f8] p-2">
        {tabs.map((t) => {
          const active = activeTab === t.id;
          return (
            <button
              key={t.id}
              type="button"
              onClick={() => onTabChange(t.id)}
              className={`inline-flex items-center gap-2 rounded-xl px-3.5 py-2 text-xs font-semibold transition-colors focus-visible:outline-2 focus-visible:outline-[#0d6e6e] ${
                active
                  ? 'bg-[#0d6e6e] text-white shadow-2xs'
                  : 'text-slate-700 hover:bg-white hover:text-[#0d6e6e]'
              }`}
            >
              <span>{t.label}</span>
              <span
                className={`rounded-full px-1.5 py-0.5 font-mono text-[10px] tabular-nums ${
                  active
                    ? 'bg-white/20 text-white'
                    : t.accent && t.count > 0
                      ? 'bg-amber-100 text-amber-900'
                      : 'bg-slate-200/70 text-slate-700'
                }`}
              >
                {t.count}
              </span>
            </button>
          );
        })}
      </div>

      {reviewFeedback && (
        <div
          className={`flex items-center justify-between gap-2 rounded-2xl border px-4 py-3 text-xs font-medium ${
            reviewFeedback.kind === 'ok'
              ? 'border-[#b7d6d4] bg-[#e8f5f4] text-[#0d6e6e]'
              : 'border-rose-200 bg-rose-50 text-rose-800'
          }`}
        >
          <span>{reviewFeedback.msg}</span>
          <button type="button" onClick={() => setReviewFeedback(null)} className="font-bold">
            ×
          </button>
        </div>
      )}

      {/* TAB 1: Official Sources (7 Connectors + Monitored Streams) */}
      {activeTab === 'sources' && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {(connectorsData?.connectors || []).map((conn) => (
              <div key={conn.id} className="rounded-2xl border border-[#dce9e7] bg-white p-5 space-y-3">
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0 space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-sm font-bold text-slate-900">{conn.name}</span>
                      <span className={`rounded-full border px-2 py-0.5 text-[10px] font-semibold ${badgeClass(conn.connection_status)}`}>
                        {conn.connection_status}
                      </span>
                    </div>
                    <a
                      href={conn.base_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1 font-mono text-[11px] text-[#0d6e6e] hover:underline"
                    >
                      <span className="truncate max-w-[260px]">{conn.base_url}</span>
                      <ExternalLink className="h-3 w-3 shrink-0" />
                    </a>
                  </div>
                  <button
                    type="button"
                    onClick={() => onSyncConnector(conn.id, conn.name)}
                    disabled={syncingConnectorId === conn.id}
                    className="inline-flex h-8 shrink-0 items-center gap-1.5 rounded-full border border-[#c7dfdd] bg-[#f4fafa] hover:bg-[#e8f5f4] px-3 text-[11px] font-semibold text-[#0d6e6e] transition-colors disabled:opacity-50"
                  >
                    <RefreshCw className={`h-3 w-3 ${syncingConnectorId === conn.id ? 'animate-spin' : ''}`} />
                    <span>{syncingConnectorId === conn.id ? 'Syncing Live…' : 'Sync Now'}</span>
                  </button>
                </div>
                <div className="grid grid-cols-3 gap-2 text-[11px] border-t border-slate-100 pt-2.5 text-slate-600">
                  <div>
                    <span className="block text-[10px] text-slate-400 font-semibold">TLS / HTTP</span>
                    <span className="font-mono text-slate-800">{conn.tls_status} {conn.last_http_status ? `(${conn.last_http_status})` : ''}</span>
                  </div>
                  <div>
                    <span className="block text-[10px] text-slate-400 font-semibold">Discovered / Saved</span>
                    <span className="font-mono text-slate-800">{conn.documents_discovered} / {conn.stored_documents_count}</span>
                  </div>
                  <div>
                    <span className="block text-[10px] text-slate-400 font-semibold">Last Attempt</span>
                    <span className="font-mono text-slate-800">{conn.last_attempted_at ? formatTs(conn.last_attempted_at).split(',')[0] : 'Not yet'}</span>
                  </div>
                </div>
                {conn.last_error && (
                  <div className="rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-[11px] text-rose-800 break-words">
                    {conn.last_error}
                  </div>
                )}
              </div>
            ))}
          </div>
          {sourcesSlot}
        </div>
      )}

      {/* TAB 2: Acquired Documents (Real Preserved Official Files) */}
      {activeTab === 'acquired' && (
        <div className="rounded-2xl border border-[#dce9e7] bg-white overflow-hidden">
          <div className="px-5 py-4 border-b border-[#dce9e7] flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-bold text-slate-900">
                Real Acquired Government Documents ({acquiredDocs.length})
              </h2>
              <p className="text-xs text-slate-500">
                {realIndividualDocs.length} individual statutory document(s) preserved immutably by SHA-256 hash. Portal indexes are labeled separately.
              </p>
            </div>
          </div>
          {acquiredDocs.length === 0 ? (
            <div className="p-8 text-center text-xs text-slate-500">
              No government documents acquired yet. Open the Official Sources tab to sync reachable portals.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-[#f6fbfa] text-[10px] font-bold uppercase tracking-wider text-slate-500 border-b border-[#dce9e7]">
                  <tr>
                    <th className="px-4 py-3">Document Title &amp; Authority</th>
                    <th className="px-4 py-3">Doc No. / Date</th>
                    <th className="px-4 py-3">Original Files</th>
                    <th className="px-4 py-3">Extraction</th>
                    <th className="px-4 py-3">Legal Verification</th>
                    <th className="px-4 py-3">Provisions / Last Acquired</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {acquiredDocs.map((doc) => {
                    const isPortal = (doc as unknown as { document_kind?: string }).document_kind === 'portal_index';
                    return (
                      <tr key={doc.id} className="hover:bg-[#fafcfc]">
                        <td className="px-4 py-3 align-top max-w-xs space-y-1">
                          <div className="font-semibold text-slate-900 line-clamp-2">{doc.document_title}</div>
                          <div className="text-[11px] text-slate-500">{doc.issuing_authority}</div>
                          {isPortal && (
                            <span className="inline-block rounded-full border border-slate-200 bg-slate-100 px-2 py-0.5 text-[10px] font-semibold text-slate-600">
                              Portal Index (Not a specific Act/SRO)
                            </span>
                          )}
                        </td>
                        <td className="px-4 py-3 align-top text-[11px] text-slate-700 whitespace-nowrap">
                          <div className="font-medium">{doc.document_number || 'Not verified'}</div>
                          <div className="text-[10px] text-slate-500">
                            {(doc as unknown as { publication_date?: string | null }).publication_date || 'Date unverified'}
                          </div>
                        </td>
                        <td className="px-4 py-3 align-top space-y-1 whitespace-nowrap">
                          <a
                            href={doc.final_url || doc.source_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex items-center gap-1 text-[11px] font-semibold text-[#0d6e6e] hover:underline"
                          >
                            <span>Official URL</span>
                            <ExternalLink className="h-3 w-3" />
                          </a>
                          <div>
                            <a
                              href={`/api/monitoring/acquired-documents/${encodeURIComponent(doc.id)}/file`}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="inline-flex items-center gap-1 text-[10px] font-mono text-slate-600 hover:text-[#0d6e6e] hover:underline"
                            >
                              <FileText className="h-3 w-3" />
                              <span>Preserved {doc.file_format.toUpperCase()} ({(doc.file_size / 1024).toFixed(0)} KB)</span>
                            </a>
                          </div>
                          <div className="font-mono text-[10px] text-slate-400">sha256:{doc.sha256_hash.slice(0, 12)}</div>
                        </td>
                        <td className="px-4 py-3 align-top space-y-1 whitespace-nowrap">
                          <span className={`inline-block rounded-full border px-2 py-0.5 text-[10px] font-semibold ${badgeClass(doc.extraction_status)}`}>
                            {doc.extraction_status} ({doc.page_count}p)
                          </span>
                          <div className="text-[10px] text-slate-500">{doc.language.toUpperCase()} &middot; v{doc.latest_version}</div>
                        </td>
                        <td className="px-4 py-3 align-top space-y-1 whitespace-nowrap">
                          <span className={`inline-block rounded-full border px-2 py-0.5 text-[10px] font-semibold ${badgeClass(doc.provision_verification_status)}`}>
                            {doc.provision_verification_status}
                          </span>
                          <div className="text-[10px] text-slate-500">ID: {doc.identity_status}</div>
                        </td>
                        <td className="px-4 py-3 align-top whitespace-nowrap text-[11px]">
                          <div className="font-mono font-bold text-slate-900">{doc.detected_sections_count} provision(s)</div>
                          <div className="text-[10px] text-slate-500">{formatTs(doc.downloaded_at)}</div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* TAB 3 & TAB 4: Extracted Legal Provisions / Pending Legal Verification */}
      {(activeTab === 'extracted' || activeTab === 'pending') && (() => {
        const list = activeTab === 'pending' ? pendingProvisions : provisions;
        return (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-sm font-bold text-slate-900">
                {activeTab === 'pending'
                  ? `Pending Human Legal Verification (${list.length})`
                  : `Extracted Legal Provisions — Verbatim Original Text (${list.length})`}
              </h2>
              <span className="text-xs text-slate-500">
                Human verification required for identity, provision number, and verbatim extraction.
              </span>
            </div>
            {list.length === 0 ? (
              <div className="rounded-2xl border border-dashed border-[#c7dfdd] bg-white p-8 text-center text-xs text-slate-500">
                {activeTab === 'pending'
                  ? 'No provisions are currently awaiting legal verification.'
                  : 'No provisions have been extracted from acquired government documents yet.'}
              </div>
            ) : (
              <div className="space-y-3">
                {list.map((p) => {
                  const isOpen = expandedProvId === p.id;
                  const isReviewing = reviewingId === p.id;
                  return (
                    <div key={p.id} className="rounded-2xl border border-[#dce9e7] bg-white p-5 space-y-3">
                      <div className="flex flex-col md:flex-row md:items-start justify-between gap-3">
                        <div className="space-y-1.5 min-w-0 flex-1">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="font-mono text-[10px] font-bold text-slate-500">{p.id}</span>
                            <span className={`rounded-full border px-2.5 py-0.5 text-[10px] font-semibold ${badgeClass(p.review_status)}`}>
                              {p.review_status}
                            </span>
                            <span className="rounded-full border border-slate-200 bg-slate-50 px-2 py-0.5 text-[10px] font-semibold text-slate-600">
                              {p.language.toUpperCase()}
                            </span>
                            <span className="rounded-full border border-slate-200 bg-white px-2 py-0.5 font-mono text-[10px] text-slate-500">
                              p.{p.page_number} &middot; conf {(p.extraction_confidence * 100).toFixed(0)}%
                            </span>
                          </div>
                          <div className="text-sm font-bold text-slate-900">
                            {p.section_number || 'Unnumbered'}{p.heading ? ` — ${p.heading}` : ''}
                          </div>
                          <div className="text-xs text-slate-500">
                            {p.document_title || 'Official Document'}
                            {p.document_number ? ` · ${p.document_number}` : ''}
                            {p.issuing_authority ? ` · ${p.issuing_authority}` : ''}
                          </div>
                        </div>

                        <div className="flex flex-wrap items-center gap-2 shrink-0">
                          <a
                            href={`/api/monitoring/acquired-documents/${encodeURIComponent(p.document_id)}/file`}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex h-8 items-center gap-1 rounded-full border border-[#c7dfdd] bg-[#f4fafa] px-3 text-[11px] font-semibold text-[#0d6e6e] hover:bg-[#e8f5f4]"
                          >
                            <FileText className="h-3 w-3" />
                            <span>Original</span>
                          </a>
                          <a
                            href={p.doc_final_url || p.source_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex h-8 items-center gap-1 rounded-full border border-slate-200 bg-white px-3 text-[11px] font-semibold text-slate-700 hover:border-[#0d6e6e] hover:text-[#0d6e6e]"
                          >
                            <span>Official URL</span>
                            <ExternalLink className="h-3 w-3" />
                          </a>
                          <button
                            type="button"
                            onClick={() => setExpandedProvId(isOpen ? null : p.id)}
                            className="inline-flex h-8 items-center gap-1 rounded-full border border-slate-200 bg-white px-3 text-[11px] font-semibold text-slate-700 hover:bg-slate-50"
                          >
                            {isOpen ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
                            <span>{isOpen ? 'Hide Text' : 'View Verbatim'}</span>
                          </button>
                          <Link
                            href={`/monitoring/review/${encodeURIComponent(p.id)}`}
                            className="inline-flex h-8 items-center gap-1 rounded-full bg-[#0d6e6e] px-3.5 text-[11px] font-semibold text-white hover:bg-[#0a5959]"
                          >
                            <ShieldCheck className="h-3 w-3" />
                            <span>Open Workspace</span>
                          </Link>
                          {p.review_status !== 'VERIFIED' && (
                            <button
                              type="button"
                              onClick={() => (isReviewing ? setReviewingId(null) : openReview(p))}
                              className="inline-flex h-8 items-center gap-1 rounded-full border border-[#c7dfdd] bg-[#f4fafa] px-3 text-[11px] font-semibold text-[#0d6e6e] hover:bg-[#e8f5f4]"
                            >
                              <span>Quick Review</span>
                            </button>
                          )}
                        </div>
                      </div>

                      {isOpen && (
                        <pre className="max-h-72 overflow-y-auto whitespace-pre-wrap rounded-xl border border-slate-200 bg-slate-50 p-4 font-mono text-xs leading-relaxed text-slate-800">
                          {p.corrected_text || p.verbatim_text}
                        </pre>
                      )}

                      {isReviewing && (
                        <div className="rounded-xl border border-[#c7dfdd] bg-[#f4f9f8] p-4 space-y-3 text-xs">
                          <div className="font-bold text-slate-900">Human Legal Verification Checklist</div>
                          <div className="flex flex-col sm:flex-row sm:items-center gap-3">
                            <label className="inline-flex items-center gap-2 cursor-pointer">
                              <input type="checkbox" checked={docIdVerified} onChange={(e) => setDocIdVerified(e.target.checked)} className="accent-[#0d6e6e]" />
                              <span>Document identity verified</span>
                            </label>
                            <label className="inline-flex items-center gap-2 cursor-pointer">
                              <input type="checkbox" checked={provNumVerified} onChange={(e) => setProvNumVerified(e.target.checked)} className="accent-[#0d6e6e]" />
                              <span>Provision number verified</span>
                            </label>
                            <label className="inline-flex items-center gap-2 cursor-pointer">
                              <input type="checkbox" checked={extConfirmed} onChange={(e) => setExtConfirmed(e.target.checked)} className="accent-[#0d6e6e]" />
                              <span>Verbatim extraction confirmed</span>
                            </label>
                          </div>
                          <textarea
                            rows={2}
                            value={correctedText}
                            onChange={(e) => setCorrectedText(e.target.value)}
                            placeholder="Optional: paste corrected verbatim text if OCR/legacy font artifacts were present..."
                            className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-800 focus-visible:outline-2 focus-visible:outline-[#0d6e6e]"
                          />
                          <input
                            type="text"
                            value={reviewNote}
                            onChange={(e) => setReviewNote(e.target.value)}
                            placeholder="Required review rationale (e.g., 'Compared against preserved BDLaws Act 952 original page')..."
                            className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-800 focus-visible:outline-2 focus-visible:outline-[#0d6e6e]"
                          />
                          <div className="flex flex-wrap items-center gap-2">
                            <button
                              type="button"
                              disabled={submitting}
                              onClick={() => handleDecision(p, 'VERIFIED')}
                              className="inline-flex h-8 items-center gap-1 rounded-full bg-[#0d6e6e] px-4 text-[11px] font-semibold text-white hover:bg-[#0a5959] disabled:opacity-50"
                            >
                              <CheckCircle2 className="h-3.5 w-3.5" />
                              <span>Verify &amp; Approve</span>
                            </button>
                            <button
                              type="button"
                              disabled={submitting}
                              onClick={() => handleDecision(p, 'EXTRACTION_REVIEW_REQUIRED')}
                              className="inline-flex h-8 items-center gap-1 rounded-full border border-amber-300 bg-amber-50 px-3.5 text-[11px] font-semibold text-amber-900 disabled:opacity-50"
                            >
                              <span>Flag Extraction Issue</span>
                            </button>
                            <button
                              type="button"
                              disabled={submitting}
                              onClick={() => handleDecision(p, 'REJECTED')}
                              className="inline-flex h-8 items-center gap-1 rounded-full border border-rose-200 bg-rose-50 px-3.5 text-[11px] font-semibold text-rose-700 disabled:opacity-50"
                            >
                              <span>Reject</span>
                            </button>
                          </div>
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        );
      })()}

      {/* TAB 5: Verified Legal Requirements (Zero Demo Data!) */}
      {activeTab === 'verified' && (
        <div className="space-y-4">
          {verifiedIntel.length === 0 ? (
            <div className="rounded-2xl border border-dashed border-[#c7dfdd] bg-white p-10 text-center space-y-3">
              <ShieldCheck className="mx-auto h-8 w-8 text-[#0d6e6e]/60" />
              <div className="text-sm font-bold text-slate-900">
                No human-verified legal requirements yet
              </div>
              <p className="mx-auto max-w-lg text-xs text-slate-600 leading-relaxed">
                This production view never displays demo or hypothetical benchmarks. We have{' '}
                <strong>{provisionCounts?.pending_review ?? pendingProvisions.length}</strong> real extracted provision(s) waiting in{' '}
                <strong>Pending Legal Verification</strong>. Open a provision, compare it against the preserved original government document, and approve it to publish it here.
              </p>
              <button
                type="button"
                onClick={() => onTabChange('pending')}
                className="inline-flex h-9 items-center rounded-full bg-[#0d6e6e] px-5 text-xs font-semibold text-white hover:bg-[#0a5959]"
              >
                Review Pending Provisions
              </button>
            </div>
          ) : (
            <div className="space-y-4">
              {verifiedIntel.map((item) => (
                <div key={item.provision_id} className="rounded-[24px] border border-[#b7d6d4] bg-white p-6 space-y-4">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="rounded-full border border-[#b7d6d4] bg-[#e8f5f4] px-2.5 py-0.5 text-[10px] font-bold text-[#0d6e6e]">
                          VERIFIED
                        </span>
                        <span className="font-mono text-[10px] text-slate-500">
                          {item.citation.section_citation} &middot; v{item.citation.document_version} &middot; p.{item.citation.page_number}
                        </span>
                      </div>
                      <h3 className="text-base font-bold text-slate-900">{item.citation.document_title}</h3>
                      <div className="text-xs text-slate-500">
                        {item.citation.issuing_authority}
                        {item.citation.document_number ? ` · ${item.citation.document_number}` : ''}
                        {item.verified_by ? ` · Verified by ${item.verified_by}` : ''}
                      </div>
                    </div>
                    <a
                      href={item.citation.official_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex h-9 items-center gap-1.5 rounded-full border border-[#c7dfdd] bg-[#f4fafa] px-4 text-xs font-semibold text-[#0d6e6e] hover:bg-[#e8f5f4]"
                    >
                      <span>Original Source</span>
                      <ExternalLink className="h-3.5 w-3.5" />
                    </a>
                  </div>

                  <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3 text-xs">
                    <div className="rounded-xl border border-[#e3efee] bg-[#f6fbfa] p-3 space-y-1">
                      <div className="text-[10px] font-bold uppercase tracking-wider text-[#0d6e6e]">A. Verified Legal Requirement</div>
                      <p className="text-slate-800 whitespace-pre-wrap line-clamp-6">{item.A_verified_legal_requirement}</p>
                    </div>
                    <div className="rounded-xl border border-[#e3efee] bg-[#f6fbfa] p-3 space-y-1">
                      <div className="text-[10px] font-bold uppercase tracking-wider text-[#0d6e6e]">B. Plain-Language Explanation</div>
                      <p className="text-slate-700 leading-relaxed">{item.B_plain_language_explanation}</p>
                    </div>
                    <div className="rounded-xl border border-[#e3efee] bg-[#f6fbfa] p-3 space-y-1">
                      <div className="text-[10px] font-bold uppercase tracking-wider text-[#0d6e6e]">C. Company Applicability</div>
                      <p className="text-slate-700 leading-relaxed">{item.C_why_applies_to_company.rationale}</p>
                    </div>
                    <div className="rounded-xl border border-[#e3efee] bg-white p-3 space-y-1">
                      <div className="text-[10px] font-bold uppercase tracking-wider text-[#0d6e6e]">D. Related SOPs ({item.D_related_sops_and_controls.length})</div>
                      {item.D_related_sops_and_controls.length === 0 ? (
                        <p className="text-slate-500">No directly matched SOP section.</p>
                      ) : (
                        <ul className="space-y-1 text-slate-700">
                          {item.D_related_sops_and_controls.map((m) => (
                            <li key={m.mapping_id}><strong>{m.sop_name}</strong> — {m.sop_section}</li>
                          ))}
                        </ul>
                      )}
                    </div>
                    <div className="rounded-xl border border-[#e3efee] bg-white p-3 space-y-1">
                      <div className="text-[10px] font-bold uppercase tracking-wider text-[#0d6e6e]">E. Findings ({item.E_compliance_findings.length})</div>
                      <ul className="space-y-1">
                        {item.E_compliance_findings.map((f) => (
                          <li key={f.finding_id} className="text-slate-700">
                            <span className="font-mono text-[10px] text-slate-500 mr-1">{f.finding_id}</span>
                            {f.title}
                          </li>
                        ))}
                      </ul>
                    </div>
                    <div className="rounded-xl border border-[#e3efee] bg-white p-3 space-y-1">
                      <div className="text-[10px] font-bold uppercase tracking-wider text-[#0d6e6e]">F. Corrective Action</div>
                      <p className="text-slate-700">{item.F_recommended_corrective_action[0]?.required_action || '—'}</p>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* TAB 6: Demo / Test Data (Quarantined from Production!) */}
      {activeTab === 'demo' && (
        <div className="space-y-4">
          <div className="rounded-2xl border border-amber-300 bg-amber-50 p-4 flex items-start gap-3 text-xs text-amber-900">
            <AlertTriangle className="h-4 w-4 shrink-0 text-amber-600 mt-0.5" />
            <p>
              <strong>QUARANTINED DEMO / TEST DATA LIBRARY:</strong> The records below carry <code className="font-mono">is_sample=1</code> and are kept strictly for historical traceability and regression testing. They are <strong>excluded</strong> from Verified Legal Requirements and never generate real compliance orders.
            </p>
          </div>
          {demoSlot}
        </div>
      )}
    </div>
  );
}
