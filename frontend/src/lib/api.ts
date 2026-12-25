import {
  ActionPlanResponse,
  ApiKeyItem,
  ApiError,
  AssistantMessageItem,
  AssistantThreadItem,
  AuthResponse,
  ChecklistItem,
  CheckoutResponse,
  CommentItem,
  CompanyProfile,
  CreatedApiKeyResponse,
  DocumentUploadResponse,
  FindingReviewItem,
  FindingReviewsResponse,
  HealthResponse,
  MeResponse,
  MonitoredSourceItem,
  MonitoredSubscriptionItem,
  MonitoringStatusResponse,
  NewsItem,
  NotificationItem,
  PipelineEvent,
  PlanCatalogResponse,
  PlanId,
  QueueStats,
  RegulationChangeResponse,
  RegulationDetailResponse,
  RegulationSourceAdmin,
  RegulationSummary,
  RegulationText,
  RegulationVersionAdmin,
  ForgotPasswordResponse,
  ResetPasswordVerifyResponse,
  PasswordActionResponse,
  StarterAnswers,
  StarterGuideResponse,
  StarterSOPRequest,
  Subscription,
  SupportTicketAdmin,
  SupportTicketItem,
  TeamInviteItem,
  TeamMembersResponse,
  UsageMeter,
} from './types';
import { clearSession } from './session';

const API_BASE =
  typeof window !== 'undefined'
    ? '/api'
    : (process.env.NEXT_PUBLIC_API_URL || (process.env.NODE_ENV === 'production' ? '/api' : 'http://localhost:8000/api'));

/** Returns the API base URL for use in client components that need raw fetch (e.g. SSE streams). */
export function getApiBase(): string {
  return API_BASE;
}

/** Throws an ApiError carrying the backend's structured metadata (401, 403, 429) when available. */
async function request<T>(path: string, init?: RequestInit, fallbackMessage = 'Request failed'): Promise<T> {
  let res: Response;
  const options: RequestInit = {
    ...init,
    credentials: 'include',
  };
  try {
    res = await fetch(`${API_BASE}${path}`, options);
  } catch {
    throw new Error(`Cannot reach the backend at ${API_BASE}. Is the API server running?`);
  }
  if (!res.ok) {
    if (res.status === 401 && typeof window !== 'undefined') {
      const current = window.location.pathname;
      if (!current.startsWith('/login') && !current.startsWith('/signup')) {
        clearSession();
        window.location.href = `/login?next=${encodeURIComponent(current + window.location.search)}`;
      }
    }
    let errorData: Record<string, unknown> | null = null;
    let message = `${fallbackMessage} (HTTP ${res.status})`;
    try {
      errorData = (await res.json()) as Record<string, unknown>;
      if (typeof errorData?.detail === 'string') {
        message = errorData.detail;
      } else if (typeof errorData?.message === 'string') {
        message = errorData.message;
      } else if (errorData && typeof errorData.detail === 'object' && errorData.detail !== null) {
        errorData = errorData.detail as Record<string, unknown>;
        if (typeof errorData?.message === 'string') message = errorData.message;
      }
    } catch {
      // non-JSON response body
    }
    throw new ApiError(res.status, message, errorData || undefined);
  }
  return res.json() as Promise<T>;
}

const json = (body: unknown): RequestInit => ({
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(body),
});

export function getHealth(): Promise<HealthResponse> {
  return request('/health', undefined, 'Health check failed');
}

// ---------------------------------------------------------------------------
// Auth & Workspaces
// ---------------------------------------------------------------------------

export function login(email: string, password: string): Promise<AuthResponse> {
  return request('/auth/login', json({ email, password }), 'Login failed');
}

export function signup(
  email: string,
  password: string,
  fullName?: string,
  companyName?: string,
): Promise<AuthResponse> {
  return request(
    '/auth/signup',
    json({ email, password, full_name: fullName, company_name: companyName }),
    'Signup failed',
  );
}

export function logout(): Promise<{ ok: boolean }> {
  return request('/auth/logout', { method: 'POST' }, 'Logout failed');
}

export function getMe(): Promise<MeResponse> {
  return request('/auth/me', undefined, 'Failed to fetch current user session');
}

export function forgotPassword(email: string): Promise<ForgotPasswordResponse> {
  return request('/auth/forgot-password', json({ email }), 'Failed to request password reset');
}

export function verifyPasswordResetToken(token: string): Promise<ResetPasswordVerifyResponse> {
  return request(`/auth/password-reset/verify?token=${encodeURIComponent(token)}`, undefined, 'Failed to verify reset token');
}

export function resetPassword(token: string, newPassword: string): Promise<PasswordActionResponse> {
  return request('/auth/reset-password', json({ token, new_password: newPassword }), 'Failed to reset password');
}

export function changePassword(currentPassword: string, newPassword: string): Promise<PasswordActionResponse> {
  return request('/auth/change-password', json({ current_password: currentPassword, new_password: newPassword }), 'Failed to update password');
}

// ---------------------------------------------------------------------------
// Plans, Subscriptions & Metering
// ---------------------------------------------------------------------------

export function getPlans(): Promise<PlanCatalogResponse> {
  return request('/plans', undefined, 'Failed to fetch plans catalog');
}

export function getUsage(): Promise<UsageMeter[]> {
  return request('/usage', undefined, 'Failed to fetch usage metrics');
}

export function createCheckout(targetPlanId: PlanId, billingCycle = 'monthly'): Promise<CheckoutResponse> {
  return request(
    '/billing/checkout',
    json({ plan_id: targetPlanId, target_plan_id: targetPlanId, billing_cycle: billingCycle }),
    'Failed to initialize checkout',
  );
}

export function cancelSubscription(): Promise<Subscription> {
  return request('/subscriptions/cancel', { method: 'POST' }, 'Failed to cancel subscription');
}

export function changeSubscription(planId: PlanId): Promise<Subscription> {
  return request('/subscriptions/change', json({ plan_id: planId }), 'Failed to change subscription plan');
}

// ---------------------------------------------------------------------------
// Checklist
// ---------------------------------------------------------------------------

export function getChecklist(): Promise<ChecklistItem[]> {
  return request('/checklist', undefined, 'Failed to load checklist');
}

export function updateChecklistItem(itemId: string, done: boolean): Promise<ChecklistItem> {
  return request(
    `/checklist/${encodeURIComponent(itemId)}`,
    {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ done }),
    },
    'Failed to update checklist item',
  );
}

// ---------------------------------------------------------------------------
// Core Pipeline
// ---------------------------------------------------------------------------

export function listCompanyProfiles(): Promise<CompanyProfile[]> {
  return request('/company-profiles', undefined, 'Failed to load company profiles');
}

export function createCompanyProfile(data: {
  company_name: string;
  industry: string;
  country?: string;
  description?: string;
}): Promise<CompanyProfile> {
  return request('/company-profile', json(data), 'Failed to create company profile');
}

