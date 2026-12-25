'use client';

import React, { useState, useTransition } from 'react';
import Link from 'next/link';
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  ExternalLink,
  Lock,
  Plus,
  Radio,
  RefreshCw,
  Trash2,
} from 'lucide-react';
import {
  AcquiredDocumentItem,
  ExtractedProvisionItem,
  GovConnectorsResponse,
  ProvisionCounts,
  VerifiedIntelligenceItem,
  getAcquiredDocuments,
  getExtractedProvisions,
  getGovConnectors,
  getMonitoringSources,
  getMonitoringStatus,
  getMonitoringSubscriptions,
  getVerifiedIntelligence,
  subscribeMonitor,
  syncGovConnector,
  triggerSourceCrawl,
  unsubscribeMonitor,
} from '@/lib/api';
import { MonitoringTabId, RealIntelligenceTabs } from './RealIntelligenceTabs';
import {
  MonitoredSourceItem,
  MonitoredSubscriptionItem,
  MonitoringStatusResponse,
} from '@/lib/types';
import { useAuth } from '@/context/AuthContext';

interface CardFindingItem {
  finding_id: string;
  title: string;
  affected_provision: string;
  affected_sop_and_section: string;
  evidence_reviewed: string;
  missing_evidence: string;
  finding_classification: string;
  severity: string;
  severity_rationale: string;
  responsible_role: string;
  required_next_action: string;
  status: string;
}

interface CardCorrectiveActionItem {
  action_id: string;
  action_type?: string;
  required_action: string;
  responsible_role: string;
  status: string;
}

interface IntelligenceSummaryItem {
  source_id: string;
  is_demo_benchmark?: boolean;
  is_portal_index?: boolean;
  document_identity?: {
    identity_type?: string;
    official_source_portal?: string | null;
    specific_legal_document?: string | null;
    exact_legal_provision?: string | null;
    benchmark_demo_reference?: string | null;
    retrieved_document_title?: string | null;
    is_portal_index?: boolean;
  };
  card_sections?: {
    statuses?: {
      source_verification: string;
      legal_verification: string;
      applicability: string;
    };
    A_verified_legal_requirement?: {
      heading: string;
      is_verified: boolean;
      text: string;
      document_identity?: string | null;
      section_citation?: string | null;
      official_url?: string | null;
      version?: string | null;
    };
    B_plain_language_explanation?: {
      heading: string;
      text: string;
      is_demo_disclaimer?: boolean;
    };
    C_why_applies_to_company?: {
      heading: string;
      classification: string;
      rationale: string;
    };
    D_related_sops_and_controls?: {
      heading: string;
      count: number;
      note: string;
      items: Array<{ mapping_id: string; sop_name: string; sop_section: string }>;
    };
    E_compliance_findings?: {
      heading: string;
      count: number;
      items: CardFindingItem[];
    };
    F_recommended_corrective_action?: {
      heading: string;
      count: number;
      verification_only?: boolean;
      items: CardCorrectiveActionItem[];
    };
  };
  overview?: {
    priority?: string;
    applicability?: string;
    related_sops_count?: number;
    vulnerabilities_count?: number;
  };
  summary_7q?: {
    q3_what_it_requires?: string;
    q4_why_relevant?: string;
    q5_related_sops?: string[];
    q6_vulnerabilities_detected?: number;
    q7_recommended_next_action?: string;
  };
}

interface Props {
  initialSources: MonitoredSourceItem[];
  initialSubscriptions: MonitoredSubscriptionItem[];
  initialStatus: MonitoringStatusResponse | null;
  initialIntelligence?: Record<string, unknown>[];
  initialConnectors?: GovConnectorsResponse | null;
  initialAcquiredDocs?: AcquiredDocumentItem[];
  initialProvisions?: ExtractedProvisionItem[];
  initialProvisionCounts?: ProvisionCounts | null;
  initialVerifiedIntel?: VerifiedIntelligenceItem[];
  companyContext?: {
    company_name?: string | null;
    industry?: string | null;
    country: string;
    uploaded_sops_count: number;
  } | null;
  canSubscribe: boolean;
  canCrawl: boolean;
  quotaLimit: number;
}

