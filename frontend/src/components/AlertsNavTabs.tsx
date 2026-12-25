'use client';

import React from 'react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { Bell, Mail, ShieldAlert, Sliders } from 'lucide-react';

const TABS = [
  { href: '/alerts', label: 'Inbox', icon: ShieldAlert },
  { href: '/settings/notifications', label: 'Email & Recipients', icon: Mail },
  { href: '/settings/alert-routing', label: 'Routing Rules', icon: Sliders },
  { href: '/notifications', label: 'Activity Log', icon: Bell },
];

export function AlertsNavTabs() {
  const pathname = usePathname();

  return (
    <nav
      aria-label="Alerts & Notifications sections"
      className="flex flex-wrap items-center gap-1 rounded-2xl border border-[#dce9e7] bg-white p-1.5"
    >
      {TABS.map((tab) => {
        const Icon = tab.icon;
        const active = pathname === tab.href;
        return (
          <Link
            key={tab.href}
            href={tab.href}
            prefetch={true}
            className={`inline-flex h-9 items-center gap-2 rounded-xl px-3.5 text-xs font-semibold transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0d6e6e] ${
              active
                ? 'bg-[#0d6e6e] text-white'
                : 'text-slate-600 hover:bg-slate-50 hover:text-slate-900'
            }`}
          >
            <Icon className="h-3.5 w-3.5" />
            <span>{tab.label}</span>
          </Link>
        );
      })}
    </nav>
  );
}
