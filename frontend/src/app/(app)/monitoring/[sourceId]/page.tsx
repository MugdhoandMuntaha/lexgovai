import React from 'react';
import Link from 'next/link';
import { ArrowLeft } from 'lucide-react';
import { getAuthHeaders, getServerApiBase } from '@/lib/serverApi';
import { RegulatoryItemClient } from './RegulatoryItemClient';

export const dynamic = 'force-dynamic';
export const revalidate = 0;

export default async function RegulatoryItemDetailPage({
  params,
}: {
  params: Promise<{ sourceId: string }>;
}) {
  const { sourceId } = await params;
  const apiBase = getServerApiBase();
  const authHeaders = await getAuthHeaders();

  let item: Record<string, unknown> | null = null;
  try {
    const res = await fetch(
      `${apiBase}/monitoring/intelligence/${encodeURIComponent(sourceId)}`,
      { headers: authHeaders, cache: 'no-store' },
    );
    if (res.ok) {
      item = (await res.json()) as Record<string, unknown>;
    }
  } catch (err) {
    console.error('Failed to load regulatory item dossier:', err);
  }

  if (!item) {
    return (
      <div className="mx-auto max-w-3xl py-16 text-center space-y-4">
        <h1 className="text-xl font-bold text-slate-900">Regulatory item not found</h1>
        <p className="text-sm text-slate-500">
          This monitored source could not be loaded. It may have been removed or requires re-authentication.
        </p>
        <Link
          href="/monitoring"
          className="inline-flex h-10 items-center gap-2 rounded-full bg-[#0d6e6e] px-5 text-xs font-semibold text-white hover:bg-[#0a5959]"
        >
          <ArrowLeft className="h-4 w-4" />
          <span>Back to Impact Center</span>
        </Link>
      </div>
    );
  }

  return <RegulatoryItemClient initialItem={item} />;
}