export function uploadDocument(companyProfileId: string, file: File): Promise<DocumentUploadResponse> {
  const formData = new FormData();
  formData.append('company_profile_id', companyProfileId);
  formData.append('file', file);
  return request('/documents/upload', { method: 'POST', body: formData }, 'Failed to upload document');
}

export function uploadSampleDocument(companyProfileId: string): Promise<DocumentUploadResponse> {
  return request('/documents/sample', json({ company_profile_id: companyProfileId }), 'Failed to index sample SOP');
}

export function getRegulationText(): Promise<RegulationText> {
  return request('/regulations/current', undefined, 'Failed to load regulation text');
}

export function getRegulationsList(): Promise<RegulationSummary[]> {
  return request('/regulations', undefined, 'Failed to load regulations catalog');
}

export function getRegulationDetail(regulationId: string): Promise<RegulationDetailResponse> {
  return request(`/regulations/${encodeURIComponent(regulationId)}`, undefined, 'Failed to load regulation details');
}

export function detectSpecificRegulationChange(regulationId: string): Promise<RegulationChangeResponse> {
  return request(
    `/regulations/${encodeURIComponent(regulationId)}/detect-change`,
    { method: 'POST' },
    'Watcher agent failed for regulation'
  );
}

export function getStarterGuide(answers: StarterAnswers): Promise<StarterGuideResponse> {
  return request('/starter-guide', json(answers), 'Failed to generate starter policy guide');
}

export function createStarterSOP(req: StarterSOPRequest): Promise<DocumentUploadResponse> {
  return request('/starter-guide/sop', json(req), 'Failed to generate and index starter SOP');
}

export async function downloadStarterSOPPdf(req: StarterSOPRequest): Promise<void> {
  const res = await fetch(`${API_BASE}/starter-guide/sop/pdf`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(req),
    credentials: 'include',
  });
  if (!res.ok) {
    let msg = 'Failed to generate SOP PDF';
    try {
      const err = (await res.json()) as { detail?: string };
      if (err.detail) msg = err.detail;
    } catch {
      // non-JSON
    }
    throw new Error(msg);
  }
  const blob = await res.blob();
  const url = window.URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  const safeName = (req.company_name || 'Company').trim().replace(/[^a-zA-Z0-9_-]/g, '_');
  a.download = `${safeName}_Standard_Operating_Procedure.pdf`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  window.URL.revokeObjectURL(url);
}

export async function downloadDocumentPdf(documentId: string, filename = 'document.pdf'): Promise<void> {
  const res = await fetch(`${API_BASE}/documents/${encodeURIComponent(documentId)}/pdf`, {
    credentials: 'include',
  });
  if (!res.ok) {
    let msg = 'Failed to download document PDF';
    try {
      const err = (await res.json()) as { detail?: string };
      if (err.detail) msg = err.detail;
    } catch {
      // non-JSON
    }
    throw new Error(msg);
  }
  const blob = await res.blob();
  const url = window.URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename.endsWith('.pdf') ? filename : `${filename}.pdf`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  window.URL.revokeObjectURL(url);
}

export function detectRegulationChange(): Promise<RegulationChangeResponse> {
  return request('/regulations/detect-change', { method: 'POST' }, 'Watcher agent failed');
}

export function runAnalysis(
  companyProfileId: string,
  documentId: string,
  regulationId?: string
): Promise<ActionPlanResponse> {
  const payload: Record<string, unknown> = {
    company_profile_id: companyProfileId,
    document_id: documentId,
  };
  if (regulationId) {
    payload.regulation_id = regulationId;
  }
  return request(
    '/analyze',
    json(payload),
    'Failed to run multi-agent analysis pipeline',
  );
}

/**
 * Runs the pipeline via Server-Sent Events, calling `onEvent` for each real agent progress event.
 * Resolves with the final action plan; rejects on transport or agent errors.
 */
export async function streamAnalysis(
  companyProfileId: string,
  documentId: string,
  onEvent: (event: PipelineEvent) => void,
  regulationId?: string,
): Promise<ActionPlanResponse> {
  let res: Response;
  const payload: Record<string, unknown> = {
    company_profile_id: companyProfileId,
    document_id: documentId,
  };
  if (regulationId) {
    payload.regulation_id = regulationId;
  }
  try {
    res = await fetch(`${API_BASE}/analyze/stream`, {
      ...json(payload),
      credentials: 'include',
      headers: { 'Content-Type': 'application/json', Accept: 'text/event-stream' },
    });
  } catch {
    throw new Error(`Cannot reach the backend at ${API_BASE}. Is the API server running?`);
  }
  if (!res.ok || !res.body) {
    if (res.status === 401 && typeof window !== 'undefined') {
      const current = window.location.pathname;
      if (!current.startsWith('/login') && !current.startsWith('/signup')) {
        clearSession();
        window.location.href = `/login?next=${encodeURIComponent(current + window.location.search)}`;
      }
    }
    let errorData: Record<string, unknown> | null = null;
    let message = 'Failed to start analysis pipeline';
    try {
      errorData = (await res.json()) as Record<string, unknown>;
      if (typeof errorData?.detail === 'string') message = errorData.detail;
    } catch {
      // non-JSON
    }
    throw new ApiError(res.status, message, errorData || undefined);
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    let boundary: number;
    while ((boundary = buffer.indexOf('\n\n')) !== -1) {
      const rawEvent = buffer.slice(0, boundary);
      buffer = buffer.slice(boundary + 2);
      const data = rawEvent
        .split('\n')
        .filter((line) => line.startsWith('data:'))
        .map((line) => line.slice(5).trimStart())
        .join('\n');
      if (!data) continue;

      const event = JSON.parse(data) as PipelineEvent;
      onEvent(event);
      if (event.type === 'completed') return event.plan;
      if (event.type === 'error') {
        throw new Error(event.agent ? `Agent ${event.agent} failed: ${event.message}` : event.message);
      }
    }
  }
  throw new Error('The analysis stream ended unexpectedly.');
}

export function getActionPlan(planId: string): Promise<ActionPlanResponse> {
  return request(`/action-plans/${encodeURIComponent(planId)}`, undefined, 'Failed to fetch action plan');
}

export function getDownloadReportUrl(planId: string): string {
  return `${API_BASE}/action-plans/${encodeURIComponent(planId)}/report`;
}

// ---------------------------------------------------------------------------
// S1: News & Notifications
// ---------------------------------------------------------------------------
export function getNews(params?: { sector?: string; jurisdiction?: string; tag?: string }): Promise<{ items: NewsItem[]; total: number }> {
  const query = new URLSearchParams();
  if (params?.sector) query.set('sector', params.sector);
  if (params?.jurisdiction) query.set('jurisdiction', params.jurisdiction);
  if (params?.tag) query.set('tag', params.tag);
  const qStr = query.toString();
  return request(`/news${qStr ? `?${qStr}` : ''}`, undefined, 'Failed to fetch regulatory news');
}

