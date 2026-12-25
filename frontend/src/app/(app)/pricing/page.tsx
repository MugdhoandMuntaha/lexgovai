'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import { Check, Clock, ArrowRight, Sparkles, ShieldCheck } from 'lucide-react';
import { getPlans, createCheckout } from '@/lib/api';
import { PlanItem, PlanCapabilityItem, PlanId } from '@/lib/types';
import { useAuth } from '@/context/AuthContext';

const LEVEL_LABELS: Record<string, string> = {
  in_app: 'In-App',
  email_digest: 'Email Digest',
  sms_escalation: 'SMS Escalation',
  multichannel: 'Multi-Channel',
  general: 'General',
  limited: 'Limited',
  basic: 'Basic',
  standard: 'Standard',
  detailed: 'Detailed',
  advanced: 'Advanced',
  full: 'Full',
};

const TIER_EYEBROW: Record<PlanId, string> = {
  free: 'Starter Access',
  starter: 'Small Teams',
  growth: 'Most Popular',
  professional: 'Enterprise',
};

function formatCapabilityLevel(level: string): string {
  const key = level.trim().toLowerCase();
  if (LEVEL_LABELS[key]) return LEVEL_LABELS[key];
  return level
    .replace(/_/g, ' ')
    .replace(/\b\w/g, (c) => c.toUpperCase());
}

