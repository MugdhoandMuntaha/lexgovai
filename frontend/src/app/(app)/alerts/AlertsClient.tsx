'use client';

import React, { useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import {
  Bell,
  AlertTriangle,
  ShieldAlert,
  CheckCircle2,
  Clock,
  ExternalLink,
  ChevronRight,
  Filter,
  Send,
  MessageSquare,
  Mail,
  Smartphone,
  Eye,
  Settings,
  Sliders,
  Check,
} from 'lucide-react';
import {
  AlertItem,
  AlertDeliveryItem,
  EmailNotificationStatus,
  getAlertDeliveries,
  acknowledgeAlert,
  sendTestEmailNotification,
} from '@/lib/api';
import { AlertsNavTabs } from '@/components/AlertsNavTabs';

interface AlertsClientProps {
  initialAlerts: AlertItem[];
  userRole: string;
  channelsData: {
    email?: {
      address?: string;
      verified?: boolean;
      opted_out?: boolean;
      smtp_status?: 'not_configured' | 'configured' | 'connection_error';
      sender_masked?: string | null;
    };
  } | null;
  emailStatus?: EmailNotificationStatus | null;
  currentParams: { status?: string; severity?: string };
}

export function AlertsClient({
  initialAlerts,
  userRole,
  channelsData,
  emailStatus,
  currentParams,
}: AlertsClientProps) {
  const router = useRouter();
  const [alerts, setAlerts] = useState<AlertItem[]>(initialAlerts);
  const [selectedAlert, setSelectedAlert] = useState<AlertItem | null>(null);
  const [deliveries, setDeliveries] = useState<AlertDeliveryItem[]>([]);
  const [loadingDeliveries, setLoadingDeliveries] = useState(false);
  const [ackingId, setAckingId] = useState<string | null>(null);
  const [testEmailBusy, setTestEmailBusy] = useState(false);
  const [testEmailMsg, setTestEmailMsg] = useState<{ kind: 'ok' | 'err'; text: string } | null>(null);

  const smtpStatus = emailStatus?.status || channelsData?.email?.smtp_status || 'not_configured';
  const emailVerified = Boolean(channelsData?.email?.verified);

  const handleQuickTestEmail = async () => {
    setTestEmailBusy(true);
    setTestEmailMsg(null);
    try {
      const res = await sendTestEmailNotification({ severity: 'high' });
      if (res.status === 'sent' || res.status === 'smtp_accepted') {
        setTestEmailMsg({
          kind: 'ok',
          text: `${res.status === 'sent' ? 'SENT' : 'SMTP Accepted'} via ${res.provider} (${res.recipient_masked || 'verified email'}). ${res.note || ''}`,
        });
      } else if (res.status === 'not_configured') {
        setTestEmailMsg({
          kind: 'err',
          text: 'Email provider is Not Configured on the server.',
        });
      } else {
        setTestEmailMsg({
          kind: 'err',
          text: res.error || 'Failed to send test email.',
        });
      }
    } catch (err: unknown) {
      setTestEmailMsg({
        kind: 'err',
        text: err instanceof Error ? err.message : 'Failed to send test email.',
      });
    } finally {
      setTestEmailBusy(false);
    }
  };

  const handleAcknowledge = async (alertId: string) => {
    setAckingId(alertId);
    try {
      const res = await acknowledgeAlert(alertId, 'in_app');
      setAlerts((prev) =>
        prev.map((a) => (a.id === alertId ? { ...a, status: 'acknowledged', acked_at: new Date().toISOString() } : a))
      );
      if (selectedAlert && selectedAlert.id === alertId) {
        setSelectedAlert((prev) => (prev ? { ...prev, status: 'acknowledged', acked_at: new Date().toISOString() } : null));
      }
    } catch (err) {
      console.error('Failed to acknowledge alert:', err);
    } finally {
      setAckingId(null);
    }
  };

  const openDeliveryAudit = async (alert: AlertItem) => {
    setSelectedAlert(alert);
    setLoadingDeliveries(true);
    try {
      const res = await getAlertDeliveries(alert.id);
      setDeliveries(res.deliveries || []);
    } catch (err) {
      console.error('Failed to load deliveries:', err);
      setDeliveries([]);
    } finally {
      setLoadingDeliveries(false);
    }
  };

  const getSeverityBadge = (severity: string) => {
    switch (severity.toLowerCase()) {
      case 'critical':
        return 'bg-rose-100 text-rose-800 border-rose-200';
      case 'high':
        return 'bg-amber-100 text-amber-800 border-amber-200';
      case 'medium':
        return 'bg-indigo-100 text-indigo-800 border-indigo-200';
      default:
        return 'bg-slate-100 text-slate-700 border-slate-200';
    }
  };

  const getStatusBadge = (status: string) => {
    switch (status.toLowerCase()) {
      case 'acknowledged':
        return 'bg-emerald-100 text-emerald-800 border-emerald-200';
      case 'escalated':
        return 'bg-rose-100 text-rose-800 border-rose-300 font-bold';
      case 'held':
        return 'bg-sky-100 text-sky-800 border-sky-200';
      case 'sent':
        return 'bg-indigo-100 text-indigo-800 border-indigo-200';
      default:
        return 'bg-slate-100 text-slate-700 border-slate-200';
    }
  };

  return (
    <div className="space-y-6">
      <AlertsNavTabs />
      {/* Top Header Banner */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 p-6 rounded-3xl bg-slate-900 text-white shadow-sm">
        <div className="space-y-1">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-emerald-500/20 text-emerald-300 text-xs font-semibold">
            <ShieldAlert className="w-3.5 h-3.5" />
            <span>Multi-Channel Compliance Notification Center</span>
          </div>
          <h1 className="text-xl sm:text-2xl font-black tracking-tight">Alert Center</h1>
          <p className="text-xs sm:text-sm text-slate-300 max-w-2xl leading-relaxed">
            Severity-aware notification routing for Bangladeshi SMEs. Connect your email, verified mobile SMS, and WhatsApp to never miss a regulatory gazette change or compliance filing deadline.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <Link
            href="/settings/notifications"
            className="px-4 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-white text-xs font-semibold flex items-center gap-1.5 transition-all border border-slate-700"
          >
            <Settings className="w-4 h-4 text-emerald-400" />
            <span>Preferences</span>
          </Link>
          {['owner', 'admin'].includes(userRole) && (
            <Link
              href="/settings/alert-routing"
              className="px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-semibold flex items-center gap-1.5 transition-all shadow-xs"
            >
              <Sliders className="w-4 h-4" />
              <span>Routing Rules</span>
            </Link>
          )}
        </div>
      </div>

      {/* Filter Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-4 p-4 rounded-2xl bg-white border border-slate-200/90 shadow-2xs">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs font-semibold text-slate-500 mr-2 flex items-center gap-1">
            <Filter className="w-3.5 h-3.5" /> Filter by:
          </span>

          {['all', 'critical', 'high', 'medium', 'low'].map((sev) => {
            const isActive = (currentParams.severity || 'all') === sev;
            return (
              <button
                key={sev}
                onClick={() => {
                  const url = new URL(window.location.href);
                  if (sev === 'all') url.searchParams.delete('severity');
                  else url.searchParams.set('severity', sev);
                  router.push(url.pathname + url.search);
                }}
                className={`px-3 py-1.5 rounded-xl text-xs font-semibold capitalize transition-all ${
                  isActive
                    ? 'bg-slate-900 text-white shadow-xs'
                    : 'bg-slate-100 hover:bg-slate-200 text-slate-700'
                }`}
              >
                {sev}
              </button>
            );
          })}
        </div>

        <div className="flex items-center gap-2 text-xs text-slate-500 font-medium">
          <span>{alerts.length} alerts in workspace</span>
        </div>
      </div>

      {/* Main Alert List Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 space-y-3">
          {alerts.length === 0 ? (
            <div className="p-12 text-center rounded-3xl bg-white border border-slate-200/90 space-y-3">
              <CheckCircle2 className="w-10 h-10 text-emerald-500 mx-auto" />
              <h3 className="text-base font-bold text-slate-900">All clear! No alerts matching filter</h3>
              <p className="text-xs text-slate-500 max-w-sm mx-auto">
                No high-risk regulatory updates, impending deadlines, or overdue acknowledgments detected for this filter.
              </p>
            </div>
          ) : (
            alerts.map((alert) => {
              const isAcked = alert.status === 'acknowledged';
              const isEscalated = alert.status === 'escalated';
              const p = alert.event_payload || {};

              return (
                <div
                  key={alert.id}
                  className={`p-5 rounded-2xl bg-white border transition-all shadow-2xs hover:shadow-sm space-y-3 ${
                    isEscalated ? 'border-rose-300 bg-rose-50/20' : 'border-slate-200/90'
                  }`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span className={`px-2.5 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-wider border ${getSeverityBadge(alert.severity)}`}>
                        {alert.severity}
                      </span>
                      <span className={`px-2 py-0.5 rounded-full text-[10px] font-medium border ${getStatusBadge(alert.status)}`}>
                        {alert.status.replace('_', ' ')}
                      </span>
                      {alert.escalation_level > 0 && (
                        <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-rose-600 text-white shadow-2xs">
                          Escalation Lvl {alert.escalation_level}
                        </span>
                      )}
                    </div>

                    <span className="text-[11px] text-slate-600 font-mono">
                      {new Date(alert.created_at).toLocaleString('en-GB', { timeZone: 'Asia/Dhaka' })} BST
                    </span>
                  </div>

                  <div>
                    <h3 className="text-sm font-bold text-slate-900">
                      {p.law_title || p.finding_title || p.title || alert.event_type.replace(/_/g, ' ').toUpperCase()}
                    </h3>
                    <p className="text-xs text-slate-600 mt-1 line-clamp-2 leading-relaxed">
                      {p.summary || p.document_title || 'Compliance notification detected by monitoring agent.'}
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-slate-100">
                    <div className="flex items-center gap-3 text-xs text-slate-500">
                      {p.domain_tag && (
                        <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-600 font-medium text-[11px]">
                          #{p.domain_tag}
                        </span>
                      )}
                      <span>Recipient: {alert.recipient_name || alert.recipient_email || 'Compliance Officer'}</span>
                    </div>

                    <div className="flex items-center gap-2">
                      <button
                        onClick={() => openDeliveryAudit(alert)}
                        className="px-3 py-1.5 rounded-xl bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-semibold flex items-center gap-1 transition-all"
                      >
                        <Eye className="w-3.5 h-3.5" />
                        <span>Audit Log</span>
                      </button>

                      {alert.ack_required && !isAcked && (
                        <button
                          onClick={() => handleAcknowledge(alert.id)}
                          disabled={ackingId === alert.id}
                          className="px-3 py-1.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-bold flex items-center gap-1 shadow-xs transition-all disabled:opacity-50"
                        >
                          <Check className="w-3.5 h-3.5" />
                          <span>{ackingId === alert.id ? 'Acknowledging...' : 'Acknowledge'}</span>
                        </button>
                      )}

                      {p.link && (
                        <Link
                          href={p.link}
                          className="px-3 py-1.5 rounded-xl bg-slate-900 hover:bg-slate-800 text-white text-xs font-semibold flex items-center gap-1 transition-all"
                        >
                          <span>View Detail</span>
                          <ChevronRight className="w-3.5 h-3.5" />
                        </Link>
                      )}
                    </div>
                  </div>
                </div>
              );
            })
          )}
        </div>

        {/* Right Sidebar: Delivery Audit & Channel Health */}
        <div className="space-y-6">
          {/* Quick Channels Health Widget */}
          <div className="p-5 rounded-3xl bg-white border border-slate-200/90 shadow-2xs space-y-4">
            <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500">Communication Channels</h3>

            <div className="space-y-3">
              {/* Email Address (Gmail SMTP) */}
              <div className="p-3 rounded-2xl bg-slate-50 border border-slate-200/80 space-y-2.5 text-xs">
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-2 min-w-0">
                    <Mail className="w-4 h-4 text-[#0D6E6E] shrink-0" />
                    <div className="min-w-0">
                      <div className="font-semibold text-slate-900">Email Address</div>
                      <div className="text-[11px] text-slate-600 truncate font-mono">
                        {channelsData?.email?.address || 'Not set'}
                      </div>
                    </div>
                  </div>
                  {smtpStatus === 'configured' ? (
                    <span className="shrink-0 px-2 py-0.5 rounded-full text-[10px] font-bold bg-[#E8F5F4] text-[#0D6E6E] border border-[#B6DFDC]">
                      Configured
                    </span>
                  ) : smtpStatus === 'connection_error' ? (
                    <span className="shrink-0 px-2 py-0.5 rounded-full text-[10px] font-bold bg-rose-100 text-rose-800 border border-rose-200">
                      Connection Error
                    </span>
                  ) : (
                    <span className="shrink-0 px-2 py-0.5 rounded-full text-[10px] font-bold bg-amber-100 text-amber-800 border border-amber-200">
                      Not Configured
                    </span>
                  )}
                </div>

                <div className="flex items-center justify-between gap-2 pt-2 border-t border-slate-200/70">
                  <span className={`text-[11px] font-medium ${emailVerified ? 'text-[#0D6E6E]' : 'text-amber-700'}`}>
                    {emailVerified ? 'Recipient verified' : 'Verification required'}
                  </span>
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={handleQuickTestEmail}
                      disabled={testEmailBusy || smtpStatus !== 'configured' || !emailVerified}
                      className="px-2.5 py-1 rounded-lg bg-[#0D6E6E] hover:bg-[#0A5A5A] text-white text-[11px] font-semibold flex items-center gap-1 transition-colors disabled:opacity-45 disabled:cursor-not-allowed"
                    >
                      <Send className="w-3 h-3" />
                      <span>{testEmailBusy ? 'Sending...' : 'Test Email'}</span>
                    </button>
                    {!emailVerified && (
                      <Link href="/settings/notifications" className="text-[11px] text-[#0D6E6E] font-semibold hover:underline">
                        Verify
                      </Link>
                    )}
                  </div>
                </div>

                {testEmailMsg && (
                  <p className={`text-[11px] leading-snug ${testEmailMsg.kind === 'ok' ? 'text-[#0D6E6E]' : 'text-rose-700'}`}>
                    {testEmailMsg.text}
                  </p>
                )}
              </div>

              {/* SMS Mobile — Coming Soon */}
              <div className="flex items-center justify-between text-xs p-3 rounded-2xl bg-slate-50/70 border border-slate-200/70 opacity-80">
                <div className="flex items-center gap-2">
                  <Smartphone className="w-4 h-4 text-slate-400" />
                  <div>
                    <div className="font-semibold text-slate-700">SMS Mobile</div>
                    <div className="text-[11px] text-slate-500">Not active in Gmail-only MVP</div>
                  </div>
                </div>
                <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-slate-200 text-slate-600">
                  Coming Soon
                </span>
              </div>

              {/* WhatsApp Business — Coming Soon */}
              <div className="flex items-center justify-between text-xs p-3 rounded-2xl bg-slate-50/70 border border-slate-200/70 opacity-80">
                <div className="flex items-center gap-2">
                  <MessageSquare className="w-4 h-4 text-slate-400" />
                  <div>
                    <div className="font-semibold text-slate-700">WhatsApp Business</div>
                    <div className="text-[11px] text-slate-500">Not active in Gmail-only MVP</div>
                  </div>
                </div>
                <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-slate-200 text-slate-600">
                  Coming Soon
                </span>
              </div>
            </div>
          </div>

          {/* Selected Alert Delivery Attempt Logs */}
          {selectedAlert && (
            <div className="p-5 rounded-3xl bg-white border border-slate-200/90 shadow-2xs space-y-4">
              <div className="flex items-center justify-between">
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500">Delivery Audit Trail</h3>
                <button
                  onClick={() => setSelectedAlert(null)}
                  className="text-xs text-slate-600 hover:text-slate-800 font-bold"
                >
                  Close
                </button>
              </div>

              <div className="text-xs text-slate-600">
                <span className="font-semibold text-slate-900">Alert ID:</span> {selectedAlert.id}
              </div>

              {loadingDeliveries ? (
                <div className="py-6 text-center text-xs text-slate-600">Loading delivery records...</div>
              ) : deliveries.length === 0 ? (
                <div className="py-6 text-center text-xs text-slate-600">No delivery attempts recorded yet.</div>
              ) : (
                <div className="space-y-2">
                  {deliveries.map((del) => {
                    const statusLabel =
                      del.status === 'smtp_accepted'
                        ? 'SMTP Accepted'
                        : del.status === 'not_configured'
                        ? 'Not Configured'
                        : del.status === 'rate_limited'
                        ? 'Rate Limited'
                        : del.status;
                    const badgeCls =
                      del.status === 'delivered'
                        ? 'bg-emerald-100 text-emerald-800'
                        : del.status === 'smtp_accepted'
                        ? 'bg-[#E8F5F4] text-[#0D6E6E]'
                        : del.status === 'sent'
                        ? 'bg-slate-200 text-slate-800'
                        : del.status === 'not_configured' || del.status === 'rate_limited'
                        ? 'bg-amber-100 text-amber-800'
                        : 'bg-rose-100 text-rose-800';
                    return (
                      <div key={del.id} className="p-3 rounded-2xl bg-slate-50 border border-slate-100 text-xs space-y-1">
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-bold text-slate-800 uppercase text-[11px]">{del.channel} ({del.provider})</span>
                          <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${badgeCls}`}>
                            {statusLabel}
                          </span>
                        </div>
                        <div className="text-[11px] text-slate-600">
                          Attempt {del.attempt}
                          {del.status === 'smtp_accepted' ? ' • Accepted by SMTP (inbox delivery not confirmed)' : ''}
                        </div>
                        {del.error_code && (
                          <div className="text-[11px] text-rose-600 font-mono break-all">{del.error_code}</div>
                        )}
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