export function getNotifications(unreadOnly = false): Promise<{ notifications: NotificationItem[]; unread_count: number }> {
  return request(`/notifications?unread_only=${unreadOnly}`, undefined, 'Failed to fetch notifications');
}

export function markNotificationRead(id: string): Promise<{ ok: boolean }> {
  return request(
    `/notifications/${encodeURIComponent(id)}/read`,
    { method: 'PATCH' },
    'Failed to mark notification as read',
  );
}

export function markAllNotificationsRead(): Promise<{ ok: boolean; count: number }> {
  return request('/notifications/mark-all-read', { method: 'POST' }, 'Failed to mark all as read');
}

// ---------------------------------------------------------------------------
// Admin APIs
// ---------------------------------------------------------------------------
export function getAdminQueue(): Promise<QueueStats> {
  return request('/admin/queue', undefined, 'Failed to fetch admin queue');
}

export function getAdminPendingRegulations(): Promise<{ versions: RegulationVersionAdmin[] }> {
  return request('/admin/regulations/pending', undefined, 'Failed to fetch pending regulations');
}

export function publishAdminRegulationVersion(versionId: string): Promise<{ ok: boolean; version: RegulationVersionAdmin }> {
  return request(`/admin/regulations/versions/${encodeURIComponent(versionId)}/publish`, { method: 'POST' }, 'Failed to publish version');
}

export function rejectAdminRegulationVersion(versionId: string): Promise<{ ok: boolean; version: RegulationVersionAdmin }> {
  return request(`/admin/regulations/versions/${encodeURIComponent(versionId)}/reject`, { method: 'POST' }, 'Failed to reject version');
}

export function getAdminSources(): Promise<RegulationSourceAdmin[]> {
  return request('/admin/sources', undefined, 'Failed to fetch sources');
}

export function triggerSourcePoll(sourceId: string): Promise<{ ok: boolean; message: string }> {
  return request(`/admin/sources/${encodeURIComponent(sourceId)}/poll`, { method: 'POST' }, 'Failed to trigger poll');
}

export function createAdminNews(data: { title: string; content: string; sector?: string; jurisdiction?: string; source_url?: string }): Promise<NewsItem> {
  return request('/admin/news', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  }, 'Failed to create news item');
}

export function getAdminTickets(status?: string): Promise<SupportTicketAdmin[]> {
  const q = status ? `?status=${encodeURIComponent(status)}` : '';
  return request(`/admin/support/tickets${q}`, undefined, 'Failed to fetch support tickets');
}

