import React from 'react';

export default function AppLoading() {
  return (
    <div className="mx-auto max-w-6xl px-4 py-8 space-y-6 animate-pulse" aria-busy="true" aria-label="Loading page">
      <div className="space-y-2 border-b border-slate-200 pb-6">
        <div className="h-5 w-40 rounded-full bg-[#e8f5f4]" />
        <div className="h-8 w-72 rounded-xl bg-slate-200/80" />
        <div className="h-4 w-96 max-w-full rounded-lg bg-slate-200/60" />
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {[1, 2, 3, 4].map((i) => (
          <div key={i} className="h-24 rounded-2xl border border-[#dce9e7] bg-white p-4 space-y-2.5">
            <div className="h-3 w-20 rounded bg-slate-200/70" />
            <div className="h-6 w-16 rounded bg-slate-200/90" />
          </div>
        ))}
      </div>

      <div className="rounded-2xl border border-[#dce9e7] bg-white p-6 space-y-4">
        <div className="h-5 w-48 rounded bg-slate-200/80" />
        <div className="space-y-2.5">
          <div className="h-4 w-full rounded bg-slate-200/60" />
          <div className="h-4 w-5/6 rounded bg-slate-200/60" />
          <div className="h-4 w-2/3 rounded bg-slate-200/50" />
        </div>
      </div>
    </div>
  );
}
