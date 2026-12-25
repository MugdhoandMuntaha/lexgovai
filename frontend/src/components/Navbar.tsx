'use client';

import React, { useState, useSyncExternalStore } from 'react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import {
  User,
  LogOut,
  Menu,
  X,
  Bell,
  Settings,
  Lock,
} from 'lucide-react';
import { BrandLogo } from './BrandLogo';
import { useAuth } from '@/context/AuthContext';
import { PlanBadge } from './PlanBadge';
import { AppsMenu } from './AppsMenu';
import { primaryNavItems, navItems } from '@/lib/navItems';
import {
  subscribeNotifications,
  getUnreadSnapshot,
  getUnreadServerSnapshot,
} from '@/lib/notificationStore';

export const Navbar = () => {
  const pathname = usePathname();
  const [open, setOpen] = useState(false);
  const { user, subscription, logout, isLoading, hasCapability, openUpgradeModal } = useAuth();
  const unreadCount = useSyncExternalStore(
    subscribeNotifications,
    getUnreadSnapshot,
    getUnreadServerSnapshot
  );

  // Filter mobile items for platform admin visibility
  const mobileNavItems = navItems.filter((item) => {
    if (item.adminOnly && !user?.is_platform_admin) {
      return false;
    }
    return true;
  });

  return (
    <header className="sticky top-0 z-50 px-4 sm:px-6 lg:px-8 pt-4 pb-2 pointer-events-none">
      <div className="pointer-events-auto max-w-7xl mx-auto h-14 sm:h-[62px] rounded-full bg-white/95 backdrop-blur-md shadow-[0_8px_32px_rgba(13,110,110,0.06)] border border-white px-4 sm:px-6 flex items-center justify-between gap-4">
        {/* Clean Minimal Brand Mark */}
        <Link
          href="/"
          className="inline-flex items-center shrink-0 rounded-lg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0d6e6e] focus-visible:ring-offset-2"
        >
          <BrandLogo size="md" />
        </Link>

        {/* Centered Editorial Primary Navigation */}
        <nav
          aria-label="Primary navigation"
          className="hidden md:flex items-center gap-2 lg:gap-5"
        >
          {primaryNavItems.map((link) => {
            const isActive =
              link.href === '/'
                ? pathname === '/'
                : pathname === link.href || pathname.startsWith(`${link.href}/`);
            return (
              <Link
                key={link.href}
                href={link.href}
                className={`relative px-2 py-2 rounded-full text-[13px] transition-colors inline-flex items-center gap-1.5 whitespace-nowrap focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0d6e6e] ${
                  isActive
                    ? 'font-semibold text-[#0d6e6e]'
                    : 'font-medium text-slate-600 hover:text-slate-900'
                }`}
              >
                {isActive && (
                  <span
                    aria-hidden="true"
                    className="h-1.5 w-1.5 rounded-full bg-[#0d6e6e] shrink-0"
                  />
                )}
                <span>{link.label}</span>
              </Link>
            );
          })}
        </nav>

        {/* Right Utility Cluster (quiet icons + crisp white elevated pill button) */}
        <div className="hidden sm:flex items-center gap-1.5 shrink-0">
          <AppsMenu unreadCount={unreadCount} />

          {!isLoading && user ? (
            <>
              <Link
                href="/notifications"
                title="Notifications"
                aria-label={`Notifications ${unreadCount > 0 ? `(${unreadCount} unread)` : ''}`}
                className={`relative flex h-9 w-9 items-center justify-center rounded-full transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0d6e6e] ${
                  pathname === '/notifications'
                    ? 'bg-[#e8f5f4] text-[#0d6e6e]'
                    : 'text-slate-500 hover:bg-slate-100 hover:text-slate-900'
                }`}
              >
                <Bell className="h-4 w-4" />
                {unreadCount > 0 && (
                  <span className="absolute top-1 right-1 flex h-3.5 min-w-3.5 items-center justify-center rounded-full bg-rose-500 px-0.5 text-[9px] font-bold text-white ring-2 ring-white">
                    {unreadCount > 9 ? '9+' : unreadCount}
                  </span>
                )}
              </Link>

              <Link
                href="/upload"
                className="ml-1 hidden lg:inline-flex h-10 items-center justify-center rounded-full bg-white border border-slate-200/80 shadow-[0_2px_10px_rgba(15,23,42,0.06)] hover:bg-[#f6fbfa] hover:border-[#b7d6d4] px-5 text-[13px] font-semibold text-slate-900 transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0d6e6e]"
              >
                Run Audit
              </Link>
            </>
          ) : !isLoading ? (
            <div className="flex items-center gap-2">
              <Link
                href="/login"
                className="px-3.5 py-2 rounded-full text-[13px] font-medium text-slate-600 hover:text-slate-900 transition-colors"
              >
                Sign In
              </Link>
              <Link
                href="/signup"
                className="inline-flex h-10 items-center rounded-full bg-white border border-slate-200/80 shadow-[0_2px_10px_rgba(15,23,42,0.06)] hover:bg-[#f6fbfa] px-5 text-[13px] font-semibold text-slate-900 transition-all"
              >
                Get Started
              </Link>
            </div>
          ) : null}
        </div>

        {/* Mobile menu toggle */}
        <button
          type="button"
          onClick={() => setOpen((prev) => !prev)}
          aria-label="Toggle navigation"
          className="md:hidden flex h-9 w-9 items-center justify-center rounded-full text-slate-700 hover:bg-slate-100 transition-colors"
        >
          {open ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
        </button>
      </div>

      {/* Mobile floating drawer (single source of truth via navItems) */}
      {open && (
        <nav className="pointer-events-auto md:hidden mt-2 max-w-7xl mx-auto rounded-2xl border border-[#d7e8e6] bg-white/98 backdrop-blur-md shadow-[0_16px_40px_rgba(15,23,42,0.12)] px-4 py-3 space-y-1 max-h-[calc(100vh-5.5rem)] overflow-y-auto">
          {mobileNavItems.map((link) => {
            const Icon = link.icon;
            const isActive = pathname === link.href;
            const isGated = Boolean(link.capability && !hasCapability(link.capability));

            if (isGated) {
              return (
                <button
                  key={link.href}
                  type="button"
                  onClick={() => {
                    setOpen(false);
                    openUpgradeModal(link.label, 'starter');
                  }}
                  className="w-full px-3 py-2.5 rounded-xl text-xs font-medium flex items-center justify-between text-slate-500 hover:bg-slate-50 transition-colors"
                >
                  <div className="flex items-center gap-2.5">
                    <Icon className="w-4 h-4 text-slate-400" />
                    <span>{link.label}</span>
                  </div>
                  <Lock className="w-3.5 h-3.5 text-amber-500" />
                </button>
              );
            }

            return (
              <Link
                key={link.href}
                href={link.href}
                onClick={() => setOpen(false)}
                className={`px-3 py-2.5 rounded-xl text-xs flex items-center justify-between transition-colors ${
                  isActive
                    ? 'bg-[#e8f5f4] text-[#0d6e6e] font-semibold'
                    : 'text-slate-600 hover:bg-slate-50 font-medium'
                }`}
              >
                <div className="flex items-center gap-2.5">
                  <Icon className={`w-4 h-4 ${isActive ? 'text-[#0d6e6e]' : 'text-slate-400'}`} />
                  <span>{link.label}</span>
                </div>
                {link.href === '/notifications' && unreadCount > 0 && (
                  <span className="px-1.5 py-0.5 rounded-full bg-rose-500 text-white text-[10px] font-bold">
                    {unreadCount}
                  </span>
                )}
              </Link>
            );
          })}

          <div className="pt-3 mt-2 border-t border-slate-100">
            {user ? (
              <div className="space-y-2">
                <div className="flex items-center justify-between px-3 py-1 text-xs">
                  <span className="text-slate-500 truncate pr-2">{user.email}</span>
                  <PlanBadge planId={subscription?.plan_id} size="sm" />
                </div>
                <Link
                  href="/notifications"
                  onClick={() => setOpen(false)}
                  className="w-full px-4 py-2.5 rounded-xl bg-slate-50 text-slate-800 text-xs font-semibold flex items-center justify-between"
                >
                  <div className="flex items-center gap-2">
                    <Bell className="w-4 h-4 text-slate-500" />
                    <span>Notifications</span>
                  </div>
                  {unreadCount > 0 && (
                    <span className="px-2 py-0.5 rounded-full bg-rose-500 text-white text-[10px] font-bold">
                      {unreadCount}
                    </span>
                  )}
                </Link>
                {user.is_platform_admin && (
                  <Link
                    href="/admin"
                    onClick={() => setOpen(false)}
                    className="w-full px-4 py-2.5 rounded-xl bg-[#e8f5f4] text-[#0d6e6e] border border-[#c7dfdd] text-xs font-semibold flex items-center gap-2"
                  >
                    <Settings className="w-4 h-4" />
                    <span>Admin Console</span>
                  </Link>
                )}
                <Link
                  href="/account"
                  onClick={() => setOpen(false)}
                  className="w-full px-4 py-2.5 rounded-xl bg-slate-100 text-slate-900 text-xs font-semibold flex items-center justify-center gap-1.5"
                >
                  <User className="w-4 h-4" />
                  <span>Account &amp; Usage</span>
                </Link>
                <button
                  type="button"
                  onClick={() => {
                    setOpen(false);
                    logout();
                  }}
                  className="w-full px-4 py-2.5 rounded-xl border border-rose-200 text-rose-600 text-xs font-semibold flex items-center justify-center gap-1.5"
                >
                  <LogOut className="w-4 h-4" />
                  <span>Sign Out</span>
                </button>
              </div>
            ) : (
              <div className="grid grid-cols-2 gap-2">
                <Link
                  href="/login"
                  onClick={() => setOpen(false)}
                  className="px-4 py-2.5 rounded-full border border-slate-200 text-slate-700 text-xs font-semibold text-center"
                >
                  Sign In
                </Link>
                <Link
                  href="/signup"
                  onClick={() => setOpen(false)}
                  className="px-4 py-2.5 rounded-full bg-[#0d6e6e] text-white text-xs font-semibold text-center"
                >
                  Get Started
                </Link>
              </div>
            )}
          </div>
        </nav>
      )}
    </header>
  );
};
