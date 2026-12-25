import React from 'react';
import { NewsItem } from '@/lib/types';
import { getServerApiBase, getAuthHeaders } from '@/lib/serverApi';
import { CURATED_SME_NEWS, type RegulatoryFeedPost } from '@/lib/regulatoryFeed';
import { NewsFeedClient } from './NewsFeedClient';

export const dynamic = 'force-dynamic';
export const revalidate = 0;

function mapBackendItem(item: NewsItem): RegulatoryFeedPost {
  const isDemo = item.title.toUpperCase().includes('DEMO') || item.title.toUpperCase().includes('HYPOTHETICAL');
  return {
    id: `live-${item.id}`,
    authority: isDemo ? 'LexGOV AI Demo Scenario' : 'Published Regulatory Bulletin',
    handle: isDemo ? '@LexGOV_Demo' : '@LexGOV_Feed',
    initials: isDemo ? 'DM' : 'LG',
    avatarUrl: '/news/avatars/gazette.svg',
    category: 'Tax & VAT',
    jurisdiction: item.jurisdiction || 'Bangladesh',
    publishedAt: item.published_at,
    readTime: '2 min read',
    title: item.title,
    summary: item.content,
    keyPoints: [],
    relatedSop: 'SOP-05 / SOP-17',
    sourceUrl: item.source_url || 'https://nbr.gov.bd/regulations/sros/vat-sros/contents/eng',
    sourceLabel: 'Source Reference',
    imageUrl: '/news/nbr-tax-vat.jpg',
    imageAlt: 'Official regulatory gazette reference',
    verificationStatus: isDemo ? 'DEMO / HYPOTHETICAL' : 'LEGAL VERIFICATION REQUIRED',
    isLiveBackend: true,
  };
}

export default async function NewsPage() {
  let backendPosts: RegulatoryFeedPost[] = [];
  let backendError: string | null = null;

  try {
    const apiBase = getServerApiBase();
    const authHeaders = await getAuthHeaders();
    const res = await fetch(`${apiBase}/news?limit=20`, {
      headers: authHeaders,
      cache: 'no-store',
      signal: AbortSignal.timeout(2500),
    });
    if (res.ok) {
      const data = await res.json();
      const items: NewsItem[] = data.items || [];
      backendPosts = items.map(mapBackendItem);
    } else if (res.status !== 401 && res.status !== 403) {
      backendError = `HTTP ${res.status}`;
    }
  } catch (err: unknown) {
    const msg = err instanceof Error ? err.message : '';
    if (!msg.toLowerCase().includes('timeout') && !msg.toLowerCase().includes('abort')) {
      backendError = msg || 'Unable to reach live bulletin feed.';
    }
  }

  // Show curated 10 real-portal SME briefings first, followed by any backend bulletins (demo items kept at bottom)
  const nonDemoBackend = backendPosts.filter((p) => p.verificationStatus !== 'DEMO / HYPOTHETICAL');
  const demoBackend = backendPosts.filter((p) => p.verificationStatus === 'DEMO / HYPOTHETICAL');
  const allPosts = [...nonDemoBackend, ...CURATED_SME_NEWS, ...demoBackend];

  return <NewsFeedClient posts={allPosts} backendError={backendError} />;
}
