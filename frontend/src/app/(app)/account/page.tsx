'use client';

import React, { useEffect, useState, useCallback } from 'react';
import {
  ShieldCheck,
  Building2,
  CreditCard,
  AlertCircle,
  CheckCircle2,
  RefreshCw,
  Copy,
  Check,
  ArrowRight,
  Gauge,
} from 'lucide-react';
import { getUsage, cancelSubscription, getChecklist, updateChecklistItem } from '@/lib/api';
import { ChecklistItem, UsageMeter as UsageMeterType } from '@/lib/types';
import { useAuth } from '@/context/AuthContext';
import { PlanBadge } from '@/components/PlanBadge';
import { UsageMeter } from '@/components/UsageMeter';

export default function AccountPage() {
  const { user, workspace, subscription, refresh, openUpgradeModal, isLoading: authLoading } = useAuth();
  const [meters, setMeters] = useState<UsageMeterType[]>([]);
  const [checklist, setChecklist] = useState<ChecklistItem[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isCanceling, setIsCanceling] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [copiedId, setCopiedId] = useState(false);

  const loadData = useCallback(async () => {
    setIsLoading(true);
    try {
      const [usageData, checklistData] = await Promise.all([
        getUsage().catch(() => []),
        getChecklist().catch(() => []),
      ]);
      setMeters(usageData);
      setChecklist(checklistData);
    } catch {
      // Non-fatal
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    let mounted = true;
    Promise.all([
      getUsage().catch(() => []),
      getChecklist().catch(() => []),
    ]).then(([usageData, checklistData]) => {
      if (mounted) {
        setMeters(usageData);
        setChecklist(checklistData);
        setIsLoading(false);
      }
    });
    return () => {
      mounted = false;
    };
  }, []);

  const handleCopyWorkspaceId = async () => {
    if (!workspace?.id) return;
    try {
      await navigator.clipboard.writeText(workspace.id);
      setCopiedId(true);
      setTimeout(() => setCopiedId(false), 1800);
    } catch {
      // Clipboard unavailable
    }
  };

  const handleCancel = async () => {
    if (!confirm('Are you sure you want to cancel your subscription at the end of the current billing cycle?')) {
      return;
    }
    setIsCanceling(true);
    try {
      await cancelSubscription();
      await refresh();
      setMessage('Subscription will be canceled at the end of the billing period.');
    } catch (err) {
      alert(err instanceof Error ? err.message : 'Failed to cancel subscription');
    } finally {
      setIsCanceling(false);
    }
  };

  const handleToggleChecklist = async (item: ChecklistItem) => {
    try {
      const updated = await updateChecklistItem(item.id, !item.done);
      setChecklist((prev) => prev.map((i) => (i.id === item.id ? updated : i)));
    } catch (err) {
      alert(err instanceof Error ? err.message : 'Failed to update checklist item');
    }
  };

  if (authLoading || isLoading) {
    return (
      <div className="py-24 text-center">
        <div className="inline-block h-8 w-8 animate-spin rounded-full border-[3px] border-[#0d6e6e] border-r-transparent align-[-0.125em]" />
        <p className="mt-4 text-xs font-medium text-slate-500">
          Loading workspace &amp; subscription data...
        </p>
      </div>
    );
  }

  const isCanceled = subscription?.cancel_at_period_end;

  return (
    <div className="mx-auto max-w-5xl space-y-8 py-4 sm:py-6">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
        <div className="space-y-2">
          <div className="inline-flex items-center gap-2 rounded-full border border-[#c7dfdd] bg-[#e8f5f4] px-3 py-1 text-[11px] font-semibold text-[#0d6e6e]">
            <ShieldCheck className="h-3.5 w-3.5" />
            <span>Account &amp; Billing</span>
          </div>
          <h1 className="text-3xl font-extrabold tracking-tight text-slate-900">
            Workspace &amp; <span className="text-[#0d6e6e]">Subscription</span>
          </h1>
          <p className="text-sm text-slate-600">
            Manage your workspace plan, monitor real-time monthly quotas, and track compliance action items.
          </p>
        </div>

        <button
          type="button"
          onClick={() => {
            refresh();
            loadData();
          }}
          className="inline-flex h-10 shrink-0 items-center justify-center gap-2 rounded-full border border-[#dce9e7] bg-white px-5 text-xs font-semibold text-slate-700 shadow-2xs transition-colors hover:border-[#b7d6d4] hover:bg-[#f4fafa] hover:text-[#0d6e6e]"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          <span>Refresh</span>
        </button>
      </div>

      {message && (
        <div className="flex items-center gap-2.5 rounded-2xl border border-[#b7d6d4] bg-[#e8f5f4] p-4 text-xs font-medium text-[#0d6e6e]">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{message}</span>
        </div>
      )}

      {/* Top Grid: Workspace Info & Current Plan */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {/* Workspace Card */}
        <div className="rounded-[24px] border border-[#dce9e7] bg-white p-6 sm:p-7 shadow-[0_8px_28px_rgba(15,23,42,0.04)] flex flex-col justify-between gap-5">
          <div className="flex items-center gap-3">
            <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#e8f5f4] text-[#0d6e6e] border border-[#c7dfdd]">
              <Building2 className="h-5 w-5" />
            </span>
            <div>
              <h2 className="text-base font-bold text-slate-900">Workspace Information</h2>
              <p className="text-[11px] text-slate-500">Organization profile &amp; ownership</p>
            </div>
          </div>

          <div className="divide-y divide-slate-100 text-xs">
            <div className="flex items-center justify-between gap-3 py-2.5">
              <span className="text-slate-500">Workspace name</span>
              <span className="font-semibold text-slate-900 text-right">
                {workspace?.name || 'Default Workspace'}
              </span>
            </div>

            <div className="flex items-center justify-between gap-3 py-2.5">
              <span className="text-slate-500 shrink-0">Workspace ID</span>
              <div className="flex items-center gap-1.5 min-w-0">
                <span className="font-mono text-[11px] text-slate-700 truncate">
                  {workspace?.id}
                </span>
                <button
                  type="button"
                  onClick={handleCopyWorkspaceId}
                  title="Copy Workspace ID"
                  aria-label="Copy Workspace ID"
                  className="rounded-lg p-1 text-slate-400 transition-colors hover:bg-slate-100 hover:text-[#0d6e6e] shrink-0"
                >
                  {copiedId ? (
                    <Check className="h-3.5 w-3.5 text-[#0d6e6e]" />
                  ) : (
                    <Copy className="h-3.5 w-3.5" />
                  )}
                </button>
              </div>
            </div>

            <div className="flex items-center justify-between gap-3 py-2.5">
              <span className="text-slate-500">Account owner</span>
              <span className="font-semibold text-slate-900 truncate">{user?.email}</span>
            </div>

            <div className="flex items-center justify-between gap-3 pt-2.5">
              <span className="text-slate-500">Member role</span>
              <span className="rounded-full border border-[#c7dfdd] bg-[#f4fafa] px-2.5 py-0.5 text-[10px] font-semibold text-[#0d6e6e]">
                Owner
              </span>
            </div>
          </div>
        </div>

        {/* Subscription Card */}
        <div className="rounded-[24px] border border-[#dce9e7] bg-white p-6 sm:p-7 shadow-[0_8px_28px_rgba(15,23,42,0.04)] flex flex-col justify-between gap-5">
          <div className="space-y-5">
            <div className="flex items-center justify-between gap-3">
              <div className="flex items-center gap-3">
                <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#e8f5f4] text-[#0d6e6e] border border-[#c7dfdd]">
                  <CreditCard className="h-5 w-5" />
                </span>
                <div>
                  <h2 className="text-base font-bold text-slate-900">Current Plan</h2>
                  <p className="text-[11px] text-slate-500">Billing status &amp; renewal</p>
                </div>
              </div>
              <PlanBadge planId={subscription?.plan_id} size="md" />
            </div>

            <div className="divide-y divide-slate-100 text-xs">
              <div className="flex items-center justify-between py-2.5">
                <span className="text-slate-500">Subscription status</span>
                <span
                  className={`inline-flex items-center gap-1.5 font-semibold capitalize ${
                    isCanceled ? 'text-amber-700' : 'text-[#0d6e6e]'
                  }`}
                >
                  <span
                    className={`h-1.5 w-1.5 rounded-full ${
                      isCanceled ? 'bg-amber-500' : 'bg-[#0d6e6e]'
                    }`}
                  />
                  {isCanceled ? 'Canceling at Period End' : subscription?.status || 'Active'}
                </span>
              </div>

              {subscription?.period_end && (
                <div className="flex items-center justify-between py-2.5">
                  <span className="text-slate-500">
                    {isCanceled ? 'Access ends on' : 'Next renewal date'}
                  </span>
                  <span className="font-mono font-semibold text-slate-900 tabular-nums">
                    {new Date(subscription.period_end).toLocaleDateString()}
                  </span>
                </div>
              )}
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-3 pt-1">
            <button
              type="button"
              onClick={() => openUpgradeModal('Account Plan Management')}
              className="inline-flex h-11 flex-1 items-center justify-center gap-1.5 rounded-full bg-[#0d6e6e] px-5 text-xs font-semibold text-white shadow-[0_6px_16px_rgba(13,110,110,0.2)] transition-colors hover:bg-[#0a5959] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0d6e6e] focus-visible:ring-offset-2"
            >
              <span>{subscription?.plan_id === 'free' ? 'Upgrade Plan' : 'Change Plan'}</span>
              <ArrowRight className="h-3.5 w-3.5" />
            </button>

            {subscription?.plan_id !== 'free' && !isCanceled && (
              <button
                type="button"
                onClick={handleCancel}
                disabled={isCanceling}
                className="inline-flex h-11 items-center justify-center rounded-full border border-rose-200 bg-white px-5 text-xs font-semibold text-rose-700 transition-colors hover:bg-rose-50 disabled:opacity-50"
              >
                {isCanceling ? 'Canceling...' : 'Cancel Subscription'}
              </button>
            )}
          </div>
        </div>
      </div>

      {/* Usage Meters Section */}
      <div className="rounded-[24px] border border-[#dce9e7] bg-white p-6 sm:p-8 shadow-[0_8px_28px_rgba(15,23,42,0.04)] space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-4">
          <div className="flex items-center gap-3">
            <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#e8f5f4] text-[#0d6e6e] border border-[#c7dfdd]">
              <Gauge className="h-5 w-5" />
            </span>
            <div>
              <h2 className="text-base font-bold text-slate-900">Usage Metering &amp; Monthly Quotas</h2>
              <p className="text-xs text-slate-500">
                Real-time usage counters across your workspace compliance capabilities.
              </p>
            </div>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {meters.map((meter) => (
            <div
              key={meter.metric}
              className="rounded-2xl border border-[#e6efee] bg-[#f8fbfb] p-4 transition-colors hover:border-[#c7dfdd]"
            >
              <UsageMeter meter={meter} showResets />
            </div>
          ))}
        </div>
      </div>

      {/* Checklist Section (if items exist) */}
      {checklist.length > 0 && (
        <div className="rounded-[24px] border border-[#dce9e7] bg-white p-6 sm:p-8 shadow-[0_8px_28px_rgba(15,23,42,0.04)] space-y-5">
          <div className="flex items-center gap-3 border-b border-slate-100 pb-4">
            <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#e8f5f4] text-[#0d6e6e] border border-[#c7dfdd]">
              <ShieldCheck className="h-5 w-5" />
            </span>
            <div>
              <h2 className="text-base font-bold text-slate-900">Personalized Compliance Action Items</h2>
              <p className="text-xs text-slate-500">
                Action items generated from your Start Fresh guided questionnaire.
              </p>
            </div>
          </div>

          <div className="divide-y divide-slate-100">
            {checklist.map((item) => (
              <div key={item.id} className="py-3.5 flex items-start gap-3">
                <input
                  type="checkbox"
                  checked={item.done}
                  onChange={() => handleToggleChecklist(item)}
                  className="mt-0.5 h-4 w-4 rounded border-slate-300 text-[#0d6e6e] accent-[#0d6e6e] focus:ring-[#0d6e6e] cursor-pointer"
                />
                <div className="flex-1 text-xs">
                  <div className="flex flex-wrap items-center gap-2">
                    <span
                      className={`font-semibold ${
                        item.done ? 'line-through text-slate-400' : 'text-slate-900'
                      }`}
                    >
                      {item.title}
                    </span>
                    <span className="rounded-full border border-[#c7dfdd] bg-[#f4fafa] px-2 py-0.5 text-[10px] font-medium text-[#0d6e6e] uppercase">
                      {item.tier.replace('_', ' ')}
                    </span>
                  </div>
                  <p className="text-slate-500 mt-1 leading-relaxed">{item.reason}</p>
                </div>
                {item.done && (
                  <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-[#0d6e6e]">
                    <CheckCircle2 className="w-3.5 h-3.5" />
                    <span>Done</span>
                  </span>
                )}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
