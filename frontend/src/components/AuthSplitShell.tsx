'use client';

import React, { useState } from 'react';
import Link from 'next/link';
import { Eye, EyeOff, X } from 'lucide-react';
import { BrandLogo } from './BrandLogo';

interface AuthSplitShellProps {
  panelSide: 'left' | 'right';
  panelTitle: string;
  panelDescription: string;
  panelCtaLabel: string;
  panelCtaHref: string;
  children: React.ReactNode;
}

function PanelBackdropShapes() {
  return (
    <svg
      aria-hidden="true"
      className="pointer-events-none absolute inset-0 h-full w-full"
      viewBox="0 0 400 600"
      preserveAspectRatio="xMidYMid slice"
    >
      {/* Subtle tonal geometric shapes echoing clean flat editorial design */}
      <polygon points="300,40 390,10 375,115" fill="rgba(0,0,0,0.065)" />
      <polygon points="20,90 85,55 60,130" fill="rgba(0,0,0,0.05)" />
      <polygon points="295,210 345,180 335,250" fill="rgba(255,255,255,0.07)" />
      <circle cx="385" cy="415" r="78" fill="rgba(0,0,0,0.06)" />
      <circle cx="15" cy="470" r="64" fill="rgba(255,255,255,0.055)" />
      <polygon points="75,440 135,470 95,520" fill="rgba(0,0,0,0.055)" />
      <circle cx="240" cy="545" r="18" fill="rgba(0,0,0,0.05)" />
      <circle cx="170" cy="145" r="8" fill="rgba(255,255,255,0.09)" />
    </svg>
  );
}

export function AuthSplitShell({
  panelSide,
  panelTitle,
  panelDescription,
  panelCtaLabel,
  panelCtaHref,
  children,
}: AuthSplitShellProps) {
  const isLeft = panelSide === 'left';

  return (
    <div className="w-full max-w-[960px] overflow-hidden rounded-[20px] bg-white shadow-[0_16px_48px_rgba(15,23,42,0.08)] md:grid md:min-h-[580px] md:grid-cols-12">
      {/* Accent CTA Panel */}
      <div
        className={`relative flex flex-col items-center justify-center overflow-hidden bg-[#12b875] px-8 py-12 text-center text-white md:col-span-5 md:px-10 ${
          isLeft ? 'order-2 md:order-1' : 'order-2 md:order-2'
        }`}
      >
        <PanelBackdropShapes />
        <div className="relative z-10 flex max-w-[260px] flex-col items-center">
          <h2 className="text-[28px] font-bold leading-tight tracking-tight text-white">
            {panelTitle}
          </h2>
          <div className="mt-4 h-[3px] w-10 rounded-full bg-white/90" />
          <p className="mt-5 text-[13.5px] leading-relaxed text-white/90">
            {panelDescription}
          </p>
          <Link
            href={panelCtaHref}
            className="mt-8 inline-flex h-11 min-w-[164px] items-center justify-center rounded-full border-[1.5px] border-white px-8 text-[13px] font-semibold tracking-wide text-white transition-colors duration-150 hover:bg-white hover:text-[#0d8f5b] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white focus-visible:ring-offset-2 focus-visible:ring-offset-[#12b875]"
          >
            {panelCtaLabel}
          </Link>
        </div>
      </div>

      {/* Form Panel */}
      <div
        className={`relative flex flex-col justify-between bg-white px-6 py-8 sm:px-10 sm:py-10 md:col-span-7 md:px-12 ${
          isLeft ? 'order-1 md:order-2' : 'order-1 md:order-1'
        }`}
      >
        {/* Top Brand Mark */}
        <div className="flex items-center justify-start">
          <Link
            href="/"
            className="inline-flex items-center rounded-lg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0d6e6e] focus-visible:ring-offset-2"
          >
            <BrandLogo size="sm" />
          </Link>
        </div>

        {/* Centered Form Content */}
        <div className="mx-auto my-8 w-full max-w-[360px] flex-1 flex flex-col justify-center">
          {children}
        </div>

        {/* Bottom Legal Footer spacer (children can render links here via AuthLegalFooter) */}
        <div className="min-h-[20px]" />
      </div>
    </div>
  );
}

