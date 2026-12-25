import React from 'react';
import Link from 'next/link';
import { getAuthHeaders, getServerApiBase } from '@/lib/serverApi';
import { ProvisionReviewClient } from './ProvisionReviewClient';

export const dynamic = 'force-dynamic';
export const revalidate = 0;

export default async function ProvisionReviewPage({
  params,
}: {
  params: Promise<{ provisionId: string }>;
}) {
  const { provisionId } = await params;
  const apiBase = getServerApiBase();
  const authHeaders = await getAuthHeaders();

  const res = await fetch(
    `${apiBase}/monitoring/provisions/${encodeURIComponent(provisionId)}`,
    { headers: authHeaders, cache: 'no-store' },
  );

  if (!res.ok) {
    return (
      <div className="mx-auto max-w-3xl py-16 text-center space-y-4">
        <h1 className="text-xl font-bold text-slate-900">Provision not found</h1>
        <p className="text-sm text-slate-600">
          This legal provision record could not be loaded.
        </p>
        <Link
          href="/monitoring"
          className="inline-flex h-10 items-center rounded-full bg-[#0d6e6e] px-5 text-xs font-semibold text-white"
        >
          Back to Impact Center
        </Link>
      </div>
    );
  }

  const data = await res.json();
  return <ProvisionReviewClient initialData={data} />;
}
