'use client';

import React from 'react';
import { UsageMeter as UsageMeterType } from '@/lib/types';

interface UsageMeterProps {
  meter: UsageMeterType;
  showResets?: boolean;
}

export function UsageMeter({ meter, showResets = true }: UsageMeterProps) {
  const isZeroLimit = meter.limit <= 0;
  const computedPercent = isZeroLimit
    ? 0
    : Number.isFinite(meter.percent_used)
    ? meter.percent_used
    : Math.round((meter.used / meter.limit) * 100);
  const clampedPercent = Math.max(0, Math.min(computedPercent, 100));
  const isFull = !isZeroLimit && meter.used >= meter.limit;
  const isHigh = !isZeroLimit && clampedPercent >= 80;

  const barColor = isZeroLimit
    ? 'bg-slate-300'
    : isFull || isHigh
    ? 'bg-rose-500'
    : clampedPercent >= 50
    ? 'bg-amber-500'
    : 'bg-[#0d6e6e]';

  const countColor = isFull ? 'text-rose-700 font-semibold' : 'text-slate-700 font-semibold';

  return (
    <div className="space-y-2.5">
      <div className="flex items-center justify-between gap-2 text-xs">
        <span className="font-semibold text-slate-800 truncate">{meter.display_name}</span>
        <span className={`font-mono text-[11px] tabular-nums shrink-0 ${countColor}`}>
          {isZeroLimit ? (
            <span className="text-slate-400">0 / 0 &middot; Locked</span>
          ) : (
            `${meter.used} / ${meter.limit}`
          )}
        </span>
      </div>

      <div className="h-2 w-full overflow-hidden rounded-full bg-[#e3efee]">
        <div
          className={`h-full rounded-full transition-all duration-300 ${barColor}`}
          style={{ width: `${clampedPercent}%` }}
        />
      </div>

      <div className="flex items-center justify-between text-[10px]">
        <span className={isFull ? 'font-semibold text-rose-600' : 'text-slate-500 font-medium'}>
          {isZeroLimit ? 'Not in plan' : isFull ? 'Limit reached' : `${clampedPercent}% used`}
        </span>
        {showResets && meter.resets_at && (
          <span className="text-slate-400">
            Resets {new Date(meter.resets_at).toLocaleDateString()}
          </span>
        )}
      </div>
    </div>
  );
}