interface AuthFloatingInputProps {
  id: string;
  name: string;
  type?: string;
  label: string;
  value: string;
  onChange: (value: string) => void;
  autoComplete?: string;
  required?: boolean;
  allowTogglePassword?: boolean;
}

export function AuthFloatingInput({
  id,
  name,
  type = 'text',
  label,
  value,
  onChange,
  autoComplete,
  required,
  allowTogglePassword,
}: AuthFloatingInputProps) {
  const [focused, setFocused] = useState(false);
  const [showPassword, setShowPassword] = useState(false);

  const isFloated = focused || value.length > 0;
  const resolvedType = allowTogglePassword && showPassword ? 'text' : type;

  return (
    <div className="relative">
      <input
        id={id}
        name={name}
        type={resolvedType}
        autoComplete={autoComplete}
        required={required}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        onFocus={() => setFocused(true)}
        onBlur={() => setFocused(false)}
        placeholder=" "
        className={`peer h-12 w-full rounded-[4px] border bg-white px-4 text-sm text-slate-900 transition-colors duration-150 outline-none ${
          allowTogglePassword ? 'pr-11' : 'pr-4'
        } ${
          focused
            ? 'border-[#12b875] ring-1 ring-[#12b875]/20'
            : 'border-slate-200 hover:border-slate-300'
        }`}
      />
      <label
        htmlFor={id}
        className={`pointer-events-none absolute left-3 origin-left px-1 transition-all duration-150 ${
          isFloated
            ? '-top-2 bg-white text-[11px] font-medium ' +
              (focused ? 'text-[#0e935d]' : 'text-slate-500')
            : 'top-3.5 text-[13px] font-normal text-slate-400'
        }`}
      >
        {label}
      </label>
      {allowTogglePassword && (
        <button
          type="button"
          onClick={() => setShowPassword((prev) => !prev)}
          aria-label={showPassword ? 'Hide password' : 'Show password'}
          className="absolute right-3 top-3 flex h-6 w-6 items-center justify-center rounded text-slate-400 transition-colors hover:text-slate-600 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#12b875]"
        >
          {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
        </button>
      )}
    </div>
  );
}

type LegalTopic = 'privacy' | 'terms' | null;

export function AuthLegalModal({
  topic,
  onClose,
}: {
  topic: LegalTopic;
  onClose: () => void;
}) {
  if (!topic) return null;

  const isPrivacy = topic === 'privacy';

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4 backdrop-blur-[2px]"
      role="dialog"
      aria-modal="true"
      aria-labelledby="auth-legal-title"
      onClick={onClose}
    >
      <div
        className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-6 shadow-xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-start justify-between gap-4">
          <div>
            <h3 id="auth-legal-title" className="text-base font-bold text-slate-900">
              {isPrivacy ? 'Privacy Policy' : 'Terms & Conditions'}
            </h3>
            <p className="mt-1 text-xs text-slate-500">LexGOV AI Workspace Notice</p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close"
            className="rounded-lg p-1.5 text-slate-400 transition-colors hover:bg-slate-100 hover:text-slate-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#12b875]"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="mt-4 space-y-3 text-[13px] leading-relaxed text-slate-600">
          {isPrivacy ? (
            <>
              <p>
                Uploaded SOP documents and workspace metadata are stored solely for regulatory
                benchmarking, gap analysis, and report generation within your organization workspace.
              </p>
              <p>
                Document excerpts sent to configured AI providers are used only to generate
                compliance insights and vector embeddings. Session tokens are stored in browser
                cookies for authentication.
              </p>
            </>
          ) : (
            <>
              <p>
                LexGOV AI generates automated compliance comparisons and policy draft suggestions
                for Bangladeshi regulations including NBR VAT &amp; Supplementary Duty provisions.
              </p>
              <p>
                All findings, redlines, and checklists must be reviewed and approved by qualified
                legal or tax compliance counsel before operational adoption.
              </p>
            </>
          )}
        </div>

        <div className="mt-6 flex justify-end">
          <button
            type="button"
            onClick={onClose}
            className="inline-flex h-10 items-center justify-center rounded-full bg-[#12b875] px-6 text-xs font-semibold text-white transition-colors hover:bg-[#0ea366] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#12b875] focus-visible:ring-offset-2"
          >
            Got it
          </button>
        </div>
      </div>
    </div>
  );
}
