import React from 'react';
import { MonitoringClient } from './MonitoringClient';
import {
  MeResponse,
  MonitoredSourceItem,
  MonitoredSubscriptionItem,
  MonitoringStatusResponse,
} from '@/lib/types';
import {
  AcquiredDocumentItem,
  ExtractedProvisionItem,
  GovConnectorsResponse,
  ProvisionCounts,
  VerifiedIntelligenceItem,
} from '@/lib/api';
import { getServerApiBase, getAuthHeaders } from '@/lib/serverApi';

export const dynamic = 'force-dynamic';
export const revalidate = 0;

export default async function MonitoringPage() {
  const apiBase = getServerApiBase();
  const authHeaders = await getAuthHeaders();

  let initialSources: MonitoredSourceItem[] = [];
  let initialSubscriptions: MonitoredSubscriptionItem[] = [];
  let initialStatus: MonitoringStatusResponse | null = null;
  let initialIntelligence: Record<string, unknown>[] = [];
  let initialConnectors: GovConnectorsResponse | null = null;
  let initialAcquiredDocs: AcquiredDocumentItem[] = [];
  let initialProvisions: ExtractedProvisionItem[] = [];
  let initialProvisionCounts: ProvisionCounts | null = null;
  let initialVerifiedIntel: VerifiedIntelligenceItem[] = [];
  let companyContext: { company_name?: string | null; industry?: string | null; country: string; uploaded_sops_count: number } | null = null;
  let canSubscribe = false;
  let canCrawl = false;
  let quotaLimit = 0;

  try {
    const [sourcesRes, subsRes, meRes, statusRes, intelRes, connRes, docsRes, provRes, verIntelRes] = await Promise.all([
      fetch(`${apiBase}/monitoring/sources`, { headers: authHeaders, cache: 'no-store' }),
      fetch(`${apiBase}/monitoring/subscriptions`, { headers: authHeaders, cache: 'no-store' }),
      fetch(`${apiBase}/me`, { headers: authHeaders, cache: 'no-store' }),
      fetch(`${apiBase}/monitoring/status`, { headers: authHeaders, cache: 'no-store' }),
      fetch(`${apiBase}/monitoring/intelligence`, { headers: authHeaders, cache: 'no-store' }),
      fetch(`${apiBase}/monitoring/connectors`, { headers: authHeaders, cache: 'no-store' }),
      fetch(`${apiBase}/monitoring/acquired-documents?limit=50`, { headers: authHeaders, cache: 'no-store' }),
      fetch(`${apiBase}/monitoring/provisions?limit=150`, { headers: authHeaders, cache: 'no-store' }),
      fetch(`${apiBase}/monitoring/verified-intelligence`, { headers: authHeaders, cache: 'no-store' }),
    ]);

    if (sourcesRes.ok) {
      const sData = await sourcesRes.json();
      initialSources = sData.sources || [];
    }
    if (subsRes.ok) {
      const subData = await subsRes.json();
      initialSubscriptions = subData.subscriptions || [];
    }
    if (statusRes.ok) {
      initialStatus = (await statusRes.json()) as MonitoringStatusResponse;
    }
    if (intelRes.ok) {
      const intelData = await intelRes.json();
      initialIntelligence = intelData.items || [];
      companyContext = intelData.company_context || null;
    }
    if (connRes.ok) {
      initialConnectors = (await connRes.json()) as GovConnectorsResponse;
    }
    if (docsRes.ok) {
      const dData = await docsRes.json();
      initialAcquiredDocs = dData.documents || [];
    }
    if (provRes.ok) {
      const pData = await provRes.json();
      initialProvisions = pData.provisions || [];
      initialProvisionCounts = pData.counts || null;
    }
    if (verIntelRes.ok) {
      const vData = await verIntelRes.json();
      initialVerifiedIntel = vData.items || [];
    }
    if (meRes.ok) {
      const meData = (await meRes.json()) as MeResponse;
      const alertsLvl = meData.capabilities?.personalized_alerts?.current_level;
      canSubscribe = Boolean(alertsLvl && alertsLvl !== 'off');
      const crawlLvl = meData.capabilities?.portal_crawler?.current_level;
      canCrawl = crawlLvl === 'on';

      // Read quota accurately from usage meters (MeResponse returns usage[], not limits{})
      const monitorMeter = meData.usage?.find((m) => m.metric === 'monitored_sources');
      quotaLimit = monitorMeter ? monitorMeter.limit : (meData.limits?.monitored_sources || 0);
    }
  } catch (e) {
    console.error('Failed to load initial monitoring data on server', e);
  }

  return (
    <MonitoringClient
      initialSources={initialSources}
      initialSubscriptions={initialSubscriptions}
      initialStatus={initialStatus}
      initialIntelligence={initialIntelligence}
      initialConnectors={initialConnectors}
      initialAcquiredDocs={initialAcquiredDocs}
      initialProvisions={initialProvisions}
      initialProvisionCounts={initialProvisionCounts}
      initialVerifiedIntel={initialVerifiedIntel}
      companyContext={companyContext}
      canSubscribe={canSubscribe}
      canCrawl={canCrawl}
      quotaLimit={quotaLimit}
    />
  );
}
