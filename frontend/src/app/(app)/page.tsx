'use client';

import React from 'react';
import Link from 'next/link';
import {
  ArrowRight,
  BookOpen,
  FileCheck2,
  LayoutDashboard,
  Play,
  Scale,
  Search,
  Shield,
  Sparkles,
  Upload,
  Bell,
  Users,
  CreditCard,
  Activity,
  CheckCircle2,
  Clock,
  ShieldCheck,
  GitCompare,
} from 'lucide-react';
import { LegalDisclaimer } from '@/components/LegalDisclaimer';
import { BrandLogo, BrandMark } from '@/components/BrandLogo';
import { useAuth } from '@/context/AuthContext';

const WORKSPACE_NAV: Array<{
  group: string;
  items: Array<{
    label: string;
    href: string;
    icon: React.ComponentType<{ className?: string }>;
    active?: boolean;
  }>;
}> = [
  { group: 'Overview', items: [{ label: 'Dashboard', href: '/', icon: LayoutDashboard, active: true }] },
  {
    group: 'Compliance',
    items: [
      { label: 'Upload SOP', href: '/upload', icon: Upload },
      { label: 'Reg. Watcher', href: '/regulations', icon: GitCompare },
      { label: 'Analysis', href: '/analysis', icon: Activity },
    ],
  },
  {
    group: 'Intelligence',
    items: [
      { label: 'Legal Library', href: '/laws', icon: BookOpen },
      { label: 'Alerts', href: '/alerts', icon: Bell },
    ],
  },
  {
    group: 'Workspace',
    items: [
      { label: 'Team', href: '/team', icon: Users },
      { label: 'Pricing', href: '/pricing', icon: CreditCard },
    ],
  },
];

const PIPELINE_STEPS = [
  { step: '01', name: 'Watcher', task: 'Diff Regulation Text' },
  { step: '02', name: 'Retriever', task: 'Query SOP Embeddings' },
  { step: '03', name: 'Impact Analyzer', task: 'Detect Gaps & Risks' },
  { step: '04', name: 'Generator', task: 'Draft Policy Redlines' },
  { step: '05', name: 'Critic / Verifier', task: 'Verify Sources & Citations' },
];

const STATUTORY_PILLARS = [
  { label: 'VAT', height: 84, active: false },
  { label: 'Tax', height: 70, active: false },
  { label: 'Labor', height: 92, active: true },
  { label: 'Co.', height: 64, active: false },
  { label: 'Cust.', height: 56, active: false },
  { label: 'Env.', height: 48, active: false },
  { label: 'FX', height: 60, active: false },
];