export default function PricingPage() {
  const { subscription, refresh, user } = useAuth();
  const [plans, setPlans] = useState<PlanItem[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);
  const [actionPlanId, setActionPlanId] = useState<PlanId | null>(null);

  useEffect(() => {
    let mounted = true;
    getPlans()
      .then((data) => {
        if (!mounted) return;
        const plansList = Array.isArray(data)
          ? data
          : data && typeof data === 'object' && 'plans' in data
          ? Object.values((data as { plans: Record<string, PlanItem> }).plans)
          : [];
        setPlans(plansList);
        setError(null);
        setIsLoading(false);
      })
      .catch((err) => {
        if (!mounted) return;
        setError(err instanceof Error ? err.message : 'Failed to load plans');
        setIsLoading(false);
      });

    return () => {
      mounted = false;
    };
  }, []);

  const handleUpgrade = async (planId: PlanId) => {
    if (!user) {
      window.location.assign('/signup?redirect=/pricing');
      return;
    }
    setActionPlanId(planId);
    setSuccessMsg(null);
    setError(null);
    try {
      const res = await createCheckout(planId);
      await refresh();
      const targetPlan = plans.find((p) => p.id === planId);
      if (res.status === 'completed') {
        setSuccessMsg(
          `Subscription updated to ${targetPlan?.name || planId} successfully. Your plan is now active and saved.`,
        );
      } else if (res.checkout_url && !res.checkout_url.includes('mock=true')) {
        window.location.assign(res.checkout_url);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Checkout failed');
    } finally {
      setActionPlanId(null);
    }
  };

  if (isLoading) {
    return (
      <div className="py-24 text-center">
        <div className="inline-block h-8 w-8 animate-spin rounded-full border-[3px] border-[#0d6e6e] border-r-transparent align-[-0.125em]" />
        <p className="mt-4 text-xs font-medium text-slate-500">
          Loading subscription plans...
        </p>
      </div>
    );
  }

  if (error || plans.length === 0) {
    return (
      <div className="mx-auto max-w-xl rounded-2xl border border-rose-200 bg-rose-50 p-6 text-center text-sm text-rose-700">
        {error || 'Unable to load plan catalog.'}
      </div>
    );
  }

  const currentPlan = user ? (subscription?.plan_id || 'free') : null;

  const capabilitiesList: PlanCapabilityItem[] = plans[0]?.capabilities || [];
  const categories: Record<string, PlanCapabilityItem[]> = {};
  capabilitiesList.forEach((cap) => {
    const cat = cap.category || 'General';
    if (!categories[cat]) categories[cat] = [];
    categories[cat].push(cap);
  });

  return (
    <div className="space-y-16 py-6 sm:py-10">
      {/* Header */}
      <div className="mx-auto max-w-3xl text-center space-y-4">
        <div className="inline-flex items-center gap-2 rounded-full border border-[#c7dfdd] bg-[#e8f5f4] px-3.5 py-1.5 text-xs font-semibold text-[#0d6e6e]">
          <Sparkles className="h-3.5 w-3.5" />
          <span>Transparent Pricing for Bangladeshi Enterprises</span>
        </div>

        <h1 className="text-3xl sm:text-5xl font-extrabold tracking-tight text-slate-900 leading-[1.12]">
          Automate Compliance <span className="text-[#0d6e6e]">at Any Scale</span>
        </h1>

        <p className="mx-auto max-w-2xl text-sm sm:text-base text-slate-600 leading-relaxed">
          Start with a free compliance roadmap or scale up to multi-agent SOP benchmarking,
          source-verified audit reporting, and team review workflows.
        </p>

        {successMsg && (
          <div className="mx-auto max-w-xl rounded-2xl border border-[#b6dfdc] bg-[#e8f5f4] px-4 py-3 text-sm font-medium text-[#0d6e6e]">
            {successMsg}
          </div>
        )}
      </div>

      {/* 4-Column Plan Cards */}
      <div className="grid grid-cols-1 gap-5 md:grid-cols-2 lg:grid-cols-4 lg:gap-6 items-stretch">
        {plans.map((plan) => {
          const pid = plan.id;
          const isCurrent = currentPlan === pid;
          const isFeatured = pid === 'growth';

          return (
            <div
              key={pid}
              className={`relative flex flex-col rounded-[24px] p-6 transition-all ${
                isFeatured
                  ? 'border-[1.5px] border-[#0d6e6e] bg-gradient-to-b from-[#eef8f7] via-white to-white shadow-[0_18px_48px_rgba(13,110,110,0.12)]'
                  : 'border border-[#dce9e7] bg-white shadow-[0_6px_24px_rgba(15,23,42,0.04)] hover:border-[#b7d6d4]'
              }`}
            >
              {/* Single focal floating badge strictly on the featured plan */}
              {isFeatured && (
                <div className="absolute -top-3 left-1/2 -translate-x-1/2 whitespace-nowrap rounded-full bg-[#0d6e6e] px-3.5 py-1 text-[10px] font-bold uppercase tracking-wider text-white shadow-sm">
                  Best for SMEs
                </div>
              )}

              {/* Plan Name & Quiet Eyebrow */}
              <div className="flex items-center justify-between gap-2">
                <h2 className="text-lg font-bold tracking-tight text-slate-900">
                  {plan.name}
                </h2>
                <span
                  className={`rounded-full px-2.5 py-0.5 text-[10px] font-semibold border whitespace-nowrap ${
                    isFeatured
                      ? 'border-[#b7d6d4] bg-[#e8f5f4] text-[#0d6e6e]'
                      : 'border-slate-200 bg-slate-50 text-slate-600'
                  }`}
                >
                  {TIER_EYEBROW[pid] || 'Plan'}
                </span>
              </div>

              <p className="mt-2.5 min-h-[54px] text-xs leading-relaxed text-slate-600">
                {plan.description}
              </p>

              {/* Price */}
              <div className="mt-4 flex items-baseline gap-1.5 border-b border-slate-100 pb-5">
                <span className="text-4xl font-extrabold tracking-tight text-slate-900 tabular-nums">
                  ৳{plan.price_bdt_monthly.toLocaleString()}
                </span>
                <span className="text-xs font-medium text-slate-500">/ month</span>
              </div>

              {/* Personalization note (uniform height) */}
              <div className="mt-4 flex min-h-[48px] items-center rounded-xl border border-[#e3efee] bg-[#f6fbfa] px-3.5 py-2 text-[11px] leading-snug text-slate-600">
                <span>
                  Personalization:{' '}
                  <strong className="font-semibold text-slate-900">
                    {plan.personalization_label}
                  </strong>
                </span>
              </div>

              {/* Key Quotas */}
              <div className="mt-5 flex-1 space-y-2.5">
                <div className="text-[11px] font-semibold text-slate-500">
                  Included quotas
                </div>
                <ul className="divide-y divide-slate-100 text-xs">
                  <li className="flex items-center justify-between py-2">
                    <span className="text-slate-600">Detailed analyses</span>
                    <span className="font-mono font-semibold text-slate-900 tabular-nums">
                      {plan.limits.detailed_analyses || '0'}/mo
                    </span>
                  </li>
                  <li className="flex items-center justify-between py-2">
                    <span className="text-slate-600">SOP documents</span>
                    <span className="font-mono font-semibold text-slate-900 tabular-nums">
                      {plan.limits.sop_documents || '0'}
                    </span>
                  </li>
                  <li className="flex items-center justify-between py-2">
                    <span className="text-slate-600">Audit retention</span>
                    <span className="font-mono font-semibold text-slate-900 tabular-nums">
                      {plan.audit_history_days ? `${plan.audit_history_days} days` : 'Immediate'}
                    </span>
                  </li>
                </ul>
              </div>

              {/* CTA */}
              <div className="mt-6 pt-2">
                {isCurrent ? (
                  <button
                    disabled
                    className="inline-flex h-11 w-full items-center justify-center rounded-full border border-slate-200 bg-slate-100 text-xs font-semibold text-slate-500 cursor-not-allowed"
                  >
                    Current Plan
                  </button>
                ) : (
                  <button
                    type="button"
                    onClick={() => handleUpgrade(pid)}
                    disabled={actionPlanId === pid}
                    className={`inline-flex h-11 w-full items-center justify-center gap-1.5 rounded-full text-xs font-semibold transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0d6e6e] focus-visible:ring-offset-2 disabled:opacity-60 ${
                      isFeatured
                        ? 'bg-[#0d6e6e] text-white shadow-[0_6px_16px_rgba(13,110,110,0.22)] hover:bg-[#0a5959]'
                        : 'border border-slate-300 bg-white text-slate-900 hover:border-[#0d6e6e] hover:bg-[#f4fafa] hover:text-[#0d6e6e]'
                    }`}
                  >
                    <span>
                      {actionPlanId === pid
                        ? 'Processing...'
                        : !user
                        ? pid === 'free'
                          ? 'Get Started Free'
                          : `Start with ${plan.name}`
                        : pid === 'free'
                        ? 'Switch to Free'
                        : `Upgrade to ${plan.name}`}
                    </span>
                    {actionPlanId !== pid && <ArrowRight className="h-3.5 w-3.5" />}
                  </button>
                )}
              </div>
            </div>
          );
        })}
      </div>

      {/* Full Capability & Feature Matrix */}
      <div className="space-y-6">
        <div className="text-center space-y-1.5">
          <h2 className="text-2xl sm:text-3xl font-bold tracking-tight text-slate-900">
            Full Capability &amp; Feature Matrix
          </h2>
          <p className="text-xs sm:text-sm text-slate-500">
            Compare all {capabilitiesList.length} platform capabilities side-by-side
          </p>
        </div>

        <div className="overflow-x-auto rounded-[24px] border border-[#dce9e7] bg-white shadow-[0_8px_32px_rgba(15,23,42,0.04)]">
          <table className="w-full min-w-[680px] text-left text-xs border-collapse">
            <thead>
              <tr className="border-b border-[#dce9e7] bg-[#f6fbfa] text-slate-700">
                <th className="py-4 pl-6 pr-4 font-semibold w-[36%]">Capability</th>
                {plans.map((p) => (
                  <th
                    key={p.id}
                    className={`py-4 px-4 font-bold text-center w-[16%] ${
                      p.id === 'growth' ? 'bg-[#e8f5f4] text-[#0d6e6e]' : 'text-slate-900'
                    }`}
                  >
                    <span>{p.name}</span>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {Object.entries(categories).map(([category, caps]) => (
                <React.Fragment key={category}>
                  <tr className="bg-slate-50/75">
                    <td
                      colSpan={plans.length + 1}
                      className="py-2.5 pl-6 pr-4 text-[11px] font-bold tracking-wide text-[#0d6e6e]"
                    >
                      {formatCapabilityLevel(category)}
                    </td>
                  </tr>
                  {caps.map((cap) => (
                    <tr key={cap.key} className="transition-colors hover:bg-[#f8fcfb]">
                      <td className="py-3.5 pl-6 pr-4">
                        <div className="font-semibold text-slate-900 flex flex-wrap items-center gap-2">
                          <span>{cap.display_name}</span>
                          {!cap.implemented && (
                            <span className="inline-flex items-center gap-1 rounded-full border border-amber-200 bg-amber-50 px-2 py-0.5 text-[10px] font-medium text-amber-800">
                              <Clock className="h-2.5 w-2.5" />
                              <span>Coming soon</span>
                            </span>
                          )}
                        </div>
                        {cap.description && (
                          <p className="mt-0.5 text-[11px] leading-relaxed text-slate-500">
                            {cap.description}
                          </p>
                        )}
                      </td>
                      {plans.map((p) => {
                        const planCap = p.capabilities.find((c) => c.key === cap.key);
                        const level = planCap?.level || 'off';
                        const isOff = level === 'off';
                        const isOn = level === 'on';
                        const isGrowthCol = p.id === 'growth';

                        return (
                          <td
                            key={p.id}
                            className={`py-3.5 px-4 text-center align-middle ${
                              isGrowthCol ? 'bg-[#f4fafa]/70' : ''
                            }`}
                          >
                            {isOn ? (
                              <span className="mx-auto inline-flex h-6 w-6 items-center justify-center rounded-full bg-[#e8f5f4] text-[#0d6e6e]">
                                <Check className="h-3.5 w-3.5 stroke-[2.5]" />
                              </span>
                            ) : isOff ? (
                              <span className="text-slate-300 font-medium">&mdash;</span>
                            ) : (
                              <span
                                className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-[10px] font-semibold border whitespace-nowrap ${
                                  isGrowthCol
                                    ? 'border-[#b7d6d4] bg-white text-[#0d6e6e]'
                                    : 'border-slate-200 bg-slate-50 text-slate-700'
                                }`}
                              >
                                {formatCapabilityLevel(level)}
                              </span>
                            )}
                          </td>
                        );
                      })}
                    </tr>
                  ))}
                </React.Fragment>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Bottom Enterprise Assurance Strip */}
      <div className="rounded-[24px] border border-[#c7dfdd] bg-[#f2f9f8] p-6 sm:p-8 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-6">
        <div className="flex items-start gap-3.5 max-w-2xl">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-[#0d6e6e] text-white">
            <ShieldCheck className="h-5 w-5" />
          </div>
          <div className="space-y-1">
            <h3 className="text-base font-bold text-slate-900">
              Need custom volume, dedicated onboarding, or legal-team seats?
            </h3>
            <p className="text-xs leading-relaxed text-slate-600">
              Talk to our team for custom monthly SOP analysis limits, private workspace setup,
              or integration support tailored to Bangladeshi enterprises.
            </p>
          </div>
        </div>
        <Link
          href="/support"
          className="inline-flex h-11 shrink-0 items-center gap-2 rounded-full bg-white border border-[#c7dfdd] px-6 text-xs font-semibold text-[#0d6e6e] shadow-2xs transition-colors hover:bg-[#e8f5f4]"
        >
          <span>Contact Support</span>
          <ArrowRight className="h-3.5 w-3.5" />
        </Link>
      </div>
    </div>
  );
}
