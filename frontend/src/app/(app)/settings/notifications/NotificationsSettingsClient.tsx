'use client';

import React, { useState, useTransition } from 'react';
import {
  Bell,
  Mail,
  MessageSquare,
  Smartphone,
  ShieldCheck,
  CheckCircle2,
  AlertTriangle,
  Save,
  Send,
  RefreshCw,
  Check,
  History,
  Plus,
  Trash2,
  Users,
  Edit3,
  X,
} from 'lucide-react';
import {
  EmailHistoryItem,
  EmailNotificationStatus,
  WorkspaceEmailRecipient,
  confirmWorkspaceRecipientVerification,
  createWorkspaceEmailRecipient,
  deleteWorkspaceEmailRecipient,
  getEmailNotificationHistory,
  getEmailNotificationStatus,
  listWorkspaceEmailRecipients,
  requestWorkspaceRecipientVerification,
  sendTestEmailNotification,
  updateAlertPreferences,
  updateWorkspaceEmailRecipient,
} from '@/lib/api';
import { AlertsNavTabs } from '@/components/AlertsNavTabs';

interface NotificationsSettingsClientProps {
  initialPreferences: Record<string, Record<string, boolean>>;
  catalog: string[];
  initialChannels: {
    email: {
      address: string;
      raw_hint?: string;
      verified: boolean;
      opted_out: boolean;
      smtp_status?: 'not_configured' | 'configured' | 'connection_error';
      sender_masked?: string | null;
      provider?: string;
    };
    sms?: { status?: string; available?: boolean; address?: string | null; verified?: boolean; opted_out?: boolean; locale?: string } | null;
    whatsapp?: { status?: string; available?: boolean; address?: string | null; verified?: boolean; opted_in?: boolean; opted_out?: boolean } | null;
  } | null;
  initialEmailStatus?: EmailNotificationStatus | null;
  initialEmailHistory?: EmailHistoryItem[];
  initialRecipients?: WorkspaceEmailRecipient[];
}

const ALERT_CATEGORIES = [
  { id: 'regulatory_updates', label: 'Regulatory Updates' },
  { id: 'sop_gaps', label: 'SOP Gaps' },
  { id: 'deadlines', label: 'Deadlines' },
  { id: 'critical_findings', label: 'Critical Findings' },
  { id: 'monitoring_health', label: 'Monitoring Health' },
];

const EVENT_METADATA: Record<string, { label: string; description: string; category: string }> = {
  regulation_change_detected: {
    label: 'Bangladesh Gazette & Law Updates',
    description: 'Alert when a monitored government gazette or statutory enactment is updated',
    category: 'Regulatory Intelligence',
  },
  law_amendment_watched: {
    label: 'Watched Law Amendments',
    description: 'Notification when an act or regulation on your watchlist changes',
    category: 'Regulatory Intelligence',
  },
  deadline_reminder: {
    label: 'Compliance Deadlines (14 / 7 / 1 Day)',
    description: 'Upcoming statutory filing and tax compliance deadline alerts',
    category: 'Deadlines & Tasks',
  },
  high_risk_finding: {
    label: 'High & Critical Risk Findings',
    description: 'Critical gap or severe compliance risk discovered during SOP analysis',
    category: 'Impact Analysis',
  },
  finding_review_needed: {
    label: 'Peer Finding Review Required',
    description: 'When human legal review is requested on an analysis finding',
    category: 'Team Collaboration',
  },
  export_ready: {
    label: 'Document Studio Export Ready',
    description: 'Notification when your generated compliance report is ready',
    category: 'Document Studio',
  },
  source_blocked_or_failing: {
    label: 'Crawler & Source Outage Alerts',
    description: 'Portal crawler failure, timeout, or access block detected (Admins only)',
    category: 'System Health',
  },
  quota_nearing_limit: {
    label: 'Quota & Usage Alerts (80% / 100%)',
    description: 'When monthly analysis or storage capacity approaches limit',
    category: 'Account & Billing',
  },
  security_event: {
    label: 'Security & Sign-in Alerts',
    description: 'New device sign-in, password reset, or API key generation',
    category: 'Security',
  },
  ack_overdue_escalation: {
    label: 'Unacknowledged Alert Escalations',
    description: 'Escalation notification when a critical alert remains unacknowledged',
    category: 'System Health',
  },
};

function getErrorMessage(err: unknown, fallback: string): string {
  if (err instanceof Error && err.message) return err.message;
  return fallback;
}

function formatStatusLabel(status: string): string {
  switch (status.toLowerCase()) {
    case 'queued':
      return 'QUEUED';
    case 'sending':
      return 'SENDING';
    case 'sent':
      return 'SENT';
    case 'smtp_accepted':
      return 'SMTP Accepted';
    case 'delivered':
      return 'DELIVERED';
    case 'bounced':
      return 'BOUNCED';
    case 'complained':
      return 'COMPLAINED';
    case 'cancelled':
      return 'CANCELLED';
    case 'rate_limited':
      return 'Rate Limited';
    case 'not_configured':
      return 'Not Configured';
    case 'failed':
      return 'FAILED';
    default:
      return status.toUpperCase().replace(/_/g, ' ');
  }
}