export default function Home() {
  const { user, workspace, subscription } = useAuth();
  const displayName = user?.full_name || user?.email?.split('@')[0] || 'Guest Preview';
  const displayEmail = user?.email || workspace?.name || 'Sign in to analyze SOPs';
  const planLabel = user ? (subscription?.plan_id || 'free') : 'preview';
  const initials = user
    ? displayName
        .split(' ')
        .map((p) => p[0])
        .join('')
        .slice(0, 2)
        .toUpperCase()
    : 'LG';

  return (
    <div className="space-y-12 py-2">
      {/* Hero Section with Fluted Mint-Teal Backdrop & Elevated Command Preview */}
      <section
        className="relative overflow-hidden rounded-[28px] border border-[#cfe5e3] px-4 pt-12 pb-8 sm:px-8 sm:pt-16 sm:pb-12 shadow-[0_12px_40px_rgba(13,110,110,0.06)]"
        style={{
          backgroundImage:
            'repeating-linear-gradient(90deg, rgba(255,255,255,0.42) 0px, rgba(255,255,255,0.42) 72px, rgba(204,235,232,0.22) 72px, rgba(204,235,232,0.22) 73px), linear-gradient(180deg, #e5f5f3 0%, #f1f9f8 58%, #eaf5f4 100%)',
        }}
      >
        {/* Centered Editorial Hero Copy */}
        <div className="relative z-10 mx-auto max-w-3xl text-center space-y-6">
          <h1 className="text-4xl sm:text-5xl lg:text-[54px] font-extrabold tracking-tight text-slate-900 leading-[1.12]">
            <span className="inline-flex flex-wrap items-center justify-center gap-3">
              <span>Smart</span>
              <BrandMark size={52} className="shadow-[0_8px_20px_rgba(13,110,110,0.22)] rounded-[14px]" />
              <span>Compliance</span>
            </span>
            <span className="block mt-1 text-[#0d6e6e]">Management, Simplified</span>
          </h1>

          <p className="mx-auto max-w-2xl text-sm sm:text-base text-slate-600 leading-relaxed">
            Benchmark your company Standard Operating Procedures (SOPs) against Bangladesh regulatory updates,
            verify legal citations across official sources, and prepare counsel-reviewed policy drafts from one workspace.
          </p>

          {/* Pill CTAs preserving existing routes */}
          <div className="flex flex-wrap items-center justify-center gap-3 pt-2">
            <Link
              href="/upload"
              className="inline-flex h-11 items-center gap-2 rounded-full bg-[#0d6e6e] hover:bg-[#0a5959] px-7 text-sm font-semibold text-white shadow-[0_6px_16px_rgba(13,110,110,0.22)] transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0d6e6e] focus-visible:ring-offset-2"
            >
              <span>Get Started</span>
              <ArrowRight className="h-4 w-4" />
            </Link>

            <Link
              href="/regulations"
              className="inline-flex h-11 items-center gap-2 rounded-full border border-[#c7dfdd] bg-white hover:bg-[#f4fbfa] px-6 text-sm font-semibold text-slate-800 shadow-2xs transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0d6e6e] focus-visible:ring-offset-2"
            >
              <Play className="h-3.5 w-3.5 text-[#0d6e6e]" />
              <span>Regulation Diff</span>
            </Link>

            <Link
              href="/laws"
              className="inline-flex h-11 items-center gap-2 rounded-full border border-[#c7dfdd] bg-white/80 hover:bg-white px-6 text-sm font-semibold text-[#0d6e6e] transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0d6e6e] focus-visible:ring-offset-2"
            >
              <BookOpen className="h-4 w-4" />
              <span>Legal Library</span>
            </Link>
          </div>
        </div>

        {/* Elevated Command Dashboard Preview Frame */}
        <div className="relative z-10 mx-auto mt-10 sm:mt-12 max-w-[1060px] rounded-[24px] border border-white/80 bg-white/95 p-3 sm:p-4 shadow-[0_24px_64px_rgba(15,23,42,0.10)] backdrop-blur-[4px]">
          <div className="grid grid-cols-1 lg:grid-cols-12 overflow-hidden rounded-[18px] border border-slate-200/80 bg-[#f8fbfb]">
            {/* Mini Sidebar */}
            <aside className="hidden lg:flex lg:col-span-3 xl:col-span-2 flex-col justify-between border-r border-slate-200/80 bg-white p-4">
              <div className="space-y-4">
                <div className="flex items-center px-2">
                  <BrandLogo size="sm" />
                </div>

                <div className="space-y-4 pt-1">
                  {WORKSPACE_NAV.map((section) => (
                    <div key={section.group} className="space-y-1">
                      <div className="px-2 text-[10px] font-semibold text-slate-400">
                        {section.group}
                      </div>
                      {section.items.map((item) => {
                        const Icon = item.icon;
                        return (
                          <Link
                            key={item.href}
                            href={item.href}
                            className={`flex h-8 items-center gap-2 rounded-lg px-2 text-xs font-medium transition-colors ${
                              item.active
                                ? 'bg-[#e8f5f4] text-[#0d6e6e]'
                                : 'text-slate-600 hover:bg-slate-50 hover:text-slate-900'
                            }`}
                          >
                            <Icon className="h-3.5 w-3.5 shrink-0" />
                            <span className="truncate">{item.label}</span>
                          </Link>
                        );
                      })}
                    </div>
                  ))}
                </div>
              </div>
            </aside>

            {/* Main Command Canvas */}
            <div className="lg:col-span-9 xl:col-span-10 flex flex-col">
              {/* Mini Topbar */}
              <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200/80 bg-white px-4 py-3 sm:px-6">
                <Link
                  href="/laws"
                  className="flex h-9 w-full sm:w-72 items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 px-3 text-xs text-slate-400 transition-colors hover:border-[#0d6e6e]/40 hover:text-slate-600"
                >
                  <Search className="h-3.5 w-3.5 shrink-0" />
                  <span className="truncate">Search laws, SROs, SOP sections...</span>
                </Link>

                <div className="flex items-center gap-3 ml-auto">
                  <span className="hidden sm:inline-flex items-center rounded-full border border-[#cce5e3] bg-[#e8f5f4] px-2.5 py-0.5 text-[10px] font-bold uppercase tracking-wider text-[#0d6e6e]">
                    {planLabel} {user ? 'plan' : 'mode'}
                  </span>
                  <div className="flex items-center gap-2">
                    <div className="flex h-8 w-8 items-center justify-center rounded-full bg-[#0d6e6e] text-[11px] font-bold text-white">
                      {initials}
                    </div>
                    <div className="hidden sm:block leading-tight">
                      <div className="text-xs font-semibold text-slate-900">{displayName}</div>
                      <div className="text-[10px] text-slate-500 max-w-[140px] truncate">{displayEmail}</div>
                    </div>
                  </div>
                </div>
              </div>

              {/* Dashboard Body */}
              <div className="p-4 sm:p-6 space-y-5">
                <div className="flex flex-wrap items-end justify-between gap-2">
                  <div>
                    <h2 className="text-lg sm:text-xl font-bold tracking-tight text-slate-900">
                      Compliance Command Dashboard
                    </h2>
                    <p className="text-xs text-slate-500">
                      Executive overview of your multi-agent regulatory verification pipeline
                    </p>
                  </div>
                  <Link
                    href="/analysis"
                    className="inline-flex items-center gap-1 text-xs font-semibold text-[#0d6e6e] hover:underline"
                  >
                    <span>Open Pipeline</span>
                    <ArrowRight className="h-3.5 w-3.5" />
                  </Link>
                </div>

                {/* 4 Architecture KPI Cards (truthful workspace facts, no fabricated numbers) */}
                <div className="grid grid-cols-2 md:grid-cols-4 gap-3 sm:gap-4">
                  <div className="rounded-2xl border border-slate-200/80 bg-white p-4 shadow-2xs space-y-2">
                    <div className="flex items-center gap-1.5 text-[11px] font-medium text-slate-500">
                      <Activity className="h-3.5 w-3.5 text-[#0d6e6e]" />
                      <span>Active Pipeline</span>
                    </div>
                    <div className="text-xl sm:text-2xl font-extrabold text-slate-900">5 Agents</div>
                    <div className="text-[11px] font-medium text-[#0d6e6e]">Watcher to Verifier</div>
                  </div>

                  <div className="rounded-2xl border border-slate-200/80 bg-white p-4 shadow-2xs space-y-2">
                    <div className="flex items-center gap-1.5 text-[11px] font-medium text-slate-500">
                      <Clock className="h-3.5 w-3.5 text-[#0d6e6e]" />
                      <span>Citation Check</span>
                    </div>
                    <div className="text-xl sm:text-2xl font-extrabold text-slate-900">7 Steps</div>
                    <div className="text-[11px] font-medium text-[#0d6e6e]">Deterministic check</div>
                  </div>

                  <div className="rounded-2xl border border-slate-200/80 bg-white p-4 shadow-2xs space-y-2">
                    <div className="flex items-center gap-1.5 text-[11px] font-medium text-slate-500">
                      <ShieldCheck className="h-3.5 w-3.5 text-[#0d6e6e]" />
                      <span>Statutory Scope</span>
                    </div>
                    <div className="text-xl sm:text-2xl font-extrabold text-slate-900">BD Laws</div>
                    <div className="text-[11px] font-medium text-[#0d6e6e]">Acts, SROs &amp; Gazette</div>
                  </div>

                  <div className="rounded-2xl border border-slate-200/80 bg-white p-4 shadow-2xs space-y-2">
                    <div className="flex items-center gap-1.5 text-[11px] font-medium text-slate-500">
                      <CheckCircle2 className="h-3.5 w-3.5 text-[#0d6e6e]" />
                      <span>Review Policy</span>
                    </div>
                    <div className="text-xl sm:text-2xl font-extrabold text-slate-900">Gated</div>
                    <div className="text-[11px] font-medium text-[#0d6e6e]">Counsel sign-off req.</div>
                  </div>
                </div>

                {/* 2 Visual Architecture Charts matching reference layout */}
                <div className="grid grid-cols-1 md:grid-cols-12 gap-4">
                  {/* Left: Multi-Agent Verification Progression */}
                  <div className="md:col-span-7 rounded-2xl border border-slate-200/80 bg-white p-4 sm:p-5 shadow-2xs space-y-3">
                    <div className="flex items-center justify-between gap-2">
                      <div>
                        <h3 className="text-sm font-bold text-slate-900">Verification Stage Progression</h3>
                        <p className="text-[11px] text-slate-500">From raw diff extraction to cited draft review</p>
                      </div>
                      <span className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-[10px] font-semibold text-slate-600">
                        Pipeline
                      </span>
                    </div>

                    <div className="relative pt-2">
                      <svg
                        viewBox="0 0 420 130"
                        className="h-32 w-full"
                        role="img"
                        aria-label="Illustration of five-stage regulatory verification progression"
                      >
                        <defs>
                          <linearGradient id="lexTealFill" x1="0" y1="0" x2="0" y2="1">
                            <stop offset="0%" stopColor="#149191" stopOpacity="0.22" />
                            <stop offset="100%" stopColor="#149191" stopOpacity="0.01" />
                          </linearGradient>
                        </defs>
                        {/* Horizontal grid lines */}
                        <line x1="0" y1="20" x2="420" y2="20" stroke="#e2eceb" strokeDasharray="3 3" />
                        <line x1="0" y1="60" x2="420" y2="60" stroke="#e2eceb" strokeDasharray="3 3" />
                        <line x1="0" y1="100" x2="420" y2="100" stroke="#e2eceb" />
                        {/* Area */}
                        <path
                          d="M 10 92 L 100 76 L 195 54 L 295 40 L 405 22 L 405 100 L 10 100 Z"
                          fill="url(#lexTealFill)"
                        />
                        {/* Line */}
                        <path
                          d="M 10 92 L 100 76 L 195 54 L 295 40 L 405 22"
                          fill="none"
                          stroke="#0d6e6e"
                          strokeWidth="2.5"
                          strokeLinecap="round"
                          strokeLinejoin="round"
                        />
                        {/* Stage nodes */}
                        {[
                          { x: 10, y: 92, lbl: 'Diff' },
                          { x: 100, y: 76, lbl: 'RAG' },
                          { x: 195, y: 54, lbl: 'Gap' },
                          { x: 295, y: 40, lbl: 'Draft' },
                          { x: 405, y: 22, lbl: 'Verify' },
                        ].map((pt) => (
                          <g key={pt.lbl}>
                            <circle cx={pt.x} cy={pt.y} r="4.5" fill="#ffffff" stroke="#0d6e6e" strokeWidth="2.5" />
                            <text
                              x={pt.x}
                              y="120"
                              textAnchor={pt.x === 10 ? 'start' : pt.x === 405 ? 'end' : 'middle'}
                              fontSize="10"
                              fill="#64748b"
                              fontFamily="system-ui, sans-serif"
                            >
                              {pt.lbl}
                            </text>
                          </g>
                        ))}
                      </svg>
                    </div>
                  </div>

                  {/* Right: Statutory Coverage Pillars */}
                  <div className="md:col-span-5 rounded-2xl border border-slate-200/80 bg-white p-4 sm:p-5 shadow-2xs space-y-3">
                    <div className="flex items-center justify-between gap-2">
                      <div>
                        <h3 className="text-sm font-bold text-slate-900">Regulatory Domains</h3>
                        <p className="text-[11px] text-slate-500">Tracked Bangladesh legal pillars</p>
                      </div>
                      <Link
                        href="/laws/coverage"
                        className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-[10px] font-semibold text-slate-600 hover:text-[#0d6e6e]"
                      >
                        Coverage
                      </Link>
                    </div>

                    <div className="flex h-32 items-end justify-between gap-2 pt-3 px-1">
                      {STATUTORY_PILLARS.map((bar) => (
                        <div key={bar.label} className="flex flex-1 flex-col items-center gap-2 h-full justify-end">
                          <div
                            className={`w-full max-w-[28px] rounded-t-lg transition-colors ${
                              bar.active ? 'bg-[#0d6e6e]' : 'bg-[#e3efee]'
                            }`}
                            style={{ height: `${bar.height}%` }}
                          />
                          <span className="text-[10px] font-medium text-slate-500">{bar.label}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Core Enterprise Architecture Grid */}
      <section className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <div className="p-6 rounded-2xl bg-white border border-slate-200/90 shadow-2xs space-y-3">
          <div className="w-10 h-10 rounded-xl bg-[#e8f5f4] border border-[#c7dfdd] flex items-center justify-center text-[#0d6e6e]">
            <Shield className="w-5 h-5" />
          </div>
          <h3 className="text-base font-bold text-slate-900">Cryptographic Regulatory Watcher</h3>
          <p className="text-xs text-slate-600 leading-relaxed">
            Agent 1 diffs regulatory amendments, extracting obligations, deadline changes, and stated penalty clauses with SHA-256 version tracking.
          </p>
        </div>

        <div className="p-6 rounded-2xl bg-white border border-slate-200/90 shadow-2xs space-y-3">
          <div className="w-10 h-10 rounded-xl bg-[#e8f5f4] border border-[#c7dfdd] flex items-center justify-center text-[#0d6e6e]">
            <Scale className="w-5 h-5" />
          </div>
          <h3 className="text-base font-bold text-slate-900">Multi-Agent Vector RAG</h3>
          <p className="text-xs text-slate-600 leading-relaxed">
            Agents 2 &amp; 3 perform top-k vector searches across ChromaDB embeddings to surface conflicts between SOP rules and regulatory texts.
          </p>
        </div>

        <div className="p-6 rounded-2xl bg-white border border-slate-200/90 shadow-2xs space-y-3">
          <div className="w-10 h-10 rounded-xl bg-[#e8f5f4] border border-[#c7dfdd] flex items-center justify-center text-[#0d6e6e]">
            <FileCheck2 className="w-5 h-5" />
          </div>
          <h3 className="text-base font-bold text-slate-900">Source &amp; Citation Integrity Verifier</h3>
          <p className="text-xs text-slate-600 leading-relaxed">
            Agent 5 checks source provenance, provision existence, deadline/penalty support, and RapidFuzz snippet alignment, flagging unverified claims for legal review.
          </p>
        </div>
      </section>

      {/* Bangladesh Legal Library Spotlight */}
      <section className="p-6 sm:p-8 rounded-3xl bg-[#0d6e6e] text-white border border-[#0a5959] shadow-sm flex flex-col md:flex-row items-start md:items-center justify-between gap-6">
        <div className="space-y-2 max-w-2xl">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-white/15 border border-white/25 text-white text-xs font-semibold uppercase tracking-wider">
            <Sparkles className="w-3.5 h-3.5" />
            <span>Authoritative Statutory Repository</span>
          </div>
          <h2 className="text-xl sm:text-2xl font-extrabold tracking-tight">
            Explore Bangladesh Laws &amp; Gazette Enactments
          </h2>
          <p className="text-xs sm:text-sm text-[#e1f3f1] leading-relaxed">
            Access acts, ordinances, SROs, and circulars from Bangladesh government portals. Search in English or Bengali, compare editions with clause-level diffs, and verify SOP obligations with traceable source records.
          </p>
        </div>

        <Link
          href="/laws"
          className="inline-flex h-11 items-center gap-2 rounded-full bg-white hover:bg-[#f1f9f8] px-6 text-xs font-bold uppercase tracking-wider text-[#0d6e6e] transition-colors shrink-0 shadow-2xs"
        >
          <span>Browse Legal Library</span>
          <ArrowRight className="w-4 h-4" />
        </Link>
      </section>

      {/* 5-Agent RAG Process Workflow */}
      <section className="bg-white border border-slate-200/90 rounded-3xl p-6 sm:p-8 space-y-6 shadow-2xs">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-4">
          <div>
            <h2 className="text-xl font-bold text-slate-900">Multi-Agent Intelligence Workflow</h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Automated pipeline execution with mandatory human legal review gates
            </p>
          </div>
          <span className="px-3 py-1 rounded-full text-xs font-mono font-semibold bg-[#e8f5f4] text-[#0d6e6e] border border-[#c7dfdd]">
            5 ACTIVE AGENTS
          </span>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
          {PIPELINE_STEPS.map((item) => (
            <div
              key={item.step}
              className="p-4 rounded-2xl bg-[#f8fbfb] border border-slate-200/80 space-y-2"
            >
              <div className="text-[10px] font-mono font-bold text-[#0d6e6e] uppercase tracking-widest">
                Agent {item.step}
              </div>
              <div className="text-sm font-bold text-slate-900">{item.name}</div>
              <div className="text-xs text-slate-500">{item.task}</div>
            </div>
          ))}
        </div>
      </section>

      {/* Subscription Pricing Banner */}
      <section className="rounded-3xl border border-[#c7dfdd] bg-[#f2f9f8] p-6 sm:p-10 shadow-2xs">
        <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-6">
          <div className="space-y-2 max-w-2xl">
            <span className="text-[11px] font-bold uppercase tracking-wider text-[#0d6e6e]">
              Subscription Plans &amp; Metering
            </span>
            <h2 className="text-2xl font-bold tracking-tight text-slate-900">
              Transparent Compliance Pricing for Any Enterprise Stage
            </h2>
            <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
              Start free with our 9-step guided questionnaire, or upgrade to Starter (৳999/mo) and Growth (৳2,999/mo) for full SOP document indexing and multi-agent RAG impact analysis.
            </p>
          </div>
          <Link
            href="/pricing"
            className="inline-flex h-11 items-center gap-2 rounded-full bg-[#0d6e6e] hover:bg-[#0a5959] px-6 text-xs font-bold text-white transition-colors shrink-0 shadow-2xs"
          >
            <span>Compare Plans &amp; Pricing</span>
            <ArrowRight className="w-4 h-4" />
          </Link>
        </div>
      </section>

      {/* Legal Notice Footer */}
      <LegalDisclaimer />
    </div>
  );
}
