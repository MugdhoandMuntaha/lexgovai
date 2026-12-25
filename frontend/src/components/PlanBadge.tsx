'use client';

import React from 'react';
import { PlanId } from '@/lib/types';

interface PlanBadgeProps {
  planId?: PlanId | string | null;
  size?: 'sm' | 'md';
}

const PLAN_STYLES: Record<string, { label: string; classes: string }> = {
  free: {
    label: 'Free',
    classes: 'bg-slate-100 text-slate-700 border-slate-200',
  },
  starter: {
    label: 'Starter',
    classes: 'bg-[#f4fafa] text-[#286666] border-[#cfe2e0]',
  },
  growth: {
    label: 'Growth',
    classes: 'bg-[#e8f5f4] text-[#0d6e6e] border-[#b7d6d4]',
  },
  professional: {
    label: 'Professional',
    classes: 'bg-[#0d6e6e] text-white border-[#0d6e6e]',
  },
};

export function PlanBadge({ planId = 'free', size = 'md' }: PlanBadgeProps) {
  const current = PLAN_STYLES[planId || 'free'] || PLAN_STYLES.free;
  const sizeClasses =
    size === 'sm' ? 'text-[11px] px-2.5 py-0.5 font-semibold' : 'text-xs px-3 py-1 font-semibold';

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border whitespace-nowrap ${current.classes} ${sizeClasses}`}
    >
      <span className="h-1.5 w-1.5 rounded-full bg-current opacity-80" />
      {current.label}
    </span>
  );
}
