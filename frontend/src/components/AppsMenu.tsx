'use client';

import React, { useRef, useState } from 'react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { LayoutGrid, Lock, X, User, Settings, LogOut } from 'lucide-react';
import { useAuth } from '@/context/AuthContext';
import { PlanBadge } from './PlanBadge';
import { navItems, type NavItem } from '@/lib/navItems';

interface AppsMenuProps {
  unreadCount?: number;
}

const ALERT_HUB_HREFS = new Set([
  '/alerts',
  '/notifications',
  '/settings/notifications',
  '/settings/alert-routing',
]);

const GROUPS: { title: string; hrefs: string[] }[] = [
  {
    title: 'Core Workspace',
    hrefs: ['/', '/upload', '/regulations', '/analysis', '/assistant'],
  },
  {
    title: 'Intelligence & Monitoring',
    hrefs: ['/laws', '/monitoring', '/news'],
  },
  {
    title: 'Alerts & Notifications',
    hrefs: ['/alerts'],
  },
  {
    title: 'Workspace & Support',
    hrefs: ['/team', '/settings/api-keys', '/pricing', '/support', '/account'],
  },
];

export function AppsMenu({ unreadCount = 0 }: AppsMenuProps) {
  const pathname = usePathname();
  const dialogRef = useRef<HTMLDialogElement>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const [isOpen, setIsOpen] = useState(false);

  const { user, subscription, logout, hasCapability, openUpgradeModal } = useAuth();

  const handleOpen = () => {
    if (dialogRef.current && !dialogRef.current.open) {
      dialogRef.current.showModal();
      setIsOpen(true);
    }
  };

  const handleClose = () => {
    if (dialogRef.current && dialogRef.current.open) {
      dialogRef.current.close();
    }
  };

  const onDialogClose = () => {
    setIsOpen(false);
    triggerRef.current?.focus();
  };

  const visibleItems = navItems.filter((item) => {
    if (item.adminOnly && !user?.is_platform_admin) {
      return false;
    }
    return true;
  });

  const itemByHref = new Map<string, NavItem>(visibleItems.map((item) => [item.href, item]));
  const assignedHrefs = new Set<string>();

  const groupedSections = GROUPS.map((group) => {
    const items = group.hrefs
      .map((href) => itemByHref.get(href))
      .filter((item): item is NavItem => Boolean(item));
    items.forEach((item) => assignedHrefs.add(item.href));
    return { title: group.title, items };
  }).filter((section) => section.items.length > 0);

  const extraItems = visibleItems.filter(
    (item) => !assignedHrefs.has(item.href) && !ALERT_HUB_HREFS.has(item.href) && !item.adminOnly,
  );
  if (extraItems.length > 0) {
    groupedSections.push({ title: 'More Modules', items: extraItems });
  }

  const userInitial = (user?.email?.[0] || 'U').toUpperCase();

  return (
    <div className="relative inline-block">
      <button
        ref={triggerRef}
        type="button"
        onClick={handleOpen}
        aria-label="All features"
        aria-haspopup="dialog"
        aria-expanded={isOpen}
        title="Platform Modules"
        className={`group flex h-9 items-center gap-1.5 rounded-full border px-3 text-xs font-semibold transition-all duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0d6e6e] ${
          isOpen
            ? 'border-[#0d6e6e] bg-[#0d6e6e] text-white shadow-sm'
            : 'border-slate-200/90 bg-white text-slate-700 shadow-2xs hover:border-[#b7d6d4] hover:bg-[#f4fafa] hover:text-[#0d6e6e]'
        }`}
      >
        <LayoutGrid
          className={`h-3.5 w-3.5 transition-transform duration-150 ${
            isOpen ? 'text-white' : 'text-slate-500 group-hover:text-[#0d6e6e]'
          }`}
        />
        <span className="hidden sm:inline">Apps</span>
      </button>

      <dialog
        ref={dialogRef}
        onClose={onDialogClose}
        onClick={(e) => {
          if (e.target === dialogRef.current) {
            handleClose();
          }
        }}
        className="backdrop:bg-slate-900/20 backdrop:backdrop-blur-[2px] fixed top-[72px] left-auto right-4 sm:right-6 md:right-10 m-0 p-0 rounded-2xl bg-white border border-[#dce9e7] shadow-xl text-slate-900 focus:outline-none z-50 w-[440px] max-w-[calc(100vw-2rem)] overflow-hidden"
      >
        <div className="flex flex-col max-h-[calc(100vh-6rem)]">
          {/* Header */}
          <div className="flex items-center justify-between px-5 py-4 border-b border-slate-100">
            <div>
              <h3 className="text-[14px] font-semibold tracking-tight text-slate-900">
                Platform Modules
              </h3>
              <p className="text-[12px] text-slate-500 mt-0.5">
                Navigate across your LexGOV AI workspace
              </p>
            </div>
            <button
              type="button"
              onClick={handleClose}
              aria-label="Close menu"
              className="flex h-8 w-8 items-center justify-center rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-100 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0d6e6e]"
            >
              <X className="h-4 w-4" />
            </button>
          </div>

          {/* Account Strip */}
          {user && (
            <div className="px-5 py-3 bg-[#f7fbfa] border-b border-slate-100 flex items-center justify-between gap-3">
              <div className="flex items-center gap-2.5 min-w-0">
                <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-[#0d6e6e] text-xs font-semibold text-white">
                  {userInitial}
                </div>
                <div className="min-w-0">
                  <Link
                    href="/account"
                    onClick={handleClose}
                    className="block truncate text-[13px] font-medium text-slate-900 hover:text-[#0d6e6e] transition-colors"
                  >
                    {user.email}
                  </Link>
                  <div className="flex items-center gap-2 mt-0.5">
                    <div onClick={handleClose} className="cursor-pointer shrink-0">
                      <PlanBadge planId={subscription?.plan_id} size="sm" />
                    </div>
                  </div>
                </div>
              </div>

              <div className="flex items-center gap-1.5 shrink-0">
                {user.is_platform_admin && (
                  <Link
                    href="/admin"
                    onClick={handleClose}
                    title="Platform Administration"
                    className={`flex h-8 items-center gap-1.5 rounded-lg border px-2.5 text-[12px] font-medium transition-colors ${
                      pathname.startsWith('/admin')
                        ? 'border-[#0d6e6e] bg-[#0d6e6e] text-white'
                        : 'border-slate-200 bg-white text-slate-700 hover:border-[#b7d6d4] hover:text-[#0d6e6e]'
                    }`}
                  >
                    <Settings className="h-3.5 w-3.5" />
                    <span>Admin</span>
                  </Link>
                )}
                <Link
                  href="/account"
                  onClick={handleClose}
                  title="Account & Usage"
                  aria-label="Account & Usage"
                  className="flex h-8 w-8 items-center justify-center rounded-lg border border-slate-200 bg-white text-slate-600 hover:border-[#b7d6d4] hover:text-[#0d6e6e] transition-colors"
                >
                  <User className="h-3.5 w-3.5" />
                </Link>
                <button
                  type="button"
                  onClick={() => {
                    handleClose();
                    logout();
                  }}
                  title="Sign out"
                  aria-label="Sign out"
                  className="flex h-8 w-8 items-center justify-center rounded-lg border border-slate-200 bg-white text-slate-600 hover:border-rose-200 hover:bg-rose-50 hover:text-rose-600 transition-colors"
                >
                  <LogOut className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>
          )}

          {/* Categorized Module List */}
          <div className="p-4 overflow-y-auto space-y-5">
            {groupedSections.map((section) => (
              <div key={section.title} className="space-y-2">
                <p className="px-2 text-[11px] font-semibold tracking-wider text-slate-400 uppercase">
                  {section.title}
                </p>
                <div className="grid grid-cols-2 gap-1.5">
                  {section.items.map((item) => {
                    const Icon = item.icon;
                    const isAlertHub = item.href === '/alerts';
                    const isActive = isAlertHub
                      ? ALERT_HUB_HREFS.has(pathname)
                      : pathname === item.href;
                    const isGated = Boolean(item.capability && !hasCapability(item.capability));
                    const isNotifications = isAlertHub || item.href === '/notifications';
                    const displayLabel = isAlertHub ? 'Alerts & Email' : item.label;

                    const inner = (
                      <>
                        <span
                          className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-lg transition-colors ${
                            isActive
                              ? 'bg-[#0d6e6e] text-white'
                              : 'bg-slate-100 text-slate-600 group-hover:bg-[#e8f5f4] group-hover:text-[#0d6e6e]'
                          }`}
                        >
                          <Icon className="h-4 w-4" />
                        </span>
                        <span
                          className={`flex-1 truncate text-[13px] ${
                            isActive
                              ? 'font-semibold text-[#0d6e6e]'
                              : 'font-medium text-slate-700 group-hover:text-slate-900'
                          }`}
                        >
                          {displayLabel}
                        </span>
                        {isGated && (
                          <Lock
                            className="h-3.5 w-3.5 shrink-0 text-amber-600"
                            aria-label="Upgrade required"
                          />
                        )}
                        {isNotifications && unreadCount > 0 && (
                          <span className="shrink-0 rounded-full bg-[#0d6e6e] px-1.5 py-0.5 text-[10px] font-semibold text-white tabular-nums">
                            {unreadCount > 9 ? '9+' : unreadCount}
                          </span>
                        )}
                      </>
                    );

                    const rowClass = `group flex h-10 w-full items-center gap-2.5 rounded-xl px-2 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0d6e6e] ${
                      isActive
                        ? 'bg-[#e8f5f4]'
                        : 'hover:bg-slate-50'
                    }`;

                    if (isGated) {
                      return (
                        <button
                          key={item.href}
                          type="button"
                          onClick={() => {
                            handleClose();
                            openUpgradeModal(item.label, 'starter');
                          }}
                          className={rowClass}
                        >
                          {inner}
                        </button>
                      );
                    }

                    return (
                      <Link
                        key={item.href}
                        href={item.href}
                        prefetch={true}
                        onClick={handleClose}
                        className={rowClass}
                      >
                        {inner}
                      </Link>
                    );
                  })}
                </div>
              </div>
            ))}
          </div>
        </div>
      </dialog>
    </div>
  );
}