export function updateAdminTicket(id: string, status: string): Promise<SupportTicketAdmin> {
  return request(`/admin/support/tickets/${encodeURIComponent(id)}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ status }),
  }, 'Failed to update support ticket');
}

// ---------------------------------------------------------------------------
// S2: Monitoring & Subscriptions
// ---------------------------------------------------------------------------
export function getMonitoringSources(): Promise<{ sources: MonitoredSourceItem[] }> {
  return request('/monitoring/sources', undefined, 'Failed to fetch monitoring sources');
}

export function getMonitoringSubscriptions(): Promise<{ subscriptions: MonitoredSubscriptionItem[] }> {
  return request('/monitoring/subscriptions', undefined, 'Failed to fetch monitoring subscriptions');
}

export function subscribeMonitor(regulationId: string): Promise<MonitoredSubscriptionItem> {
  return request(
    '/monitoring/subscriptions',
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ regulation_id: regulationId }),
    },
    'Failed to subscribe to source monitoring',
  );
}

export function unsubscribeMonitor(regulationId: string): Promise<{ ok: boolean }> {
  return request(
    `/monitoring/subscriptions/${encodeURIComponent(regulationId)}`,
    { method: 'DELETE' },
    'Failed to unsubscribe from source monitoring',
  );
}

export function triggerSourceCrawl(sourceId: string): Promise<{ ok: boolean; message: string }> {
  return request(
    `/monitoring/sources/${encodeURIComponent(sourceId)}/crawl`,
    { method: 'POST' },
    'Failed to trigger source crawl',
  );
}

export function getMonitoringStatus(): Promise<MonitoringStatusResponse> {
  return request('/monitoring/status', undefined, 'Failed to fetch monitoring status');
}

export function getMonitoringIntelligence(): Promise<{
  company_context: {
    company_name?: string | null;
    industry?: string | null;
    country: string;
    uploaded_sops_count: number;
  };
  items: Record<string, unknown>[];
}> {
  return request('/monitoring/intelligence', undefined, 'Failed to fetch regulatory intelligence');
}

export function getMonitoringIntelligenceDetail(sourceId: string): Promise<Record<string, unknown>> {
  return request(
    `/monitoring/intelligence/${encodeURIComponent(sourceId)}`,
    undefined,
    'Failed to fetch regulatory item dossier',
  );
}

export function submitMonitoringReview(
  sourceId: string,
  action: string,
  note: string,
): Promise<{ ok: boolean; review_event: Record<string, unknown> }> {
  return request(
    `/monitoring/intelligence/${encodeURIComponent(sourceId)}/review`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ action, note }),
    },
    'Failed to submit review decision',
  );
}

// ---------------------------------------------------------------------------
// S4: AI Compliance Assistant
// ---------------------------------------------------------------------------
export function getAssistantThreads(): Promise<{ threads: AssistantThreadItem[] }> {
  return request('/assistant/threads', undefined, 'Failed to fetch assistant threads');
}

export function getAssistantThreadMessages(threadId: string): Promise<{ messages: AssistantMessageItem[] }> {
  return request(`/assistant/threads/${encodeURIComponent(threadId)}/messages`, undefined, 'Failed to fetch thread messages');
}

export function deleteAssistantThread(threadId: string): Promise<{ ok: boolean }> {
  return request(`/assistant/threads/${encodeURIComponent(threadId)}`, { method: 'DELETE' }, 'Failed to delete thread');
}

// ---------------------------------------------------------------------------
// S5: Team Collaboration & Reviews
// ---------------------------------------------------------------------------
export function getTeamMembers(): Promise<TeamMembersResponse> {
  return request('/team/members', undefined, 'Failed to fetch team members');
}

export function updateTeamMemberRole(userId: string, role: string): Promise<{ success: boolean }> {
  return request(
    `/team/members/${encodeURIComponent(userId)}`,
    {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ role }),
    },
    'Failed to update member role',
  );
}

export function removeTeamMember(userId: string): Promise<{ success: boolean }> {
  return request(
    `/team/members/${encodeURIComponent(userId)}`,
    { method: 'DELETE' },
    'Failed to remove team member',
  );
}

export function getTeamInvites(): Promise<TeamInviteItem[]> {
  return request('/team/invites', undefined, 'Failed to fetch active invites');
}

export function createTeamInvite(
  email: string,
  role: string,
): Promise<{ id: string; email: string; role: string; token: string; expires_at: string }> {
  return request(
    '/team/invites',
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, role }),
    },
    'Failed to send team invitation',
  );
}

export function revokeTeamInvite(inviteId: string): Promise<{ success: boolean }> {
  return request(
    `/team/invites/${encodeURIComponent(inviteId)}`,
    { method: 'DELETE' },
    'Failed to revoke invitation',
  );
}

export function acceptTeamInvite(token: string): Promise<{ status: string; workspace_id: string; role: string }> {
  return request(
    '/team/invites/accept',
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ token }),
    },
    'Failed to accept invitation',
  );
}

export function getFindingReviews(planId: string): Promise<FindingReviewsResponse> {
  return request(`/finding-reviews?plan_id=${encodeURIComponent(planId)}`, undefined, 'Failed to fetch finding reviews');
}

export function submitFindingReview(
  planId: string,
  findingId: string,
  status: 'approved' | 'rejected' | 'edited',
  note?: string,
  editedCitation?: string,
): Promise<{ review: FindingReviewItem; adjusted_impact_score: number }> {
  return request(
    '/finding-reviews',
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        plan_id: planId,
        finding_id: findingId,
        status,
        note,
        edited_citation: editedCitation,
      }),
    },
    'Failed to submit finding review',
  );
}

export function getComments(resourceType: 'finding' | 'checklist_item', resourceId: string): Promise<CommentItem[]> {
  return request(
    `/comments?resource_type=${encodeURIComponent(resourceType)}&resource_id=${encodeURIComponent(resourceId)}`,
    undefined,
    'Failed to fetch comments',
  );
}

export function createComment(
  resourceType: 'finding' | 'checklist_item',
  resourceId: string,
  content: string,
): Promise<CommentItem> {
  return request(
    '/comments',
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        resource_type: resourceType,
        resource_id: resourceId,
        content,
      }),
    },
    'Failed to post comment',
  );
}

// ---------------------------------------------------------------------------
// S6: API Integrations
// ---------------------------------------------------------------------------
export function getSettingsApiKeys(): Promise<ApiKeyItem[]> {
  return request('/settings/api-keys', undefined, 'Failed to fetch API keys');
}

export function createSettingsApiKey(name: string, scopes: string[]): Promise<CreatedApiKeyResponse> {
  return request(
    '/settings/api-keys',
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name, scopes }),
    },
    'Failed to generate API key',
  );
}

export function revokeSettingsApiKey(keyId: string): Promise<{ success: boolean }> {
  return request(
    `/settings/api-keys/${encodeURIComponent(keyId)}`,
    { method: 'DELETE' },
    'Failed to revoke API key',
  );
}

// ---------------------------------------------------------------------------
// S7: Customer Support Ticketing
// ---------------------------------------------------------------------------
export function getSupportTickets(): Promise<SupportTicketItem[]> {
  return request('/support/tickets', undefined, 'Failed to fetch support tickets');
}

export function createSupportTicket(
  subject: string,
  message: string,
): Promise<{ ticket: SupportTicketItem; priority: string; sla: string }> {
  return request(
    '/support/tickets',
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ subject, message }),
    },
    'Failed to create support ticket',
  );
}

// ---------------------------------------------------------------------------
// Bangladesh Legal Library
// ---------------------------------------------------------------------------

export function getLaws(params?: {
  q?: string;
  law_type?: string;
  domain_tag?: string;
  status?: string;
  year?: number;
  page?: number;
  per_page?: number;
}): Promise<{ laws: import('./types').LawItem[]; total: number }> {
  const query = new URLSearchParams();
  if (params?.q) query.set('q', params.q);
  if (params?.law_type) query.set('law_type', params.law_type);
  if (params?.domain_tag) query.set('domain_tag', params.domain_tag);
  if (params?.status) query.set('status', params.status);
  if (params?.year) query.set('year', params.year.toString());
  if (params?.page) query.set('page', params.page.toString());
  if (params?.per_page) query.set('per_page', params.per_page.toString());
  const qs = query.toString();
  return request(`/laws${qs ? `?${qs}` : ''}`, undefined, 'Failed to fetch laws');
}

export function getLawCoverage(): Promise<import('./types').LawCoverageResponse> {
  return request('/laws/coverage', undefined, 'Failed to fetch legal library coverage');
}

export function searchLaws(q: string, limit = 10): Promise<{ hits: import('./types').LawSearchHit[]; total: number }> {
  const query = new URLSearchParams({ q, limit: limit.toString() });
  return request(`/laws/search?${query.toString()}`, undefined, 'Failed to search laws');
}

export function getRecommendedLaws(): Promise<{
  recommended: Array<{ law: import('./types').LawItem; reason: string }>;
}> {
  return request('/laws/recommended', undefined, 'Failed to fetch recommended laws');
}

export function getLawWatchlist(): Promise<{ watchlist: import('./types').LawItem[] }> {
  return request('/laws/watchlist', undefined, 'Failed to fetch law watchlist');
}

export function getLawDetail(lawId: string): Promise<import('./types').LawDetailResponse> {
  return request(`/laws/${encodeURIComponent(lawId)}`, undefined, 'Failed to fetch law details');
}

export function getLawSections(
  lawId: string,
  versionId?: string,
): Promise<{ sections: import('./types').LawSectionItem[] }> {
  const qs = versionId ? `?version_id=${encodeURIComponent(versionId)}` : '';
  return request(`/laws/${encodeURIComponent(lawId)}/sections${qs}`, undefined, 'Failed to fetch law sections');
}

export function getLawSection(
  lawId: string,
  sectionId: string,
): Promise<import('./types').LawSectionItem> {
  return request(
    `/laws/${encodeURIComponent(lawId)}/sections/${encodeURIComponent(sectionId)}`,
    undefined,
    'Failed to fetch law section',
  );
}

export function getLawVersions(
  lawId: string,
): Promise<{ versions: import('./types').LawVersionItem[] }> {
  return request(`/laws/${encodeURIComponent(lawId)}/versions`, undefined, 'Failed to fetch law versions');
}

export function getLawDiff(
  lawId: string,
  fromVersionId: string,
  toVersionId: string,
): Promise<{
  law_id: string;
  from_version_id: string;
  to_version_id: string;
  diffs: Array<{
    number_label: string;
    heading?: string | null;
    change_type: 'added' | 'removed' | 'modified' | 'unchanged';
    old_text?: string | null;
    new_text?: string | null;
  }>;
}> {
  const qs = new URLSearchParams({
    from_version_id: fromVersionId,
    to_version_id: toVersionId,
  }).toString();
  return request(`/laws/${encodeURIComponent(lawId)}/diff?${qs}`, undefined, 'Failed to compute law diff');
}

export function watchLaw(lawId: string): Promise<{ ok: boolean; is_watched: boolean }> {
  return request(
    `/laws/${encodeURIComponent(lawId)}/watch`,
    { method: 'POST' },
    'Failed to add law to watchlist',
  );
}

export function unwatchLaw(lawId: string): Promise<{ ok: boolean; is_watched: boolean }> {
  return request(
    `/laws/${encodeURIComponent(lawId)}/watch`,
    { method: 'DELETE' },
    'Failed to remove law from watchlist',
  );
}

export function askLaw(
  question: string,
  lawId?: string,
): Promise<{
  answer: string;
  citations: Array<{ section_number: string; snippet: string; verified: boolean }>;
  is_in_scope: boolean;
}> {
  return request(
    '/laws/ask',
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question, law_id: lawId }),
    },
    'Failed to ask legal assistant',
  );
}

export function analyzeLawAgainstSOP(
  lawId: string,
  companyProfileId: string,
  documentId: string,
): Promise<ActionPlanResponse> {
  return request(
    `/laws/${encodeURIComponent(lawId)}/analyze`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        company_profile_id: companyProfileId,
        document_id: documentId,
      }),
    },
    'Failed to trigger law analysis',
  );
}

// ---------------------------------------------------------------------------
// Admin Legal Library Endpoints
// ---------------------------------------------------------------------------

export function getAdminLawReviewQueue(): Promise<{
  queue: Array<{
    queue_id: string;
    law_id: string;
    reason: string;
    created_at: string;
    law: import('./types').LawItem;
    version?: import('./types').LawVersionItem | null;
  }>;
}> {
  return request('/admin/laws/review-queue', undefined, 'Failed to fetch review queue');
}

export function approveLaw(lawId: string): Promise<{ ok: boolean; status: string }> {
  return request(
    `/admin/laws/${encodeURIComponent(lawId)}/approve`,
    { method: 'POST' },
    'Failed to approve law',
  );
}

export function rejectLaw(lawId: string, reason: string): Promise<{ ok: boolean; status: string }> {
  return request(
    `/admin/laws/${encodeURIComponent(lawId)}/reject`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ reason }),
    },
    'Failed to reject law',
  );
}

export function updateLawMetadata(
  lawId: string,
  data: Partial<import('./types').LawItem>,
): Promise<{ ok: boolean; law: import('./types').LawItem }> {
  return request(
    `/admin/laws/${encodeURIComponent(lawId)}`,
    {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    },
    'Failed to update law metadata',
  );
}

export function getAdminLawSources(): Promise<{ sources: import('./types').LawSourceItem[] }> {
  return request('/admin/laws/sources', undefined, 'Failed to fetch law sources');
}

export function updateAdminLawSource(
  sourceId: string,
  data: Partial<import('./types').LawSourceItem>,
): Promise<{ ok: boolean; source: import('./types').LawSourceItem }> {
  return request(
    `/admin/laws/sources/${encodeURIComponent(sourceId)}`,
    {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    },
    'Failed to update law source',
  );
}

export function triggerLawIngestRun(sourceId?: string): Promise<{ ok: boolean; message: string; job_id: string }> {
  return request(
    '/admin/laws/ingest/run',
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ source_id: sourceId }),
    },
    'Failed to trigger ingest run',
  );
}

export async function uploadLawDocument(formData: FormData): Promise<{
  ok: boolean;
  law_id: string;
  publish_state: string;
  ocr_quality?: number | null;
}> {
  const res = await fetch(`${API_BASE}/admin/laws/upload`, {
    method: 'POST',
    body: formData,
    credentials: 'include',
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `Upload failed with status ${res.status}`);
  }
  return res.json();
}

export interface AdminUserItem {
  id: string;
  email: string;
  full_name: string | null;
  is_platform_admin: number | boolean;
  created_at: string;
  workspace_id?: string;
  workspace_name?: string;
  role?: string;
  plan_id?: string;
  subscription_status?: string;
}

export function getAdminUsers(): Promise<{ users: AdminUserItem[]; total: number }> {
  return request<{ users: AdminUserItem[]; total: number }>('/admin/users');
}

export function createAdminUser(body: {
  email: string;
  password: string;
  full_name?: string;
  role?: string;
  plan_id?: string;
  is_platform_admin?: boolean;
}): Promise<{ ok: boolean; user: AdminUserItem }> {
  return request<{ ok: boolean; user: AdminUserItem }>('/admin/users', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
}

export function updateAdminUser(
  userId: string,
  body: {
    full_name?: string;
    role?: string;
    plan_id?: string;
    is_platform_admin?: boolean;
  }
): Promise<{ ok: boolean; message: string }> {
  return request<{ ok: boolean; message: string }>(`/admin/users/${userId}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
}

export function resetAdminUserPassword(
  userId: string,
  newPassword: string
): Promise<{ ok: boolean; message: string }> {
  return request<{ ok: boolean; message: string }>(`/admin/users/${userId}/reset-password`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ new_password: newPassword }),
  });
}

