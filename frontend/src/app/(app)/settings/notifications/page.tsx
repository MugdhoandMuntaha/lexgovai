import React from 'react';
import { EmailHistoryItem, EmailNotificationStatus, WorkspaceEmailRecipient } from '@/lib/api';
import { getServerApiBase, getAuthHeaders } from '@/lib/serverApi';
import { NotificationsSettingsClient } from './NotificationsSettingsClient';

export const dynamic = 'force-dynamic';
export const revalidate = 0;

export default async function NotificationsSettingsPage() {
  const apiBase = getServerApiBase();
  const authHeaders = await getAuthHeaders();

  let initialPreferences: Record<string, Record<string, boolean>> = {};
  let catalog: string[] = [];
  let channelsData: React.ComponentProps<typeof NotificationsSettingsClient>['initialChannels'] = null;
  let emailStatus: EmailNotificationStatus | null = null;
  let emailHistory: EmailHistoryItem[] = [];
  let recipients: WorkspaceEmailRecipient[] = [];

  try {
    const [prefsRes, channelsRes, emailStatusRes, emailHistoryRes, recipientsRes] = await Promise.all([
      fetch(`${apiBase}/alerts/preferences`, { headers: authHeaders, cache: 'no-store' }),
      fetch(`${apiBase}/alerts/channels`, { headers: authHeaders, cache: 'no-store' }),
      fetch(`${apiBase}/alerts/email/status`, { headers: authHeaders, cache: 'no-store' }),
      fetch(`${apiBase}/alerts/email/history?limit=25`, { headers: authHeaders, cache: 'no-store' }),
      fetch(`${apiBase}/alerts/recipients`, { headers: authHeaders, cache: 'no-store' }),
    ]);

    if (prefsRes.ok) {
      const pData = await prefsRes.json();
      initialPreferences = pData.preferences || {};
      catalog = pData.catalog || [];
    }

    if (channelsRes.ok) {
      channelsData = await channelsRes.json();
    }

    if (emailStatusRes.ok) {
      emailStatus = await emailStatusRes.json();
    }

    if (emailHistoryRes.ok) {
      const hData = await emailHistoryRes.json();
      emailHistory = hData.history || [];
    }

    if (recipientsRes.ok) {
      const rData = await recipientsRes.json();
      recipients = rData.recipients || [];
    }
  } catch (err) {
    console.error('Failed to load notification settings on server:', err);
  }

  return (
    <NotificationsSettingsClient
      initialPreferences={initialPreferences}
      catalog={catalog}
      initialChannels={channelsData}
      initialEmailStatus={emailStatus}
      initialEmailHistory={emailHistory}
      initialRecipients={recipients}
    />
  );
}
