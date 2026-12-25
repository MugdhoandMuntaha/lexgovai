'use client';

import React, { useEffect, useMemo, useState } from 'react';
import Link from 'next/link';
import {
  Bookmark,
  CheckCircle2,
  ExternalLink,
  FileText,
  Radio,
  Search,
  Share2,
  ShieldAlert,
  ShieldCheck,
  Clock,
  ArrowUpRight,
} from 'lucide-react';
import {
  FEED_CATEGORIES,
  OFFICIAL_PORTALS,
  type FeedCategory,
  type RegulatoryFeedPost,
} from '@/lib/regulatoryFeed';

interface NewsFeedClientProps {
  posts: RegulatoryFeedPost[];
  backendError?: string | null;
}

const BOOKMARKS_KEY = 'lexgov_news_bookmarks_v1';

function formatRelativeOrDate(iso: string): string {
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return iso;
  return dt.toLocaleDateString('en-GB', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  });
}

function statusBadgeStyle(status: RegulatoryFeedPost['verificationStatus']): {
  cls: string;
  label: string;
} {
  if (status === 'OFFICIAL PORTAL') {
    return {
      cls: 'border-[#b7d6d4] bg-[#e8f5f4] text-[#0d6e6e]',
      label: 'Official Portal',
    };
  }
  if (status === 'DEMO / HYPOTHETICAL') {
    return {
      cls: 'border-amber-200 bg-amber-50 text-amber-800',
      label: 'Demo / Hypothetical',
    };
  }
  return {
    cls: 'border-slate-200 bg-slate-100 text-slate-700',
    label: 'Verify Provision',
  };
}