export function deleteAdminUser(userId: string): Promise<{ ok: boolean; deleted_user_id: string }> {
  return request<{ ok: boolean; deleted_user_id: string }>(`/admin/users/${userId}`, {
    method: 'DELETE',
  });
}


// ---------------------------------------------------------------------------
// Alert Center Endpoints
// ---------------------------------------------------------------------------

export interface AlertItem {
  id: string;
  alert_event_id: string;
  workspace_id: string;
  recipient_user_id: string;
  status: 'pending' | 'held' | 'sent' | 'partially_failed' | 'failed' | 'digested' | 'acknowledged' | 'escalated' | 'expired';
  held_until?: string | null;
  ack_required: number | boolean;
  acked_at?: string | null;
  acked_via?: string | null;
  escalation_level: number;
  event_type: string;
  severity: 'info' | 'low' | 'medium' | 'high' | 'critical';
  entity_type: string;
  entity_id: string;
  event_payload: Record<string, any>;
  recipient_email?: string;
  recipient_name?: string;
  created_at: string;
}

export interface AlertDeliveryItem {
  id: string;
  alert_id: string;
  channel: string;
  provider: string;
  status:
    | 'queued'
    | 'sending'
    | 'smtp_accepted'
    | 'sent'
    | 'delivered'
    | 'read'
    | 'failed'
    | 'bounced'
    | 'complained'
    | 'cancelled'
    | 'rejected'
    | 'rate_limited'
    | 'not_configured';
  provider_message_id?: string | null;
  error_code?: string | null;
  segments: number;
  cost_estimate: number;
  attempt: number;
  created_at: string;
  updated_at: string;
}

export function getAlerts(params?: {
  status?: string;
  severity?: string;
  limit?: number;
  offset?: number;
}): Promise<{ alerts: AlertItem[]; count: number }> {
  const qs = new URLSearchParams();
  if (params?.status) qs.set('status', params.status);
  if (params?.severity) qs.set('severity', params.severity);
  if (params?.limit) qs.set('limit', String(params.limit));
  if (params?.offset) qs.set('offset', String(params.offset));
  return request(`/alerts?${qs.toString()}`, undefined, 'Failed to fetch alerts');
}