function formatTs(iso?: string | null): string {
  if (!iso) return 'Not yet';
  try {
    return `${new Date(iso).toLocaleString('en-GB', {
      timeZone: 'Asia/Dhaka',
      year: 'numeric',
      month: 'short',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
    })} BST`;
  } catch {
    return iso;
  }
}

function statusPillClasses(kind: 'fetch' | 'auth' | 'legal' | 'change', value: string): string {
  if (kind === 'fetch') {
    if (value === 'SUCCESS') return 'border-[#b7d6d4] bg-[#e8f5f4] text-[#0d6e6e]';
    if (value === 'FAILED') return 'border-rose-200 bg-rose-50 text-rose-700';
    if (value === 'PARTIAL') return 'border-amber-200 bg-amber-50 text-amber-800';
    return 'border-slate-200 bg-slate-50 text-slate-600';
  }
  if (kind === 'auth') {
    if (value === 'VERIFIED') return 'border-[#b7d6d4] bg-[#e8f5f4] text-[#0d6e6e]';
    if (value === 'PARTIALLY_VERIFIED') return 'border-amber-200 bg-amber-50 text-amber-800';
    return 'border-rose-200 bg-rose-50 text-rose-700';
  }
  if (kind === 'legal') {
    if (value === 'IN_FORCE') return 'border-[#b7d6d4] bg-[#e8f5f4] text-[#0d6e6e]';
    if (value === 'AMENDED') return 'border-sky-200 bg-sky-50 text-sky-800';
    if (value === 'REPEALED' || value === 'SUPERSEDED') return 'border-rose-200 bg-rose-50 text-rose-700';
    if (value === 'LEGAL_REVIEW_REQUIRED') return 'border-amber-300 bg-amber-50 text-amber-900';
    return 'border-slate-200 bg-slate-50 text-slate-600';
  }
  // change
  if (value === 'CONFIRMED_CHANGE') return 'border-amber-300 bg-amber-50 text-amber-900';
  if (value === 'POTENTIAL_CHANGE') return 'border-sky-200 bg-sky-50 text-sky-800';
  if (value === 'FALSE_POSITIVE') return 'border-slate-200 bg-slate-100 text-slate-600';
  return 'border-slate-200 bg-slate-50 text-slate-600';
}

