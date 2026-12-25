'use client';

import React, { useState } from 'react';
import Link from 'next/link';
import { ExternalLink } from 'lucide-react';
import { AuthLegalModal } from './AuthSplitShell';
import { BrandLogo } from './BrandLogo';

const PLATFORM_LINKS = [
  { label: 'Dashboard', href: '/' },
  { label: 'Upload SOP', href: '/upload' },
  { label: 'Regulations Watcher', href: '/regulations' },
  { label: 'Analysis Pipeline', href: '/analysis' },
  { label: 'AI Assistant', href: '/assistant' },
];

const INTELLIGENCE_LINKS = [
  { label: 'Legal Library', href: '/laws' },
  { label: 'Source Coverage', href: '/laws/coverage' },
  { label: 'Monitoring', href: '/monitoring' },
  { label: 'Alert Center', href: '/alerts' },
  { label: 'Regulatory News', href: '/news' },
];

const WORKSPACE_LINKS = [
  { label: 'Pricing', href: '/pricing' },
  { label: 'Team', href: '/team' },
  { label: 'API Keys', href: '/settings/api-keys' },
  { label: 'Support', href: '/support' },
  { label: 'Account & Usage', href: '/account' },
];

const OFFICIAL_PORTALS = [
  { label: 'bdlaws.minlaw.gov.bd', href: 'http://bdlaws.minlaw.gov.bd' },
  { label: 'nbr.gov.bd', href: 'https://nbr.gov.bd' },
  { label: 'Bangladesh Gazette', href: 'https://www.dpp.gov.bd/bgpress' },
  { label: 'RJSC', href: 'https://www.roc.gov.bd' },
  { label: 'Bangladesh Bank', href: 'https://www.bb.org.bd' },
];

export function Footer() {
  const [legalTopic, setLegalTopic] = useState<'privacy' | 'terms' | null>(null);

  return (
    <>
      <footer className="mt-8 border-t border-[#d7e8e6] bg-white">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          {/* Main 4-Column Directory */}
          <div className="py-12 grid grid-cols-1 gap-10 md:grid-cols-12 md:gap-8">
            {/* Brand Column */}
            <div className="md:col-span-4 space-y-4">
              <Link
                href="/"
                className="inline-flex items-center rounded-lg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0d6e6e] focus-visible:ring-offset-2"
              >
                <BrandLogo size="md" />
              </Link>

              <p className="max-w-xs text-[13px] leading-relaxed text-slate-600">
                Bangladesh Regulatory Intelligence &amp; SOP Compliance Workspace.
                Designed for Bangladeshi SMEs and compliance teams.
              </p>

              <div className="inline-flex items-center gap-2 rounded-full border border-[#d7e8e6] bg-[#f4fafa] px-3 py-1.5 text-[11px] font-medium text-[#0d6e6e]">
                <span className="h-1.5 w-1.5 rounded-full bg-[#0d6e6e]" aria-hidden="true" />
                <span>Human legal review required for statutory reliance</span>
              </div>
            </div>

            {/* Platform */}
            <div className="md:col-span-2 sm:col-span-4 space-y-3">
              <h3 className="text-xs font-semibold text-slate-900">Platform</h3>
              <ul className="space-y-2.5">
                {PLATFORM_LINKS.map((item) => (
                  <li key={item.href}>
                    <Link
                      href={item.href}
                      className="text-[13px] text-slate-600 transition-colors hover:text-[#0d6e6e] focus-visible:outline-none focus-visible:underline"
                    >
                      {item.label}
                    </Link>
                  </li>
                ))}
              </ul>
            </div>

            {/* Legal Intelligence */}
            <div className="md:col-span-3 sm:col-span-4 space-y-3">
              <h3 className="text-xs font-semibold text-slate-900">Legal Intelligence</h3>
              <ul className="space-y-2.5">
                {INTELLIGENCE_LINKS.map((item) => (
                  <li key={item.href}>
                    <Link
                      href={item.href}
                      className="text-[13px] text-slate-600 transition-colors hover:text-[#0d6e6e] focus-visible:outline-none focus-visible:underline"
                    >
                      {item.label}
                    </Link>
                  </li>
                ))}
              </ul>
            </div>

            {/* Workspace & Support */}
            <div className="md:col-span-3 sm:col-span-4 space-y-3">
              <h3 className="text-xs font-semibold text-slate-900">Workspace &amp; Support</h3>
              <ul className="space-y-2.5">
                {WORKSPACE_LINKS.map((item) => (
                  <li key={item.href}>
                    <Link
                      href={item.href}
                      className="text-[13px] text-slate-600 transition-colors hover:text-[#0d6e6e] focus-visible:outline-none focus-visible:underline"
                    >
                      {item.label}
                    </Link>
                  </li>
                ))}
              </ul>
            </div>
          </div>

          {/* Official Government Source References Strip */}
          <div className="border-t border-slate-100 py-5 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <span className="text-[11px] font-semibold text-slate-500 shrink-0">
              Official Bangladesh Source Portals
            </span>
            <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
              {OFFICIAL_PORTALS.map((portal) => (
                <a
                  key={portal.href}
                  href={portal.href}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1 text-[11px] font-medium text-slate-600 transition-colors hover:text-[#0d6e6e] focus-visible:outline-none focus-visible:underline"
                >
                  <span>{portal.label}</span>
                  <ExternalLink className="h-3 w-3 text-slate-400" />
                </a>
              ))}
            </div>
          </div>

          {/* Bottom Legal Bar */}
          <div className="border-t border-slate-100 py-6 flex flex-col lg:flex-row lg:items-center justify-between gap-4 text-[11px] text-slate-500">
            <div className="space-y-1">
              <p className="font-medium text-slate-600">
                &copy; 2026 LexGOV AI Technologies Inc. All rights reserved.
              </p>
              <p className="text-slate-500">
                Automated compliance assistance only &mdash; not legal advice. Verify statutory requirements against official sources and qualified counsel.
              </p>
            </div>

            <div className="flex items-center gap-4 shrink-0">
              <button
                type="button"
                onClick={() => setLegalTopic('privacy')}
                className="font-medium text-slate-600 transition-colors hover:text-[#0d6e6e] focus-visible:outline-none focus-visible:underline"
              >
                Privacy Policy
              </button>
              <span aria-hidden="true" className="text-slate-300">&bull;</span>
              <button
                type="button"
                onClick={() => setLegalTopic('terms')}
                className="font-medium text-slate-600 transition-colors hover:text-[#0d6e6e] focus-visible:outline-none focus-visible:underline"
              >
                Terms &amp; Conditions
              </button>
            </div>
          </div>
        </div>
      </footer>

      <AuthLegalModal topic={legalTopic} onClose={() => setLegalTopic(null)} />
    </>
  );
}
