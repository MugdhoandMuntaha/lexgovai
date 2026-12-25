import React from 'react';

interface BrandMarkProps {
  size?: number;
  className?: string;
}

/** Crisp LexGOV AI brand mark: white balanced scales of justice inside a deep-teal (#0d6e6e) tile. */
export function BrandMark({ size = 32, className = '' }: BrandMarkProps) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 64 64"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-hidden="true"
      className={`shrink-0 ${className}`}
    >
      <rect width="64" height="64" rx="14" fill="#0d6e6e" />
      <g
        stroke="#FFFFFF"
        strokeWidth="3.6"
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        <path d="M32 16v30" />
        <path d="M23 46h18" />
        <path d="M18 23h4l10-3 10 3h4" />
        <path d="M21 23l-6 13a6 6 0 0 0 12 0l-6-13Z" />
        <path d="M43 23l-6 13a6 6 0 0 0 12 0l-6-13Z" />
      </g>
    </svg>
  );
}

interface BrandLogoProps {
  size?: 'sm' | 'md' | 'lg';
  showText?: boolean;
  className?: string;
}

const SIZE_MAP = {
  sm: { mark: 28, text: 'text-[14px]' },
  md: { mark: 32, text: 'text-[16px]' },
  lg: { mark: 40, text: 'text-[18px]' },
};

export function BrandLogo({ size = 'md', showText = true, className = '' }: BrandLogoProps) {
  const cfg = SIZE_MAP[size];
  return (
    <span className={`inline-flex items-center gap-2.5 shrink-0 ${className}`}>
      <BrandMark size={cfg.mark} />
      {showText && (
        <span className={`${cfg.text} font-bold tracking-tight text-slate-900 select-none`}>
          LexGOV<span className="text-[#0d6e6e]">AI</span>
        </span>
      )}
    </span>
  );
}