function getHistoryBadgeClass(status: string): string {
  switch (status.toLowerCase()) {
    case 'delivered':
      return 'bg-emerald-50 text-emerald-800 border-emerald-200';
    case 'sent':
    case 'smtp_accepted':
      return 'bg-[#E8F5F4] text-[#0D6E6E] border-[#B6DFDC]';
    case 'queued':
    case 'sending':
      return 'bg-slate-100 text-slate-700 border-slate-200';
    case 'rate_limited':
    case 'not_configured':
      return 'bg-amber-50 text-amber-800 border-amber-200';
    case 'failed':
    case 'bounced':
    case 'complained':
      return 'bg-rose-50 text-rose-800 border-rose-200';
    default:
      return 'bg-slate-100 text-slate-700 border-slate-200';
  }
}

function formatTimestamp(ts: string | null | undefined): string {
  if (!ts) return '—';
  try {
    return new Date(ts).toLocaleString('en-GB', { timeZone: 'Asia/Dhaka' });
  } catch {
    return ts;
  }
}

export function NotificationsSettingsClient({
  initialPreferences,
  catalog,
  initialChannels,
  initialEmailStatus,
  initialEmailHistory = [],
  initialRecipients = [],
}: NotificationsSettingsClientProps) {
  const [emailStatus, setEmailStatus] = useState<EmailNotificationStatus | null>(
    initialEmailStatus || null,
  );
  const [recipients, setRecipients] = useState<WorkspaceEmailRecipient[]>(initialRecipients);
  const [history, setHistory] = useState<EmailHistoryItem[]>(initialEmailHistory);

  // Preference Matrix State
  const [preferences, setPreferences] = useState<Record<string, Record<string, boolean>>>(() => {
    const p: Record<string, Record<string, boolean>> = {};
    const events = catalog.length > 0 ? catalog : Object.keys(EVENT_METADATA);
    events.forEach((ev) => {
      p[ev] = {
        in_app: initialPreferences[ev]?.in_app ?? true,
        email: initialPreferences[ev]?.email ?? true,
      };
    });
    return p;
  });

  const [isPending, startTransition] = useTransition();
  const [saveStatus, setSaveStatus] = useState<string | null>(null);
  const [isProbing, setIsProbing] = useState(false);
  const [isRefreshingHistory, setIsRefreshingHistory] = useState(false);

  // Add / Edit Recipient Form State
  const [editingId, setEditingId] = useState<string | null>(null);
  const [formEmail, setFormEmail] = useState('');
  const [formLabel, setFormLabel] = useState('');
  const [formType, setFormType] = useState<'company' | 'primary' | 'additional'>('primary');
  const [formFrequency, setFormFrequency] = useState<'immediate' | 'daily_digest' | 'weekly_digest'>('immediate');
  const [formCriticalImmediate, setFormCriticalImmediate] = useState(true);
  const [formCategories, setFormCategories] = useState<string[]>([
    'regulatory_updates',
    'sop_gaps',
    'deadlines',
    'critical_findings',
  ]);
  const [formBusy, setFormBusy] = useState(false);
  const [formFeedback, setFormFeedback] = useState<{ kind: 'ok' | 'err' | 'warn'; text: string } | null>(null);

  // Per-recipient verification code state
  const [verifyingId, setVerifyingId] = useState<string | null>(null);
  const [verifyCodeInput, setVerifyCodeInput] = useState('');
  const [recipientActionMsg, setRecipientActionMsg] = useState<{ id: string; kind: 'ok' | 'err' | 'warn'; text: string } | null>(null);
  const [busyRecipientId, setBusyRecipientId] = useState<string | null>(null);

  const providerStatus = emailStatus?.status || initialChannels?.email?.smtp_status || 'not_configured';
  const providerName = emailStatus?.provider || initialChannels?.email?.provider || 'resend';
  const domainStatus = emailStatus?.domain_status || 'pending_check';
  const summary = emailStatus?.delivery_summary;

  const refreshRecipients = async () => {
    const res = await listWorkspaceEmailRecipients();
    setRecipients(res.recipients || []);
  };

  const refreshHistoryAndStatus = async (probe = false) => {
    setIsRefreshingHistory(true);
    try {
      const [st, hist] = await Promise.all([
        getEmailNotificationStatus(probe),
        getEmailNotificationHistory(25),
      ]);
      setEmailStatus(st);
      setHistory(hist.history || []);
    } catch {
      // keep existing UI state
    } finally {
      setIsRefreshingHistory(false);
    }
  };

  const handleCheckConnection = async () => {
    setIsProbing(true);
    try {
      const st = await getEmailNotificationStatus(true);
      setEmailStatus(st);
    } catch (err: unknown) {
      setEmailStatus({
        status: 'connection_error',
        provider: providerName,
        sender_masked: emailStatus?.sender_masked || null,
        error: getErrorMessage(err, 'Failed to check email provider connection.'),
      });
    } finally {
      setIsProbing(false);
    }
  };

  const resetForm = () => {
    setEditingId(null);
    setFormEmail('');
    setFormLabel('');
    setFormType('additional');
    setFormFrequency('immediate');
    setFormCriticalImmediate(true);
    setFormCategories(['regulatory_updates', 'sop_gaps', 'deadlines', 'critical_findings']);
  };

  const startEdit = (rec: WorkspaceEmailRecipient) => {
    setEditingId(rec.id);
    setFormEmail(rec.email);
    setFormLabel(rec.label);
    setFormType(rec.recipient_type);
    setFormFrequency(rec.frequency);
    setFormCriticalImmediate(rec.critical_immediate);
    setFormCategories(rec.categories);
    setFormFeedback(null);
  };

  const toggleFormCategory = (catId: string) => {
    setFormCategories((prev) =>
      prev.includes(catId) ? prev.filter((c) => c !== catId) : [...prev, catId],
    );
  };

  const handleSubmitRecipient = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!formEmail.trim()) {
      setFormFeedback({ kind: 'err', text: 'Please enter a valid email address.' });
      return;
    }
    setFormBusy(true);
    setFormFeedback(null);
    try {
      if (editingId) {
        await updateWorkspaceEmailRecipient(editingId, {
          email: formEmail.trim(),
          label: formLabel.trim() || 'Company Contact',
          recipient_type: formType,
          categories: formCategories,
          frequency: formFrequency,
          critical_immediate: formCriticalImmediate,
        });
        setFormFeedback({
          kind: 'ok',
          text: 'Recipient updated. If the email address changed, re-verification is required.',
        });
      } else {
        await createWorkspaceEmailRecipient({
          email: formEmail.trim(),
          label: formLabel.trim() || 'Company Contact',
          recipient_type: formType,
          categories: formCategories,
          frequency: formFrequency,
          critical_immediate: formCriticalImmediate,
        });
        setFormFeedback({
          kind: 'ok',
          text: 'Email address added. Verify ownership before alerts are enabled.',
        });
      }
      resetForm();
      await refreshRecipients();
    } catch (err: unknown) {
      setFormFeedback({ kind: 'err', text: getErrorMessage(err, 'Failed to save recipient.') });
    } finally {
      setFormBusy(false);
    }
  };

  const handleDeleteRecipient = async (recId: string) => {
    setBusyRecipientId(recId);
    try {
      await deleteWorkspaceEmailRecipient(recId);
      await refreshRecipients();
      if (editingId === recId) resetForm();
    } catch (err: unknown) {
      setRecipientActionMsg({
        id: recId,
        kind: 'err',
        text: getErrorMessage(err, 'Failed to remove recipient.'),
      });
    } finally {
      setBusyRecipientId(null);
    }
  };

  const handleRequestVerify = async (recId: string) => {
    setBusyRecipientId(recId);
    setRecipientActionMsg(null);
    try {
      const res = await requestWorkspaceRecipientVerification(recId);
      if (res.status === 'sent' || res.status === 'smtp_accepted') {
        setVerifyingId(recId);
        setVerifyCodeInput('');
        setRecipientActionMsg({
          id: recId,
          kind: 'ok',
          text: `Verification code dispatched to ${res.masked_email} (${res.status.toUpperCase()}). Check your inbox.`,
        });
      } else {
        setRecipientActionMsg({
          id: recId,
          kind: 'warn',
          text: res.error || `Verification email could not be sent (${res.status}).`,
        });
      }
    } catch (err: unknown) {
      setRecipientActionMsg({
        id: recId,
        kind: 'err',
        text: getErrorMessage(err, 'Failed to send verification code.'),
      });
    } finally {
      setBusyRecipientId(null);
    }
  };

  const handleConfirmVerify = async (recId: string) => {
    if (verifyCodeInput.trim().length !== 6) {
      setRecipientActionMsg({ id: recId, kind: 'err', text: 'Enter the 6-digit verification code.' });
      return;
    }
    setBusyRecipientId(recId);
    try {
      await confirmWorkspaceRecipientVerification(recId, verifyCodeInput.trim());
      setVerifyingId(null);
      setVerifyCodeInput('');
      setRecipientActionMsg({
        id: recId,
        kind: 'ok',
        text: 'Email ownership verified. Regulatory alerts are now active for this address.',
      });
      await refreshRecipients();
    } catch (err: unknown) {
      setRecipientActionMsg({
        id: recId,
        kind: 'err',
        text: getErrorMessage(err, 'Invalid or expired code.'),
      });
    } finally {
      setBusyRecipientId(null);
    }
  };

  const handleSendTestToRecipient = async (recId: string) => {
    setBusyRecipientId(recId);
    setRecipientActionMsg(null);
    try {
      const res = await sendTestEmailNotification({ recipient_id: recId, severity: 'high' });
      if (res.status === 'sent' || res.status === 'smtp_accepted') {
        setRecipientActionMsg({
          id: recId,
          kind: 'ok',
          text: `Accepted by ${res.provider} (status: ${formatStatusLabel(res.status)}, ID: ${res.provider_message_id || 'n/a'}). ${res.note || ''}`,
        });
      } else {
        setRecipientActionMsg({
          id: recId,
          kind: 'err',
          text: res.error || `Delivery failed (${res.status}).`,
        });
      }
      await refreshHistoryAndStatus(false);
    } catch (err: unknown) {
      setRecipientActionMsg({
        id: recId,
        kind: 'err',
        text: getErrorMessage(err, 'Test email failed.'),
      });
    } finally {
      setBusyRecipientId(null);
    }
  };

  const handleToggle = (eventType: string, channel: 'in_app' | 'email') => {
    setPreferences((prev) => ({
      ...prev,
      [eventType]: {
        ...prev[eventType],
        [channel]: !prev[eventType]?.[channel],
      },
    }));
  };

  const handleSavePreferences = () => {
    startTransition(async () => {
      try {
        setSaveStatus('Saving...');
        const flatList: Array<{ event_type: string; channel: string; enabled: boolean }> = [];
        Object.entries(preferences).forEach(([ev, chMap]) => {
          flatList.push({ event_type: ev, channel: 'in_app', enabled: Boolean(chMap.in_app) });
          flatList.push({ event_type: ev, channel: 'email', enabled: Boolean(chMap.email) });
        });
        await updateAlertPreferences(flatList);
        setSaveStatus('Preferences saved.');
        setTimeout(() => setSaveStatus(null), 3000);
      } catch (err: unknown) {
        setSaveStatus(`Error: ${getErrorMessage(err, 'Failed to save')}`);
      }
    });
  };

  const eventsList = catalog.length > 0 ? catalog : Object.keys(EVENT_METADATA);

  return (
    <div className="max-w-6xl mx-auto px-4 py-8 space-y-8">
      <AlertsNavTabs />
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 tracking-tight flex items-center gap-2">
            <Bell className="w-6 h-6 text-[#0D6E6E]" />
            Email Notification Settings
          </h1>
          <p className="text-sm text-slate-600 mt-1">
            Configure Resend email delivery, register and verify company recipients, and monitor real regulatory-to-SOP alert deliveries.
          </p>
        </div>
        <button
          type="button"
          onClick={handleCheckConnection}
          disabled={isProbing}
          className="px-4 py-2 text-xs font-semibold rounded-xl border border-slate-300 bg-white hover:bg-slate-50 text-slate-700 flex items-center gap-2 self-start transition-colors disabled:opacity-50"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${isProbing ? 'animate-spin' : ''}`} />
          {isProbing ? 'Checking Provider...' : 'Check Connection'}
        </button>
      </div>

      {/* Resend Provider Status & Delivery KPIs */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 bg-white rounded-2xl border border-slate-200 p-6 shadow-xs space-y-5">
          <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-100 pb-4">
            <div className="flex items-center gap-3">
              <div className="p-2.5 rounded-xl bg-[#E8F5F4] text-[#0D6E6E]">
                <Mail className="w-5 h-5" />
              </div>
              <div>
                <div className="flex items-center gap-2 flex-wrap">
                  <h2 className="text-base font-bold text-slate-900">
                    Email Provider ({providerName === 'resend' ? 'Resend API' : 'Gmail SMTP'})
                  </h2>
                  {providerStatus === 'configured' ? (
                    <span className="px-2.5 py-0.5 text-[11px] font-bold rounded-full bg-[#E8F5F4] text-[#0D6E6E] border border-[#B6DFDC]">
                      Configured
                    </span>
                  ) : providerStatus === 'connection_error' ? (
                    <span className="px-2.5 py-0.5 text-[11px] font-bold rounded-full bg-rose-100 text-rose-800 border border-rose-200">
                      Connection Error
                    </span>
                  ) : (
                    <span className="px-2.5 py-0.5 text-[11px] font-bold rounded-full bg-amber-100 text-amber-800 border border-amber-200">
                      Not Configured
                    </span>
                  )}

                  {domainStatus === 'verified' ? (
                    <span className="px-2.5 py-0.5 text-[11px] font-bold rounded-full bg-emerald-50 text-emerald-800 border border-emerald-200">
                      Domain Verified
                    </span>
                  ) : domainStatus === 'sandbox_only' ? (
                    <span className="px-2.5 py-0.5 text-[11px] font-bold rounded-full bg-amber-50 text-amber-800 border border-amber-200">
                      Sandbox Only
                    </span>
                  ) : domainStatus === 'unverified_domain' ? (
                    <span className="px-2.5 py-0.5 text-[11px] font-bold rounded-full bg-rose-50 text-rose-800 border border-rose-200">
                      Unverified Domain
                    </span>
                  ) : null}
                </div>
                <p className="text-xs text-slate-500 mt-0.5">
                  Server-side credentials only. API keys are never exposed to the browser or logs.
                </p>
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
            <div className="p-3 rounded-xl bg-slate-50 border border-slate-200/80">
              <div className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider">Sender Identity</div>
              <div className="mt-1 font-mono font-semibold text-slate-900 break-all">
                {emailStatus?.sender_identity || emailStatus?.sender_masked || 'Not configured'}
              </div>
            </div>
            <div className="p-3 rounded-xl bg-slate-50 border border-slate-200/80">
              <div className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider">Sender Domain</div>
              <div className="mt-1 font-mono font-semibold text-slate-900">
                {emailStatus?.sender_domain || '—'}
              </div>
            </div>
          </div>

          {(emailStatus?.warning || emailStatus?.error) && (
            <div
              className={`p-3 rounded-xl border text-xs flex items-start gap-2 ${
                emailStatus.error
                  ? 'bg-rose-50 border-rose-200 text-rose-900'
                  : 'bg-amber-50 border-amber-200 text-amber-900'
              }`}
            >
              <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
              <div className="leading-relaxed">
                <strong>{emailStatus.error ? 'Configuration / Auth Error: ' : 'Domain Verification Notice: '}</strong>
                {emailStatus.error || emailStatus.warning}
              </div>
            </div>
          )}

          {/* Delivery KPI Strip */}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 pt-1">
            <div className="p-3 rounded-xl bg-slate-50 border border-slate-200/70">
              <div className="text-[10px] font-bold text-slate-500 uppercase">Queued / Sending</div>
              <div className="text-lg font-bold text-slate-900 mt-0.5">
                {(summary?.queued || 0) + (summary?.sending || 0)}
              </div>
            </div>
            <div className="p-3 rounded-xl bg-[#E8F5F4]/60 border border-[#B6DFDC]">
              <div className="text-[10px] font-bold text-[#0D6E6E] uppercase">Sent (Accepted)</div>
              <div className="text-lg font-bold text-[#0D6E6E] mt-0.5">
                {(summary?.sent || 0) + (summary?.smtp_accepted || 0)}
              </div>
            </div>
            <div className="p-3 rounded-xl bg-emerald-50/70 border border-emerald-200">
              <div className="text-[10px] font-bold text-emerald-800 uppercase">Confirmed Delivered</div>
              <div className="text-lg font-bold text-emerald-800 mt-0.5">
                {summary?.delivered || 0}
              </div>
            </div>
            <div className="p-3 rounded-xl bg-rose-50/70 border border-rose-200">
              <div className="text-[10px] font-bold text-rose-800 uppercase">Failed / Bounced</div>
              <div className="text-lg font-bold text-rose-800 mt-0.5">
                {(summary?.failed || 0) + (summary?.bounced || 0) + (summary?.complained || 0)}
              </div>
            </div>
          </div>

          <div className="flex flex-wrap gap-4 text-[11px] text-slate-500 pt-1">
            <span>Last successful send: <strong className="text-slate-700 font-mono">{formatTimestamp(summary?.last_successful_delivery)}</strong></span>
            <span>Last failed send: <strong className="text-slate-700 font-mono">{formatTimestamp(summary?.last_failed_delivery)}</strong></span>
          </div>
        </div>

        {/* Upcoming Channels */}
        <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-xs space-y-4">
          <div className="border-b border-slate-100 pb-3">
            <h2 className="text-base font-bold text-slate-900">Additional Channels</h2>
            <p className="text-xs text-slate-500 mt-0.5">Extensible provider interfaces reserved for later rollout.</p>
          </div>

          <div className="p-4 rounded-xl bg-slate-50 border border-slate-200/80 space-y-2 opacity-85">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2.5">
                <Smartphone className="w-5 h-5 text-slate-400" />
                <span className="text-sm font-semibold text-slate-800">SMS Mobile</span>
              </div>
              <span className="px-2.5 py-0.5 text-[10px] font-bold rounded-full bg-slate-200 text-slate-600 uppercase">Coming Soon</span>
            </div>
            <p className="text-xs text-slate-500">SMS alerts will be enabled in a future release.</p>
          </div>

          <div className="p-4 rounded-xl bg-slate-50 border border-slate-200/80 space-y-2 opacity-85">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2.5">
                <MessageSquare className="w-5 h-5 text-slate-400" />
                <span className="text-sm font-semibold text-slate-800">WhatsApp Business</span>
              </div>
              <span className="px-2.5 py-0.5 text-[10px] font-bold rounded-full bg-slate-200 text-slate-600 uppercase">Coming Soon</span>
            </div>
            <p className="text-xs text-slate-500">WhatsApp Business template alerts are planned next.</p>
          </div>
        </div>
      </div>

      {/* Company Email Registration & Ownership Verification */}
      <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-xs space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-4">
          <div className="flex items-center gap-2.5">
            <Users className="w-5 h-5 text-[#0D6E6E]" />
            <div>
              <h2 className="text-lg font-bold text-slate-900">Company Email Recipients</h2>
              <p className="text-xs text-slate-500">
                Register your company notification email, primary compliance contact, and additional recipients. Only verified addresses receive regulatory alerts. Strictly isolated by workspace.
              </p>
            </div>
          </div>
        </div>

        {/* Add / Edit Form */}
        <form onSubmit={handleSubmitRecipient} className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-4">
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold text-slate-800 uppercase tracking-wider">
              {editingId ? 'Edit Recipient' : 'Register Company Email Address'}
            </span>
            {editingId && (
              <button type="button" onClick={resetForm} className="text-xs text-slate-500 hover:text-slate-800 flex items-center gap-1">
                <X className="w-3.5 h-3.5" /> Cancel
              </button>
            )}
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            <div>
              <label className="text-[11px] font-semibold text-slate-700">Email Address</label>
              <input
                type="email"
                required
                value={formEmail}
                onChange={(e) => setFormEmail(e.target.value)}
                placeholder="compliance@company.com"
                className="w-full mt-1 px-3 py-2 text-xs rounded-xl border border-slate-300 bg-white focus:outline-none focus:ring-2 focus:ring-[#0D6E6E]"
              />
            </div>
            <div>
              <label className="text-[11px] font-semibold text-slate-700">Contact / Label</label>
              <input
                type="text"
                value={formLabel}
                onChange={(e) => setFormLabel(e.target.value)}
                placeholder="Compliance Officer"
                className="w-full mt-1 px-3 py-2 text-xs rounded-xl border border-slate-300 bg-white focus:outline-none focus:ring-2 focus:ring-[#0D6E6E]"
              />
            </div>
            <div>
              <label className="text-[11px] font-semibold text-slate-700">Recipient Type</label>
              <select
                value={formType}
                onChange={(e) => setFormType(e.target.value as 'company' | 'primary' | 'additional')}
                className="w-full mt-1 px-3 py-2 text-xs rounded-xl border border-slate-300 bg-white focus:outline-none focus:ring-2 focus:ring-[#0D6E6E]"
              >
                <option value="company">Company Notification Email</option>
                <option value="primary">Primary Compliance Contact</option>
                <option value="additional">Additional Recipient</option>
              </select>
            </div>
            <div>
              <label className="text-[11px] font-semibold text-slate-700">Alert Frequency</label>
              <select
                value={formFrequency}
                onChange={(e) => setFormFrequency(e.target.value as 'immediate' | 'daily_digest' | 'weekly_digest')}
                className="w-full mt-1 px-3 py-2 text-xs rounded-xl border border-slate-300 bg-white focus:outline-none focus:ring-2 focus:ring-[#0D6E6E]"
              >
                <option value="immediate">Immediate</option>
                <option value="daily_digest">Daily Digest</option>
                <option value="weekly_digest">Weekly Digest</option>
              </select>
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="flex flex-wrap items-center gap-3">
              {ALERT_CATEGORIES.map((cat) => (
                <label key={cat.id} className="inline-flex items-center gap-1.5 text-xs text-slate-700 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={formCategories.includes(cat.id)}
                    onChange={() => toggleFormCategory(cat.id)}
                    className="rounded text-[#0D6E6E] focus:ring-[#0D6E6E]"
                  />
                  <span>{cat.label}</span>
                </label>
              ))}
              <label className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-800 cursor-pointer pl-2 border-l border-slate-300">
                <input
                  type="checkbox"
                  checked={formCriticalImmediate}
                  onChange={(e) => setFormCriticalImmediate(e.target.checked)}
                  className="rounded text-[#0D6E6E] focus:ring-[#0D6E6E]"
                />
                <span>Critical Alerts Immediate</span>
              </label>
            </div>

            <button
              type="submit"
              disabled={formBusy}
              className="px-4 py-2 text-xs font-bold rounded-xl bg-[#0D6E6E] hover:bg-[#0A5A5A] text-white flex items-center gap-1.5 transition-colors disabled:opacity-50"
            >
              <Plus className="w-3.5 h-3.5" />
              {formBusy ? 'Saving...' : editingId ? 'Update Recipient' : 'Add Email Recipient'}
            </button>
          </div>

          {formFeedback && (
            <p className={`text-xs font-medium ${formFeedback.kind === 'ok' ? 'text-[#0D6E6E]' : formFeedback.kind === 'warn' ? 'text-amber-800' : 'text-rose-700'}`}>
              {formFeedback.text}
            </p>
          )}
        </form>

        {/* Registered Recipients List */}
        {recipients.length === 0 ? (
          <div className="py-8 text-center text-xs text-slate-500">
            No company email recipients registered yet. Add your primary compliance contact above.
          </div>
        ) : (
          <div className="space-y-3">
            {recipients.map((rec) => (
              <div key={rec.id} className="p-4 rounded-xl border border-slate-200 bg-white space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div className="min-w-0">
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="text-sm font-bold text-slate-900">{rec.label}</span>
                      <span className="px-2 py-0.5 text-[10px] font-bold uppercase rounded bg-slate-100 text-slate-700">
                        {rec.recipient_type}
                      </span>
                      {rec.verified ? (
                        <span className="inline-flex items-center gap-1 px-2 py-0.5 text-[10px] font-bold rounded-full bg-[#E8F5F4] text-[#0D6E6E] border border-[#B6DFDC]">
                          <CheckCircle2 className="w-3 h-3" /> Verified
                        </span>
                      ) : (
                        <span className="px-2 py-0.5 text-[10px] font-bold rounded-full bg-amber-100 text-amber-800 border border-amber-200">
                          Verification Required
                        </span>
                      )}
                      <span className="text-[11px] text-slate-500">
                        Frequency: {rec.frequency.replace('_', ' ')}
                      </span>
                    </div>
                    <div className="text-xs font-mono text-slate-700 mt-0.5">{rec.email}</div>
                    <div className="flex flex-wrap gap-1.5 mt-2">
                      {rec.categories.map((c) => (
                        <span key={c} className="px-2 py-0.5 text-[10px] rounded bg-slate-100 text-slate-600 font-medium">
                          {c.replace(/_/g, ' ')}
                        </span>
                      ))}
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    {!rec.verified && (
                      <button
                        type="button"
                        onClick={() => handleRequestVerify(rec.id)}
                        disabled={busyRecipientId === rec.id}
                        className="px-3 py-1.5 text-xs font-semibold rounded-lg bg-slate-900 hover:bg-slate-800 text-white flex items-center gap-1 transition-colors disabled:opacity-50"
                      >
                        <ShieldCheck className="w-3.5 h-3.5" />
                        Verify Email
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={() => handleSendTestToRecipient(rec.id)}
                      disabled={busyRecipientId === rec.id || !rec.verified}
                      className="px-3 py-1.5 text-xs font-semibold rounded-lg bg-[#0D6E6E] hover:bg-[#0A5A5A] text-white flex items-center gap-1 transition-colors disabled:opacity-40 disabled:cursor-not-allowed"
                    >
                      <Send className="w-3 h-3" />
                      Test Email
                    </button>
                    <button
                      type="button"
                      onClick={() => startEdit(rec)}
                      className="p-1.5 rounded-lg border border-slate-200 text-slate-600 hover:bg-slate-50"
                      title="Edit recipient"
                    >
                      <Edit3 className="w-3.5 h-3.5" />
                    </button>
                    <button
                      type="button"
                      onClick={() => handleDeleteRecipient(rec.id)}
                      disabled={busyRecipientId === rec.id}
                      className="p-1.5 rounded-lg border border-slate-200 text-slate-500 hover:text-rose-700 hover:bg-rose-50"
                      title="Remove recipient"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>

                {verifyingId === rec.id && (
                  <div className="pt-3 border-t border-slate-100 flex flex-wrap items-center gap-2">
                    <input
                      type="text"
                      maxLength={6}
                      value={verifyCodeInput}
                      onChange={(e) => setVerifyCodeInput(e.target.value.replace(/\D/g, ''))}
                      placeholder="6-digit code"
                      className="w-36 px-3 py-1.5 text-xs font-mono tracking-widest text-center rounded-lg border border-slate-300 focus:outline-none focus:ring-2 focus:ring-[#0D6E6E]"
                    />
                    <button
                      type="button"
                      onClick={() => handleConfirmVerify(rec.id)}
                      disabled={busyRecipientId === rec.id || verifyCodeInput.length !== 6}
                      className="px-3 py-1.5 text-xs font-semibold rounded-lg bg-[#0D6E6E] hover:bg-[#0A5A5A] text-white flex items-center gap-1 disabled:opacity-50"
                    >
                      <Check className="w-3.5 h-3.5" />
                      Confirm Code
                    </button>
                  </div>
                )}

                {recipientActionMsg?.id === rec.id && (
                  <p
                    className={`text-xs font-medium ${
                      recipientActionMsg.kind === 'ok'
                        ? 'text-[#0D6E6E]'
                        : recipientActionMsg.kind === 'warn'
                        ? 'text-amber-800'
                        : 'text-rose-700'
                    }`}
                  >
                    {recipientActionMsg.text}
                  </p>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Event Delivery Matrix */}
      <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-xs space-y-5">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-100 pb-4">
          <div>
            <h2 className="text-lg font-bold text-slate-900">Event & Severity Routing Matrix</h2>
            <p className="text-xs text-slate-500 mt-0.5">Control which events trigger In-App and Email alerts.</p>
          </div>
          <div className="flex items-center gap-3">
            {saveStatus && (
              <span className={`text-xs font-semibold ${saveStatus.includes('Error') ? 'text-rose-600' : 'text-[#0D6E6E]'}`}>
                {saveStatus}
              </span>
            )}
            <button
              type="button"
              onClick={handleSavePreferences}
              disabled={isPending}
              className="px-4 py-2 text-xs font-bold rounded-xl bg-[#0D6E6E] hover:bg-[#0A5A5A] text-white flex items-center gap-2 transition-colors disabled:opacity-50"
            >
              <Save className="w-3.5 h-3.5" />
              Save Preferences
            </button>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse text-xs">
            <thead>
              <tr className="border-b border-slate-200 font-bold text-slate-600 uppercase tracking-wider">
                <th className="py-3 px-4">Event Type</th>
                <th className="py-3 px-4 text-center w-24">In-App</th>
                <th className="py-3 px-4 text-center w-24">Email</th>
                <th className="py-3 px-4 text-center w-28 text-slate-400">SMS Mobile</th>
                <th className="py-3 px-4 text-center w-28 text-slate-400">WhatsApp</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {eventsList.map((ev) => {
                const meta = EVENT_METADATA[ev] || {
                  label: ev.replace(/_/g, ' '),
                  description: 'Compliance event',
                  category: 'General',
                };
                const userCh = preferences[ev] || { in_app: true, email: true };
                return (
                  <tr key={ev} className="hover:bg-slate-50/70">
                    <td className="py-3 px-4">
                      <div className="font-semibold text-slate-800">{meta.label}</div>
                      <div className="text-[11px] text-slate-500 mt-0.5">{meta.description}</div>
                    </td>
                    <td className="py-3 px-4 text-center">
                      <input
                        type="checkbox"
                        checked={Boolean(userCh.in_app)}
                        onChange={() => handleToggle(ev, 'in_app')}
                        className="w-4 h-4 rounded text-[#0D6E6E] focus:ring-[#0D6E6E] cursor-pointer"
                      />
                    </td>
                    <td className="py-3 px-4 text-center">
                      <input
                        type="checkbox"
                        checked={Boolean(userCh.email)}
                        onChange={() => handleToggle(ev, 'email')}
                        className="w-4 h-4 rounded text-[#0D6E6E] focus:ring-[#0D6E6E] cursor-pointer"
                      />
                    </td>
                    <td className="py-3 px-4 text-center text-[10px] font-semibold text-slate-400">Coming Soon</td>
                    <td className="py-3 px-4 text-center text-[10px] font-semibold text-slate-400">Coming Soon</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      {/* Email Notification History */}
      <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-xs space-y-4">
        <div className="flex items-center justify-between gap-4 border-b border-slate-100 pb-4">
          <div className="flex items-center gap-2.5">
            <History className="w-5 h-5 text-[#0D6E6E]" />
            <div>
              <h2 className="text-base font-bold text-slate-900">Email Delivery History</h2>
              <p className="text-xs text-slate-500">
                Tracks full lifecycle: QUEUED → SENDING → SENT → DELIVERED (updated via Resend webhook). FAILED and BOUNCED are recorded explicitly.
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => refreshHistoryAndStatus(false)}
            disabled={isRefreshingHistory}
            className="px-3 py-1.5 text-xs font-semibold rounded-xl border border-slate-300 bg-white hover:bg-slate-50 text-slate-700 flex items-center gap-1.5 disabled:opacity-50"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${isRefreshingHistory ? 'animate-spin' : ''}`} />
            Refresh
          </button>
        </div>

        {history.length === 0 ? (
          <div className="py-8 text-center text-xs text-slate-500">No email deliveries recorded yet.</div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="border-b border-slate-200 text-[11px] font-bold text-slate-500 uppercase tracking-wider">
                  <th className="py-2.5 px-3">Recipient</th>
                  <th className="py-2.5 px-3">Subject</th>
                  <th className="py-2.5 px-3">Regulation</th>
                  <th className="py-2.5 px-3">Company</th>
                  <th className="py-2.5 px-3">SOP</th>
                  <th className="py-2.5 px-3">Event</th>
                  <th className="py-2.5 px-3">Created / Sent (BST)</th>
                  <th className="py-2.5 px-3">Status</th>
                  <th className="py-2.5 px-3">Reason / ID</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {history.map((item) => (
                  <tr key={item.id} className="hover:bg-slate-50/70">
                    <td className="py-2.5 px-3 font-mono text-[11px] text-slate-700 whitespace-nowrap">{item.recipient_masked || '—'}</td>
                    <td className="py-2.5 px-3 font-medium text-slate-800 max-w-[200px] truncate">{item.subject || '—'}</td>
                    <td className="py-2.5 px-3 text-slate-700 max-w-[160px] truncate">{item.related_regulation || '—'}</td>
                    <td className="py-2.5 px-3 text-slate-700 whitespace-nowrap">{item.related_company || '—'}</td>
                    <td className="py-2.5 px-3 text-slate-600 max-w-[140px] truncate">{item.related_sop || '—'}</td>
                    <td className="py-2.5 px-3 text-slate-600 whitespace-nowrap">{item.event_type.replace(/_/g, ' ')}</td>
                    <td className="py-2.5 px-3 font-mono text-[10px] text-slate-600 whitespace-nowrap">
                      <div>{formatTimestamp(item.created_at)}</div>
                      {item.sent_at && <div className="text-[#0D6E6E]">Sent: {formatTimestamp(item.sent_at)}</div>}
                    </td>
                    <td className="py-2.5 px-3 whitespace-nowrap">
                      <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold border ${getHistoryBadgeClass(item.status)}`}>
                        {formatStatusLabel(item.status)}
                      </span>
                    </td>
                    <td className="py-2.5 px-3 text-[11px] font-mono text-slate-500 max-w-[180px] truncate">
                      {item.error_code || item.provider_message_id || '—'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