export function acknowledgeAlert(alertId: string, ackedVia: string = 'in_app'): Promise<{ status: string; alert: AlertItem }> {
  return request(
    `/alerts/${encodeURIComponent(alertId)}/ack`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ acked_via: ackedVia }),
    },
    'Failed to acknowledge alert',
  );
}

export function getAlertDeliveries(alertId: string): Promise<{ deliveries: AlertDeliveryItem[] }> {
  return request(`/alerts/${encodeURIComponent(alertId)}/deliveries`, undefined, 'Failed to fetch deliveries');
}

export function getAlertPreferences(): Promise<{
  preferences: Record<string, Record<string, boolean>>;
  catalog: string[];
}> {
  return request('/alerts/preferences', undefined, 'Failed to load preferences');
}

export function updateAlertPreferences(preferences: Array<{ event_type: string; channel: string; enabled: boolean }>): Promise<{ status: string }> {
  return request(
    '/alerts/preferences',
    {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ preferences }),
    },
    'Failed to update preferences',
  );
}

export interface EmailNotificationStatus {
  status: 'not_configured' | 'configured' | 'connection_error';
  provider: string;
  api_authenticated?: boolean | null;
  sender_identity?: string | null;
  sender_masked: string | null;
  sender_domain?: string | null;
  domain_verified?: boolean;
  domain_status?: 'verified' | 'sandbox_only' | 'unverified_domain' | 'pending_check' | 'not_configured' | 'error';
  verified_domains?: string[];
  warning?: string | null;
  smtp_host?: string;
  smtp_port?: number;
  auth_method?: string;
  connection_verified?: boolean;
  error?: string | null;
  delivery_summary?: {
    queued: number;
    sending: number;
    sent: number;
    smtp_accepted: number;
    delivered: number;
    failed: number;
    bounced: number;
    complained: number;
    rate_limited: number;
    last_successful_delivery: string | null;
    last_failed_delivery: string | null;
  };
  channels_availability?: {
    email: string;
    sms: string;
    whatsapp: string;
  };
}

export interface WorkspaceEmailRecipient {
  id: string;
  workspace_id: string;
  email: string;
  label: string;
  recipient_type: 'company' | 'primary' | 'additional';
  categories: string[];
  frequency: 'immediate' | 'daily_digest' | 'weekly_digest';
  critical_immediate: boolean;
  verified: boolean;
  verified_at: string | null;
  opted_out: boolean;
  created_at: string;
  updated_at: string;
}

export interface EmailHistoryItem {
  id: string;
  alert_id: string;
  event_type: string;
  severity: string;
  provider: string;
  status: string;
  provider_message_id: string | null;
  error_code: string | null;
  attempt: number;
  recipient_name: string | null;
  recipient_masked: string | null;
  subject?: string | null;
  related_regulation?: string | null;
  related_company?: string | null;
  related_sop?: string | null;
  sent_at?: string | null;
  delivered_at?: string | null;
  created_at: string;
  updated_at: string;
}

export function getUserAlertChannels(): Promise<{
  email: {
    address: string;
    raw_hint?: string;
    verified: boolean;
    opted_out: boolean;
    smtp_status?: 'not_configured' | 'configured' | 'connection_error';
    sender_masked?: string | null;
    provider?: string;
  };
  sms?: { status?: string; available?: boolean; address?: string | null; verified?: boolean; opted_out?: boolean; locale?: string } | null;
  whatsapp?: { status?: string; available?: boolean; address?: string | null; verified?: boolean; opted_in?: boolean; opted_out?: boolean } | null;
}> {
  return request('/alerts/channels', undefined, 'Failed to fetch channels');
}

export function getEmailNotificationStatus(probe = false): Promise<EmailNotificationStatus> {
  return request(
    `/alerts/email/status${probe ? '?probe=true' : ''}`,
    undefined,
    'Failed to check email provider status',
  );
}

export function listWorkspaceEmailRecipients(): Promise<{
  recipients: WorkspaceEmailRecipient[];
  count: number;
}> {
  return request('/alerts/recipients', undefined, 'Failed to load company email recipients');
}

export function createWorkspaceEmailRecipient(data: {
  email: string;
  label: string;
  recipient_type: 'company' | 'primary' | 'additional';
  categories: string[];
  frequency: 'immediate' | 'daily_digest' | 'weekly_digest';
  critical_immediate: boolean;
}): Promise<{ recipient: WorkspaceEmailRecipient }> {
  return request(
    '/alerts/recipients',
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    },
    'Failed to add company email recipient',
  );
}

export function updateWorkspaceEmailRecipient(
  recipientId: string,
  data: Partial<{
    email: string;
    label: string;
    recipient_type: 'company' | 'primary' | 'additional';
    categories: string[];
    frequency: 'immediate' | 'daily_digest' | 'weekly_digest';
    critical_immediate: boolean;
    opted_out: boolean;
  }>,
): Promise<{ recipient: WorkspaceEmailRecipient }> {
  return request(
    `/alerts/recipients/${encodeURIComponent(recipientId)}`,
    {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    },
    'Failed to update company email recipient',
  );
}

export function deleteWorkspaceEmailRecipient(recipientId: string): Promise<{ ok: boolean }> {
  return request(
    `/alerts/recipients/${encodeURIComponent(recipientId)}`,
    { method: 'DELETE' },
    'Failed to remove company email recipient',
  );
}

export function requestWorkspaceRecipientVerification(recipientId: string): Promise<{
  status: string;
  masked_email: string;
  provider?: string;
  provider_message_id?: string | null;
  error?: string | null;
  note?: string | null;
}> {
  return request(
    `/alerts/recipients/${encodeURIComponent(recipientId)}/verify/request`,
    { method: 'POST' },
    'Failed to send verification code',
  );
}

export function confirmWorkspaceRecipientVerification(recipientId: string, code: string): Promise<{
  status: string;
  recipient: WorkspaceEmailRecipient;
}> {
  return request(
    `/alerts/recipients/${encodeURIComponent(recipientId)}/verify/confirm`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ code }),
    },
    'Failed to verify recipient email',
  );
}

export function requestEmailVerification(email?: string): Promise<{
  status: string;
  masked_email: string;
  provider?: string;
  provider_message_id?: string | null;
  expires_in_seconds?: number;
  error?: string | null;
  note?: string | null;
}> {
  return request(
    '/alerts/email/verify/request',
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email: email || null }),
    },
    'Failed to request email verification code',
  );
}

export function confirmEmailVerification(email: string, code: string): Promise<{
  status: string;
  masked_email: string;
}> {
  return request(
    '/alerts/email/verify/confirm',
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, code }),
    },
    'Failed to verify email address',
  );
}