export function NewsFeedClient({ posts, backendError }: NewsFeedClientProps) {
  const [category, setCategory] = useState<FeedCategory>('All');
  const [query, setQuery] = useState('');
  const [savedOnly, setSavedOnly] = useState(false);
  const [bookmarks, setBookmarks] = useState<string[]>([]);
  const [copiedId, setCopiedId] = useState<string | null>(null);

  useEffect(() => {
    try {
      const raw = localStorage.getItem(BOOKMARKS_KEY);
      if (raw) {
        const parsed = JSON.parse(raw);
        if (Array.isArray(parsed)) setBookmarks(parsed);
      }
    } catch {
      // ignore storage errors
    }
  }, []);

  const toggleBookmark = (id: string) => {
    setBookmarks((prev) => {
      const next = prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id];
      try {
        localStorage.setItem(BOOKMARKS_KEY, JSON.stringify(next));
      } catch {
        // ignore storage errors
      }
      return next;
    });
  };

  const handleShare = async (post: RegulatoryFeedPost) => {
    const shareText = `${post.title} — ${post.sourceUrl}`;
    try {
      await navigator.clipboard.writeText(shareText);
      setCopiedId(post.id);
      setTimeout(() => setCopiedId(null), 1800);
    } catch {
      // ignore clipboard errors
    }
  };

  const filteredPosts = useMemo(() => {
    const q = query.trim().toLowerCase();
    return posts.filter((post) => {
      if (savedOnly && !bookmarks.includes(post.id)) return false;
      if (category !== 'All' && post.category !== category) return false;
      if (!q) return true;
      return (
        post.title.toLowerCase().includes(q) ||
        post.summary.toLowerCase().includes(q) ||
        post.authority.toLowerCase().includes(q) ||
        post.handle.toLowerCase().includes(q) ||
        post.relatedSop.toLowerCase().includes(q) ||
        post.category.toLowerCase().includes(q)
      );
    });
  }, [posts, category, query, savedOnly, bookmarks]);

  const countsByCategory = useMemo(() => {
    const map: Record<string, number> = { All: posts.length };
    for (const p of posts) {
      map[p.category] = (map[p.category] || 0) + 1;
    }
    return map;
  }, [posts]);

  return (
    <div className="mx-auto max-w-6xl px-4 py-8 space-y-6">
      {/* Masthead Header (Newspaper + Modern Feed) */}
      <header className="flex flex-col gap-4 border-b border-slate-200 pb-6 md:flex-row md:items-end md:justify-between">
        <div className="space-y-2">
          <div className="inline-flex items-center gap-2 rounded-full border border-[#c7dfdd] bg-[#e8f5f4] px-3 py-1 text-[11px] font-semibold text-[#0d6e6e]">
            <Radio className="h-3.5 w-3.5" />
            <span>Bangladesh Regulatory Desk</span>
          </div>
          <h1 className="text-3xl font-bold tracking-tight text-slate-900">
            Regulatory News &amp; Gazette Feed
          </h1>
          <p className="max-w-2xl text-sm text-slate-600 leading-relaxed">
            Curated statutory briefings across NBR, BSTI, BFSA, DIFE, DoE, Fire Service, DNCRP, and the Bangladesh Gazette — built for manufacturing and trading SMEs.
          </p>
        </div>
        <div className="flex items-center gap-2 shrink-0">
          <Link
            href="/monitoring"
            className="inline-flex h-9 items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 text-xs font-semibold text-slate-700 hover:border-[#b7d6d4] hover:text-[#0d6e6e] transition-colors"
          >
            <span>Open Live Monitor</span>
            <ArrowUpRight className="h-3.5 w-3.5" />
          </Link>
        </div>
      </header>

      {backendError && (
        <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-800">
          Live bulletin sync note: {backendError}. Showing curated official-portal SME briefings below.
        </div>
      )}

      {/* Search + Category Filter Strip */}
      <div className="rounded-2xl border border-[#dce9e7] bg-white p-3.5 space-y-3">
        <div className="flex flex-col gap-2.5 sm:flex-row sm:items-center">
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search NBR, BSTI, Labour Act, Mushak-6.3, ECR 2023, SOP..."
              className="h-9 w-full rounded-xl border border-slate-200 bg-slate-50/70 pl-9 pr-3 text-sm text-slate-900 placeholder:text-slate-400 focus:border-[#0d6e6e] focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#0d6e6e]/15"
            />
          </div>
          <button
            type="button"
            onClick={() => setSavedOnly((v) => !v)}
            className={`inline-flex h-9 shrink-0 items-center gap-1.5 rounded-xl border px-3.5 text-xs font-semibold transition-colors ${
              savedOnly
                ? 'border-[#0d6e6e] bg-[#0d6e6e] text-white'
                : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
            }`}
          >
            <Bookmark className="h-3.5 w-3.5" />
            <span>Saved ({bookmarks.length})</span>
          </button>
        </div>

        <div className="flex flex-wrap gap-1.5">
          {FEED_CATEGORIES.map((cat) => {
            const active = category === cat;
            return (
              <button
                key={cat}
                type="button"
                onClick={() => setCategory(cat)}
                className={`inline-flex h-8 items-center gap-1.5 rounded-full border px-3 text-xs font-medium transition-colors ${
                  active
                    ? 'border-slate-900 bg-slate-900 text-white font-semibold'
                    : 'border-slate-200 bg-white text-slate-600 hover:bg-slate-50 hover:text-slate-900'
                }`}
              >
                <span>{cat}</span>
                <span
                  className={`rounded-full px-1.5 py-0.5 text-[10px] font-mono tabular-nums ${
                    active ? 'bg-white/20 text-white' : 'bg-slate-100 text-slate-500'
                  }`}
                >
                  {countsByCategory[cat] || 0}
                </span>
              </button>
            );
          })}
        </div>
      </div>

      {/* Main 2-Column Twitter / Newspaper Feed Layout */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12 items-start">
        {/* Left: Editorial Timeline */}
        <div className="lg:col-span-8 space-y-4">
          {filteredPosts.length === 0 ? (
            <div className="rounded-2xl border border-dashed border-slate-300 bg-white px-6 py-14 text-center space-y-2">
              <p className="text-sm font-semibold text-slate-800">No briefings match your filter</p>
              <p className="text-xs text-slate-500">
                Try clearing the search query or switching back to All categories.
              </p>
              <button
                type="button"
                onClick={() => {
                  setQuery('');
                  setCategory('All');
                  setSavedOnly(false);
                }}
                className="mt-2 inline-flex h-8 items-center rounded-lg bg-slate-900 px-3.5 text-xs font-semibold text-white hover:bg-slate-800"
              >
                Reset Filters
              </button>
            </div>
          ) : (
            filteredPosts.map((post) => {
              const badge = statusBadgeStyle(post.verificationStatus);
              const isSaved = bookmarks.includes(post.id);

              return (
                <article
                  key={post.id}
                  className="overflow-hidden rounded-2xl border border-[#dce9e7] bg-white transition-colors hover:border-[#b7d6d4]"
                >
                  {/* Author / Authority Row (Twitter-style post header) */}
                  <div className="flex items-start justify-between gap-3 px-5 pt-5 pb-3">
                    <div className="flex items-center gap-3 min-w-0">
                      <img
                        src={post.avatarUrl}
                        alt={post.authority}
                        className="h-10 w-10 shrink-0 rounded-full object-cover ring-1 ring-slate-200"
                      />
                      <div className="min-w-0">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span className="truncate text-sm font-semibold text-slate-900">
                            {post.authority}
                          </span>
                          {post.verificationStatus === 'OFFICIAL PORTAL' && (
                            <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-[#0d6e6e]" aria-label="Official portal link" />
                          )}
                        </div>
                        <div className="flex flex-wrap items-center gap-1.5 text-xs text-slate-500">
                          <span className="font-mono">{post.handle}</span>
                          <span>·</span>
                          <time dateTime={post.publishedAt}>{formatRelativeOrDate(post.publishedAt)}</time>
                          <span>·</span>
                          <span className="inline-flex items-center gap-1">
                            <Clock className="h-3 w-3" />
                            {post.readTime}
                          </span>
                        </div>
                      </div>
                    </div>

                    <span className={`shrink-0 rounded-full border px-2.5 py-0.5 text-[10px] font-semibold ${badge.cls}`}>
                      {badge.label}
                    </span>
                  </div>

                  {/* Headline & Lead Copy */}
                  <div className="px-5 pb-3.5 space-y-2">
                    <h2 className="text-[19px] font-bold tracking-tight text-slate-900 leading-snug">
                      {post.title}
                    </h2>
                    <p className="text-sm text-slate-600 leading-relaxed">{post.summary}</p>
                  </div>

                  {/* Editorial Photograph */}
                  {post.imageUrl && (
                    <div className="px-5 pb-4">
                      <a
                        href={post.sourceUrl}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="block overflow-hidden rounded-xl border border-slate-200 bg-slate-100"
                      >
                        <img
                          src={post.imageUrl}
                          alt={post.imageAlt}
                          loading="lazy"
                          className="h-56 w-full object-cover transition-transform duration-300 hover:scale-[1.01] sm:h-64"
                        />
                      </a>
                    </div>
                  )}

                  {/* SME Key Action Points */}
                  {post.keyPoints.length > 0 && (
                    <div className="mx-5 mb-4 rounded-xl border border-slate-100 bg-[#f7fbfa] p-3.5 space-y-1.5">
                      <p className="text-[11px] font-semibold tracking-wider text-[#0d6e6e] uppercase">
                        SME Compliance Checklist
                      </p>
                      <ul className="space-y-1 text-[13px] text-slate-700 leading-snug">
                        {post.keyPoints.map((pt) => (
                          <li key={pt} className="flex items-start gap-2">
                            <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-[#0d6e6e]" />
                            <span>{pt}</span>
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {/* Footer Actions Bar */}
                  <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 px-5 py-3 text-xs">
                    <div className="flex flex-wrap items-center gap-2 min-w-0">
                      <span className="rounded-md bg-slate-100 px-2 py-0.5 font-medium text-slate-700">
                        {post.category}
                      </span>
                      <span className="inline-flex items-center gap-1 rounded-md border border-slate-200 bg-white px-2 py-0.5 font-medium text-slate-600">
                        <FileText className="h-3 w-3 text-slate-400" />
                        <span className="truncate max-w-[190px]">{post.relatedSop}</span>
                      </span>
                    </div>

                    <div className="flex items-center gap-1.5">
                      <button
                        type="button"
                        onClick={() => toggleBookmark(post.id)}
                        aria-label={isSaved ? 'Remove bookmark' : 'Bookmark briefing'}
                        className={`inline-flex h-8 items-center gap-1 rounded-lg border px-2.5 text-xs font-medium transition-colors ${
                          isSaved
                            ? 'border-[#0d6e6e] bg-[#e8f5f4] text-[#0d6e6e]'
                            : 'border-slate-200 bg-white text-slate-600 hover:bg-slate-50'
                        }`}
                      >
                        <Bookmark className="h-3.5 w-3.5" fill={isSaved ? 'currentColor' : 'none'} />
                        <span>{isSaved ? 'Saved' : 'Save'}</span>
                      </button>

                      <button
                        type="button"
                        onClick={() => handleShare(post)}
                        aria-label="Copy source link"
                        className="inline-flex h-8 items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 text-xs font-medium text-slate-600 hover:bg-slate-50 transition-colors"
                      >
                        <Share2 className="h-3.5 w-3.5" />
                        <span>{copiedId === post.id ? 'Copied' : 'Share'}</span>
                      </button>

                      <a
                        href={post.sourceUrl}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex h-8 items-center gap-1 rounded-lg bg-[#0d6e6e] px-3 text-xs font-semibold text-white hover:bg-[#095555] transition-colors"
                      >
                        <span>Official Source</span>
                        <ExternalLink className="h-3 w-3" />
                      </a>
                    </div>
                  </div>
                </article>
              );
            })
          )}
        </div>

        {/* Right: Sticky Official Portals & Legal Notice Rail */}
        <aside className="lg:col-span-4 space-y-4 lg:sticky lg:top-24">
          <div className="rounded-2xl border border-[#dce9e7] bg-white p-5 space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold text-slate-900">Official Bangladesh Portals</h3>
              <ShieldCheck className="h-4 w-4 text-[#0d6e6e]" />
            </div>
            <p className="text-xs text-slate-500">
              Always verify statutory deadlines, SROs, and penalties directly at primary government sources.
            </p>
            <div className="divide-y divide-slate-100">
              {OFFICIAL_PORTALS.map((portal) => (
                <a
                  key={portal.url}
                  href={portal.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="group flex items-center justify-between py-2.5 text-xs transition-colors hover:text-[#0d6e6e]"
                >
                  <div className="min-w-0">
                    <p className="font-semibold text-slate-800 group-hover:text-[#0d6e6e] truncate">
                      {portal.name}
                    </p>
                    <p className="font-mono text-[11px] text-slate-400">{portal.handle}</p>
                  </div>
                  <ExternalLink className="h-3.5 w-3.5 shrink-0 text-slate-400 group-hover:text-[#0d6e6e]" />
                </a>
              ))}
            </div>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-slate-50 p-4 space-y-2">
            <div className="flex items-center gap-2 text-xs font-semibold text-slate-800">
              <ShieldAlert className="h-4 w-4 text-slate-600" />
              <span>Verification Notice</span>
            </div>
            <p className="text-xs text-slate-600 leading-relaxed">
              Curated SME briefings summarize compliance checklists linked to official Bangladesh portals. Specific SRO numbers, tax rates, and statutory deadlines require verification against the active Gazette PDF and qualified legal or tax counsel.
            </p>
            <div className="pt-1 flex gap-2">
              <Link
                href="/laws"
                className="text-xs font-semibold text-[#0d6e6e] hover:underline"
              >
                Browse Legal Library →
              </Link>
            </div>
          </div>
        </aside>
      </div>
    </div>
  );
}