export function MonitoringClient({
  initialSources,
  initialSubscriptions,
  initialStatus,
  initialIntelligence = [],
  initialConnectors = null,
  initialAcquiredDocs = [],
  initialProvisions = [],
  initialProvisionCounts = null,
  initialVerifiedIntel = [],
  companyContext = null,
  canSubscribe,
  canCrawl,
  quotaLimit,
}: Props) {
  const intelMap = React.useMemo(() => {
    const map: Record<string, IntelligenceSummaryItem> = {};
    for (const raw of initialIntelligence) {
      const item = raw as unknown as IntelligenceSummaryItem;
      if (item?.source_id) map[item.source_id] = item;
    }
    return map;
  }, [initialIntelligence]);
  const { openUpgradeModal } = useAuth();
  const [sources, setSources] = useState<MonitoredSourceItem[]>(initialSources);
  const [subscriptions, setSubscriptions] = useState<MonitoredSubscriptionItem[]>(initialSubscriptions);
  const [status, setStatus] = useState<MonitoringStatusResponse | null>(initialStatus);
  const [connectorsData, setConnectorsData] = useState<GovConnectorsResponse | null>(initialConnectors);
  const [acquiredDocs, setAcquiredDocs] = useState<AcquiredDocumentItem[]>(initialAcquiredDocs);
  const [provisions, setProvisions] = useState<ExtractedProvisionItem[]>(initialProvisions);
  const [provisionCounts, setProvisionCounts] = useState<ProvisionCounts | null>(initialProvisionCounts);
  const [verifiedIntel, setVerifiedIntel] = useState<VerifiedIntelligenceItem[]>(initialVerifiedIntel);
  const [activeTab, setActiveTab] = useState<MonitoringTabId>('acquired');
  const [syncingConnectorId, setSyncingConnectorId] = useState<string | null>(null);
  const [crawlingId, setCrawlingId] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);
  const [isPending, startTransition] = useTransition();

  const isSubscribed = (regId: string) => subscriptions.some((s) => s.regulation_id === regId);
  const usageCount = subscriptions.length;
  const isAtQuota = usageCount >= quotaLimit;

  const refreshAll = async () => {
    setRefreshing(true);
    try {
      const [srcRes, subRes, stRes, connRes, docRes, provRes, verRes] = await Promise.all([
        getMonitoringSources().catch(() => null),
        getMonitoringSubscriptions().catch(() => null),
        getMonitoringStatus().catch(() => null),
        getGovConnectors().catch(() => null),
        getAcquiredDocuments(undefined, 50).catch(() => null),
        getExtractedProvisions({ limit: 150 }).catch(() => null),
        getVerifiedIntelligence().catch(() => null),
      ]);
      if (srcRes) setSources(srcRes.sources || []);
      if (subRes) setSubscriptions(subRes.subscriptions || []);
      if (stRes) setStatus(stRes);
      if (connRes) setConnectorsData(connRes);
      if (docRes) setAcquiredDocs(docRes.documents || []);
      if (provRes) {
        setProvisions(provRes.provisions || []);
        setProvisionCounts(provRes.counts || null);
      }
      if (verRes) setVerifiedIntel(verRes.items || []);
    } finally {
      setRefreshing(false);
    }
  };

  const handleSyncConnector = async (connectorId: string, name: string) => {
    setSyncingConnectorId(connectorId);
    setErrorMsg(null);
    setSuccessMsg(null);
    try {
      const res = await syncGovConnector(connectorId, 2);
      const r = res.result;
      if (r && r.connection_status && r.connection_status !== 'CONNECTED' && r.error) {
        setErrorMsg(`"${name}" sync returned ${r.connection_status}: ${r.error}`);
      } else if (r) {
        setSuccessMsg(
          `Live synced "${name}": ${r.discovered ?? 0} discovered, ${r.downloaded ?? 0} downloaded, ${r.duplicates ?? 0} unchanged (${r.connection_status ?? 'DONE'}${r.http_status ? ` · HTTP ${r.http_status}` : ''}).`,
        );
      } else {
        setSuccessMsg(`Live sync completed for "${name}".`);
      }
      await refreshAll();
    } catch (err: unknown) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to run live connector sync.');
    } finally {
      setSyncingConnectorId(null);
    }
  };

  const handleSubscribe = (regId: string) => {
    if (!canSubscribe) {
      openUpgradeModal('Continuous Regulatory Monitoring', 'starter');
      return;
    }
    if (isAtQuota) {
      setErrorMsg(
        `You have reached your limit of ${quotaLimit} monitored source(s). Upgrade your plan or unsubscribe from a source to add another.`,
      );
      return;
    }

    startTransition(async () => {
      setErrorMsg(null);
      setSuccessMsg(null);
      try {
        const sub = await subscribeMonitor(regId);
        setSubscriptions((prev) => [sub, ...prev]);
        setSuccessMsg('Subscribed to continuous monitoring alerts.');
      } catch (err: unknown) {
        setErrorMsg(err instanceof Error ? err.message : 'Failed to subscribe.');
      }
    });
  };

  const handleUnsubscribe = (regId: string) => {
    startTransition(async () => {
      setErrorMsg(null);
      setSuccessMsg(null);
      try {
        await unsubscribeMonitor(regId);
        setSubscriptions((prev) => prev.filter((s) => s.regulation_id !== regId));
        setSuccessMsg('Source removed from active monitoring.');
      } catch (err: unknown) {
        setErrorMsg(err instanceof Error ? err.message : 'Failed to unsubscribe.');
      }
    });
  };

  const handleCrawlNow = async (src: MonitoredSourceItem) => {
    if (!canCrawl) {
      openUpgradeModal('Portal Crawler', 'growth');
      return;
    }
    setCrawlingId(src.id);
    setErrorMsg(null);
    setSuccessMsg(null);
    try {
      await triggerSourceCrawl(src.id);
      setSuccessMsg(`Check queued for "${src.name}". The background worker will poll this portal shortly.`);
      setTimeout(() => {
        refreshAll();
      }, 2500);
    } catch (err: unknown) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to queue portal crawl.');
    } finally {
      setCrawlingId(null);
    }
  };

  const queue = status?.queue;

  return (
    <div className="mx-auto max-w-6xl space-y-8 py-4 sm:py-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-5">
        <div className="space-y-2">
          <div className="inline-flex items-center gap-2 rounded-full border border-[#c7dfdd] bg-[#e8f5f4] px-3.5 py-1 text-xs font-semibold text-[#0d6e6e]">
            <Radio className="h-3.5 w-3.5" />
            <span>Regulatory Intelligence &amp; Compliance Impact Center</span>
          </div>
          <h1 className="text-3xl font-extrabold tracking-tight text-slate-900">
            Compliance <span className="text-[#0d6e6e]">Impact Center</span>
          </h1>
          <p className="max-w-2xl text-sm text-slate-600 leading-relaxed">
            Monitor official Bangladesh sources, inspect exact legal requirements, map them to your company SOPs,
            identify potential vulnerabilities, and review SME-ready corrective actions.
            {companyContext?.company_name && (
              <span className="block mt-1 text-xs text-[#0d6e6e] font-medium">
                Active context: {companyContext.company_name} ({companyContext.industry || 'Bangladesh'}) &middot; {companyContext.uploaded_sops_count} uploaded SOP(s)
              </span>
            )}
          </p>
        </div>

        {/* Quota & Refresh */}
        <div className="flex items-center gap-3 shrink-0">
          <div className="rounded-2xl border border-[#dce9e7] bg-white px-5 py-3 shadow-2xs flex items-center gap-4">
            <div>
              <span className="block text-[11px] font-medium text-slate-500">Monitored Quota</span>
              <div className="mt-0.5 flex items-baseline gap-1 font-mono tabular-nums">
                <span className="text-xl font-extrabold text-slate-900">{usageCount}</span>
                <span className="text-xs text-slate-500">/ {canSubscribe ? quotaLimit : 0} sources</span>
              </div>
            </div>
            {!canSubscribe && (
              <button
                type="button"
                onClick={() => openUpgradeModal('Continuous Regulatory Monitoring', 'starter')}
                className="rounded-full bg-[#0d6e6e] hover:bg-[#0a5959] px-4 py-1.5 text-xs font-semibold text-white transition-colors"
              >
                Unlock
              </button>
            )}
          </div>

          <button
            type="button"
            onClick={refreshAll}
            disabled={refreshing}
            className="inline-flex h-11 items-center gap-1.5 rounded-full border border-[#dce9e7] bg-white px-4 text-xs font-semibold text-slate-700 shadow-2xs transition-colors hover:border-[#b7d6d4] hover:text-[#0d6e6e] disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${refreshing ? 'animate-spin' : ''}`} />
            <span>Refresh</span>
          </button>
        </div>
      </div>

      {/* Live Real-Data & Worker Telemetry Strip */}
      <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-3">
        {[
          { label: 'Active Sources', val: connectorsData?.summary.total_connectors ?? status?.total_sources ?? sources.length, cls: 'text-slate-900' },
          { label: 'Acquired Docs', val: acquiredDocs.length, cls: 'text-[#0d6e6e]' },
          { label: 'Provisions', val: provisionCounts?.total ?? provisions.length, cls: 'text-slate-900' },
          { label: 'Pending Review', val: provisionCounts?.pending_review ?? 0, cls: (provisionCounts?.pending_review ?? 0) > 0 ? 'text-amber-700' : 'text-slate-700' },
          { label: 'Verified Legal', val: provisionCounts?.verified ?? verifiedIntel.length, cls: 'text-[#0d6e6e]' },
          { label: 'TLS / Failing', val: (connectorsData?.summary.tls_errors ?? 0) + (connectorsData?.summary.failed ?? 0), cls: ((connectorsData?.summary.tls_errors ?? 0) + (connectorsData?.summary.failed ?? 0)) > 0 ? 'text-rose-700' : 'text-slate-700' },
          { label: 'Jobs Pending', val: queue?.pending ?? 0, cls: 'text-slate-800' },
        ].map((item) => (
          <div
            key={item.label}
            className="rounded-2xl border border-[#dce9e7] bg-white px-4 py-3 text-center shadow-2xs"
          >
            <div className={`text-xl font-extrabold font-mono tabular-nums ${item.cls}`}>{item.val}</div>
            <div className="mt-0.5 text-[10px] font-semibold uppercase tracking-wider text-slate-500">
              {item.label}
            </div>
          </div>
        ))}
      </div>

      {/* Messages */}
      {successMsg && (
        <div className="flex items-center justify-between gap-3 rounded-2xl border border-[#b7d6d4] bg-[#e8f5f4] px-4 py-3 text-xs font-medium text-[#0d6e6e]">
          <span className="flex items-center gap-2">
            <CheckCircle2 className="h-4 w-4 shrink-0" />
            {successMsg}
          </span>
          <button
            type="button"
            onClick={() => setSuccessMsg(null)}
            className="font-bold text-[#0d6e6e] hover:opacity-75"
          >
            ×
          </button>
        </div>
      )}
      {errorMsg && (
        <div className="flex items-center justify-between gap-3 rounded-2xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs font-medium text-rose-800">
          <span className="flex items-center gap-2">
            <AlertTriangle className="h-4 w-4 shrink-0 text-rose-600" />
            {errorMsg}
          </span>
          <button
            type="button"
            onClick={() => setErrorMsg(null)}
            className="font-bold text-rose-700 hover:opacity-75"
          >
            ×
          </button>
        </div>
      )}

      {/* Free Plan Lock Banner */}
      {!canSubscribe && (
        <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 rounded-[24px] border border-[#c7dfdd] bg-[#f2f9f8] p-6">
          <div className="space-y-1">
            <div className="flex items-center gap-2">
              <Lock className="h-4 w-4 text-[#0d6e6e]" />
              <h3 className="text-sm font-bold text-slate-900">
                Automated Source Monitoring is Locked
              </h3>
            </div>
            <p className="max-w-xl text-xs leading-relaxed text-slate-600">
              Free plans include access to the curated Regulatory News Feed. Upgrade to Starter,
              Growth, or Professional to activate continuous portal polling and alerts.
            </p>
          </div>
          <button
            type="button"
            onClick={() => openUpgradeModal('Continuous Regulatory Monitoring', 'starter')}
            className="inline-flex h-10 shrink-0 items-center rounded-full bg-[#0d6e6e] px-5 text-xs font-semibold text-white hover:bg-[#0a5959] transition-colors"
          >
            Upgrade Plan
          </button>
        </div>
      )}

      <RealIntelligenceTabs
        activeTab={activeTab}
        onTabChange={setActiveTab}
        connectorsData={connectorsData}
        acquiredDocs={acquiredDocs}
        provisions={provisions}
        provisionCounts={provisionCounts}
        verifiedIntel={verifiedIntel}
        demoCount={sources.filter((s) => intelMap[s.id]?.is_demo_benchmark).length}
        syncingConnectorId={syncingConnectorId}
        onSyncConnector={handleSyncConnector}
        onProvisionReviewed={refreshAll}
        formatTs={formatTs}
        sourcesSlot={
          <div className="space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-base font-bold text-slate-900">
                Monitored Portal Subscription Streams
              </h2>
              <span className="text-xs text-slate-500">
                {sources.length} stream{sources.length === 1 ? '' : 's'}
              </span>
            </div>
            <div className="grid gap-3">
              {sources.map((src) => {
                const subscribed = isSubscribed(src.regulation_id);
                const fetchStatus = src.source_fetch_status || 'PENDING';
                return (
                  <div
                    key={src.id}
                    className="rounded-2xl border border-[#dce9e7] bg-white p-5 flex flex-col lg:flex-row lg:items-center justify-between gap-4"
                  >
                    <div className="space-y-1.5 min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-sm font-bold text-slate-900">{src.name}</span>
                        <span className={`rounded-full border px-2 py-0.5 text-[10px] font-semibold ${statusPillClasses('fetch', fetchStatus)}`}>
                          Fetch: {fetchStatus}{src.http_response_status ? ` (${src.http_response_status})` : ''}
                        </span>
                      </div>
                      {src.url && (
                        <a href={src.url} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 font-mono text-[11px] text-[#0d6e6e] hover:underline">
                          <span className="truncate max-w-[360px]">{src.url}</span>
                          <ExternalLink className="h-3 w-3 shrink-0" />
                        </a>
                      )}
                      <div className="text-[11px] text-slate-500">
                        Last poll: <span className="font-mono">{formatTs(src.last_successful_fetch || src.last_attempted_fetch)}</span>
                      </div>
                    </div>
                    <div className="flex flex-wrap items-center gap-2 shrink-0">
                      <button
                        type="button"
                        onClick={() => handleCrawlNow(src)}
                        disabled={crawlingId === src.id}
                        className="inline-flex h-9 items-center gap-1.5 rounded-full border border-[#c7dfdd] bg-[#f4fafa] hover:bg-[#e8f5f4] px-4 text-xs font-semibold text-[#0d6e6e] disabled:opacity-50"
                      >
                        <RefreshCw className={`h-3.5 w-3.5 ${crawlingId === src.id ? 'animate-spin' : ''}`} />
                        <span>Check Now</span>
                      </button>
                      {subscribed ? (
                        <button
                          type="button"
                          onClick={() => handleUnsubscribe(src.regulation_id)}
                          disabled={isPending}
                          className="inline-flex h-9 items-center gap-1.5 rounded-full border border-rose-200 bg-rose-50 px-4 text-xs font-semibold text-rose-700 disabled:opacity-50"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                          <span>Unsubscribe</span>
                        </button>
                      ) : (
                        <button
                          type="button"
                          onClick={() => handleSubscribe(src.regulation_id)}
                          disabled={isPending}
                          className="inline-flex h-9 items-center gap-1.5 rounded-full bg-[#0d6e6e] px-4 text-xs font-semibold text-white hover:bg-[#0a5959] disabled:opacity-50"
                        >
                          <Plus className="h-3.5 w-3.5" />
                          <span>Subscribe</span>
                        </button>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        }
        demoSlot={
          <div className="grid gap-4">
            {sources.map((src) => {
              const intel = intelMap[src.id];
              const cs = intel?.card_sections;
              const findings = cs?.E_compliance_findings?.items || [];
              const actions = cs?.F_recommended_corrective_action?.items || [];
              const sops = cs?.D_related_sops_and_controls?.items || [];
              return (
                <div key={src.id} className="rounded-[24px] border border-amber-200 bg-white p-6 space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="rounded-full border border-amber-300 bg-amber-50 px-2.5 py-0.5 text-[10px] font-bold text-amber-900">
                        DEMO / HYPOTHETICAL
                      </span>
                      <span className="text-sm font-bold text-slate-900">{src.regulation_title}</span>
                    </div>
                    <Link
                      href={`/monitoring/${encodeURIComponent(src.id)}`}
                      className="inline-flex items-center gap-1 text-xs font-bold text-[#0d6e6e] hover:underline"
                    >
                      <span>Open Demo Dossier</span>
                      <ArrowRight className="h-3.5 w-3.5" />
                    </Link>
                  </div>
                  {cs && (
                    <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-[11px]">
                      <div className="rounded-xl border border-slate-100 bg-slate-50 p-3">
                        <span className="block text-[10px] font-bold uppercase text-slate-500">A. Requirement Status</span>
                        <p className="mt-1 text-amber-900 font-medium">{cs.A_verified_legal_requirement?.text}</p>
                      </div>
                      <div className="rounded-xl border border-slate-100 bg-slate-50 p-3">
                        <span className="block text-[10px] font-bold uppercase text-slate-500">E. Findings ({findings.length}) &middot; SOPs ({sops.length})</span>
                        <p className="mt-1 text-slate-700">{findings[0]?.title || 'Quarantined demo record.'}</p>
                      </div>
                      <div className="rounded-xl border border-slate-100 bg-slate-50 p-3">
                        <span className="block text-[10px] font-bold uppercase text-slate-500">F. Verification Note</span>
                        <p className="mt-1 text-slate-700">{actions[0]?.required_action || 'Not a compliance order.'}</p>
                      </div>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        }
      />
    </div>
  );
}