export function sendTestEmailNotification(data?: {
  recipient_email?: string;
  recipient_id?: string;
  severity?: string;
}): Promise<{
  status: string;
  delivery_stage?: string;
  provider: string;
  domain_status?: string | null;
  recipient_masked: string | null;
  provider_message_id: string | null;
  error: string | null;
  error_code?: string | null;
  alert_id: string;
  note: string | null;
}> {
  return request(
    '/alerts/email/test',
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data || {}),
    },
    'Failed to send test email',
  );
}

export function getEmailNotificationHistory(limit = 50): Promise<{
  history: EmailHistoryItem[];
  count: number;
}> {
  return request(
    `/alerts/email/history?limit=${limit}`,
    undefined,
    'Failed to load email notification history',
  );
}

export function requestPhoneOtp(phoneNumber: string): Promise<{ status: string; masked_phone: string }> {
  return request(
    '/alerts/channels/otp/request',
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ phone_number: phoneNumber }),
    },
    'Failed to request verification code',
  );
}

export function verifyPhoneOtp(phoneNumber: string, code: string): Promise<{ status: string }> {
  return request(
    '/alerts/channels/otp/verify',
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ phone_number: phoneNumber, code }),
    },
    'Failed to verify phone number',
  );
}

export function optInWhatsApp(phoneNumber: string): Promise<{ status: string }> {
  return request(
    '/alerts/channels/whatsapp/opt-in',
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ phone_number: phoneNumber }),
    },
    'Failed to opt into WhatsApp',
  );
}

export function optOutAlertChannel(channel: string): Promise<{ status: string; channel: string }> {
  return request(
    `/alerts/channels/${encodeURIComponent(channel)}/opt-out`,
    { method: 'POST' },
    'Failed to opt out of channel',
  );
}

export function reOptInAlertChannel(channel: string): Promise<{ status: string; channel: string }> {
  return request(
    `/alerts/channels/${encodeURIComponent(channel)}/re-opt-in`,
    { method: 'POST' },
    'Failed to re-enable channel',
  );
}

export function previewSmsSegments(text: string): Promise<{
  segments: number;
  chars: number;
  is_unicode: boolean;
  max_single: number;
  concat_limit: number;
  cost_non_masking_bdt: number;
  cost_masking_bdt: number;
}> {
  return request(
    '/alerts/sms/preview-segments',
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text }),
    },
    'Failed to calculate SMS segments',
  );
}

export function getComplianceOwners(): Promise<{ compliance_owners: any[] }> {
  return request('/alerts/compliance-owners', undefined, 'Failed to fetch compliance owners');
}

export function setComplianceOwner(data: {
  domain_tag: string;
  primary_user_id: string;
  backup_user_id?: string | null;
}): Promise<{ status: string; compliance_owner: any }> {
  return request(
    '/alerts/compliance-owners',
    {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    },
    'Failed to save compliance owner',
  );
}

export function deleteComplianceOwner(domainTag: string): Promise<{ status: string }> {
  return request(
    `/alerts/compliance-owners/${encodeURIComponent(domainTag)}`,
    { method: 'DELETE' },
    'Failed to delete compliance owner',
  );
}

export function getWorkspaceAlertSettings(): Promise<{ settings: any }> {
  return request('/alerts/workspace-settings', undefined, 'Failed to load alert settings');
}

export function updateWorkspaceAlertSettings(settings: Record<string, any>): Promise<{ status: string; settings: any }> {
  return request(
    '/alerts/workspace-settings',
    {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(settings),
    },
    'Failed to update alert settings',
  );
}

export function testSendAlert(data: {
  channel: string;
  recipient_address: string;
  subject: string;
  body: string;
}): Promise<{ result: any }> {
  return request(
    '/alerts/test-send',
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    },
    'Failed to send test alert',
  );
}

export function getAlertStats(): Promise<{ delivery_stats: Record<string, any> }> {
  return request('/alerts/stats', undefined, 'Failed to fetch delivery stats');
}

// ---------------------------------------------------------------------------
// Official Bangladesh Government Data Acquisition Connectors (Schema V11)
// ---------------------------------------------------------------------------
export interface GovConnectorFetchLog {
  id: string;
  connector_id: string;
  target_url: string;
  attempted_at: string;
  http_status: number | null;
  bytes_received: number;
  links_discovered: number;
  docs_downloaded: number;
  docs_duplicates: number;
  fetch_status: string;
  error_details: string | null;
  duration_ms: number;
}

export interface GovConnectorItem {
  id: string;
  name: string;
  authority: string;
  base_url: string;
  official_domain: string;
  access_method: string;
  polling_schedule: string;
  enabled: number;
  connection_status: string;
  tls_status: string;
  last_attempted_at: string | null;
  last_successful_at: string | null;
  last_http_status: number | null;
  last_error: string | null;
  documents_discovered: number;
  documents_downloaded: number;
  stored_documents_count: number;
  extracted_documents_count: number;
  recent_logs: GovConnectorFetchLog[];
}

export interface GovConnectorsResponse {
  summary: {
    total_connectors: number;
    connected: number;
    tls_errors: number;
    failed: number;
    pending: number;
    total_acquired_documents: number;
    total_extracted_documents: number;
    documents_needing_ocr: number;
  };
  connectors: GovConnectorItem[];
}

export interface AcquiredDocumentItem {
  id: string;
  connector_id: string;
  source_url: string;
  final_url: string;
  local_file_path: string;
  downloaded_at: string;
  http_status: number;
  content_type: string;
  file_size: number;
  sha256_hash: string;
  document_title: string;
  document_number: string | null;
  issuing_authority: string;
  language: string;
  file_format: string;
  page_count: number;
  is_ocr_machine_extracted: number;
  extraction_method: string;
  fetch_status: string;
  extraction_status: string;
  identity_status: string;
  provision_verification_status: string;
  legal_status: string;
  applicability_status: string;
  sop_impact_status: string;
  gap_confirmation_status: string;
  detected_sections_count: number;
  extraction_error: string | null;
  latest_version: number;
  updated_at: string;
}

export function getGovConnectors(): Promise<GovConnectorsResponse> {
  return request<GovConnectorsResponse>(
    '/monitoring/connectors',
    undefined,
    'Failed to load official government connectors',
  );
}

export interface GovConnectorSyncResult {
  connection_status?: string | null;
  tls_status?: string | null;
  http_status?: number | null;
  discovered?: number;
  downloaded?: number;
  duplicates?: number;
  error?: string | null;
}

export function syncGovConnector(
  connectorId: string,
  maxDocs = 2,
): Promise<{
  ok: boolean;
  mode?: string;
  connector_id: string;
  result?: GovConnectorSyncResult;
  job: Record<string, unknown> | null;
}> {
  return request(
    `/monitoring/connectors/${encodeURIComponent(connectorId)}/sync`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ max_docs: maxDocs }),
    },
    'Failed to enqueue connector sync',
  );
}

export function getAcquiredDocuments(
  connectorId?: string,
  limit = 50,
): Promise<{ total: number; documents: AcquiredDocumentItem[] }> {
  const qs = new URLSearchParams({ limit: String(limit) });
  if (connectorId) qs.set('connector_id', connectorId);
  return request(
    `/monitoring/acquired-documents?${qs.toString()}`,
    undefined,
    'Failed to load acquired government documents',
  );
}

// ---------------------------------------------------------------------------
// Real Extracted Legal Provisions & Human Review Workflow (Schema V12)
// ---------------------------------------------------------------------------
export interface ExtractedProvisionItem {
  id: string;
  document_id: string;
  document_version: number;
  source_url: string;
  doc_final_url?: string;
  document_title: string | null;
  document_number: string | null;
  issuing_authority: string | null;
  publication_date: string | null;
  effective_date: string | null;
  chapter_label: string | null;
  section_number: string | null;
  subsection_number: string | null;
  clause_number: string | null;
  heading: string | null;
  verbatim_text: string;
  corrected_text: string | null;
  language: string;
  page_number: number;
  extraction_method: string;
  extraction_confidence: number;
  is_ocr_machine_extracted: number;
  review_status: string;
  verified_by: string | null;
  verified_at: string | null;
  review_note: string | null;
  connector_id?: string;
  file_format?: string;
  sha256_hash?: string;
  document_kind?: string;
  updated_at: string;
}

export interface ProvisionCounts {
  total: number;
  pending_review: number;
  verified: number;
  rejected: number;
  superseded: number;
  by_status: Record<string, number>;
}

export interface VerifiedIntelligenceItem {
  provision_id: string;
  document_id: string;
  is_verified: boolean;
  review_status: string;
  verified_by: string | null;
  verified_at: string | null;
  citation: {
    document_title: string;
    document_number: string | null;
    issuing_authority: string;
    section_citation: string;
    chapter_label: string | null;
    publication_date: string | null;
    effective_date: string | null;
    document_version: number;
    page_number: number;
    language: string;
    official_url: string;
    sha256_hash: string | null;
  };
  A_verified_legal_requirement: string;
  B_plain_language_explanation: string;
  C_why_applies_to_company: {
    classification: string;
    rationale: string;
    company_name: string | null;
    industry: string | null;
  };
  D_related_sops_and_controls: Array<{
    mapping_id: string;
    sop_name: string;
    sop_section: string;
    existing_control: string;
    why_related: string;
    required_action: string;
  }>;
  E_compliance_findings: Array<{
    finding_id: string;
    title: string;
    affected_provision: string;
    affected_sop_and_section: string;
    finding_classification: string;
    severity: string;
    responsible_role: string;
    required_next_action: string;
    status: string;
  }>;
  F_recommended_corrective_action: Array<{
    action_id: string;
    required_action: string;
    responsible_role: string;
    status: string;
  }>;
}

export function getExtractedProvisions(params?: {
  documentId?: string;
  pendingOnly?: boolean;
  verifiedOnly?: boolean;
  limit?: number;
}): Promise<{ counts: ProvisionCounts; total: number; provisions: ExtractedProvisionItem[] }> {
  const qs = new URLSearchParams();
  if (params?.documentId) qs.set('document_id', params.documentId);
  if (params?.pendingOnly) qs.set('pending_only', 'true');
  if (params?.verifiedOnly) qs.set('verified_only', 'true');
  qs.set('limit', String(params?.limit ?? 150));
  return request(`/monitoring/provisions?${qs.toString()}`, undefined, 'Failed to load extracted provisions');
}

export function reviewExtractedProvision(
  provisionId: string,
  body: {
    review_status: string;
    note: string;
    document_identity_verified: boolean;
    provision_number_verified: boolean;
    extraction_confirmed: boolean;
    corrected_text?: string;
  },
): Promise<{ ok: boolean; provision: ExtractedProvisionItem }> {
  return request(
    `/monitoring/provisions/${encodeURIComponent(provisionId)}/review`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    },
    'Failed to submit provision review',
  );
}

export function getVerifiedIntelligence(): Promise<{
  total: number;
  counts: ProvisionCounts;
  items: VerifiedIntelligenceItem[];
}> {
  return request('/monitoring/verified-intelligence', undefined, 'Failed to load verified legal intelligence');
}

export function getProvisionDetail(provisionId: string): Promise<{
  provision: ExtractedProvisionItem & {
    amendment_status?: string;
    in_force_status?: string;
    superseded_by_provision_id?: string | null;
    applicable_from_date?: string | null;
    applicable_until_date?: string | null;
  };
  review_logs: Array<{
    id: string;
    previous_status: string | null;
    new_status: string;
    reviewer: string;
    note: string;
    reviewed_at: string;
  }>;
  intelligence: Record<string, unknown>;
  evidence_records: Array<{
    id: string;
    finding_id: string;
    evidence_status: string;
    evidence_note: string;
    evidence_reference: string | null;
    reviewer: string;
    reviewed_at: string;
  }>;
  corrective_actions: Array<{
    action_id: string;
    finding_id: string;
    legal_source_label: string;
    affected_sop_and_section: string;
    risk_rationale: string;
    responsible_role: string;
    required_action: string;
    internal_deadline: string | null;
    statutory_deadline: string | null;
    required_evidence: string;
    evidence_status: string;
    status: string;
    reviewer: string | null;
    closure_note: string | null;
    closed_at: string | null;
    history: Array<{ event: string; actor: string; at: string; note: string }>;
  }>;
  audit_logs: Array<{ id: string; event_type: string; actor_id: string | null; verification_status: string | null; created_at: string; details: Record<string, unknown> }>;
}> {
  return request(`/monitoring/provisions/${encodeURIComponent(provisionId)}`, undefined, 'Failed to load provision detail');
}

export function reviewProvisionFull(
  provisionId: string,
  body: Record<string, unknown>,
): Promise<{ ok: boolean; provision: ExtractedProvisionItem }> {
  return request(
    `/monitoring/provisions/${encodeURIComponent(provisionId)}/review`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    },
    'Failed to save provision review',
  );
}

export function recordComplianceEvidence(
  provisionId: string,
  body: {
    finding_id: string;
    evidence_status: string;
    evidence_note: string;
    evidence_reference?: string;
  },
): Promise<{ ok: boolean }> {
  return request(
    `/monitoring/provisions/${encodeURIComponent(provisionId)}/evidence`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    },
    'Failed to record evidence assessment',
  );
}

export function updateVerifiedCorrectiveAction(
  actionId: string,
  body: { status: string; note: string; evidence_status?: string; internal_deadline?: string },
): Promise<{ ok: boolean }> {
  return request(
    `/monitoring/corrective-actions/${encodeURIComponent(actionId)}`,
    {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    },
    'Failed to update corrective action',
  );
}
