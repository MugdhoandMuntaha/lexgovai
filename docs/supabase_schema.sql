-- ============================================================================
-- LexGOV AI — Supabase PostgreSQL Schema & Row Level Security (RLS)
-- Project URL: https://lociyqgpwmdkxitnhpbk.supabase.co
-- Safe to run multiple times (idempotent CREATE IF NOT EXISTS / DROP IF EXISTS)
-- Run inside: Supabase Dashboard -> SQL Editor -> New Query -> Run
-- ============================================================================

create extension if not exists "pgcrypto";

-- ----------------------------------------------------------------------------
-- 1. User Profiles (Synced automatically from auth.users)
-- ----------------------------------------------------------------------------
create table if not exists public.profiles (
  id uuid primary key references auth.users(id) on delete cascade,
  email text not null unique,
  full_name text not null default '',
  avatar_url text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create or replace function public.handle_new_user()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
  insert into public.profiles (id, email, full_name, avatar_url)
  values (
    new.id,
    coalesce(new.email, ''),
    coalesce(new.raw_user_meta_data ->> 'full_name', new.raw_user_meta_data ->> 'name', ''),
    new.raw_user_meta_data ->> 'avatar_url'
  )
  on conflict (id) do update
    set email = excluded.email,
        full_name = case when excluded.full_name <> '' then excluded.full_name else public.profiles.full_name end,
        updated_at = now();
  return new;
end;
$$;

drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created
  after insert on auth.users
  for each row execute function public.handle_new_user();

-- ----------------------------------------------------------------------------
-- 2. Workspaces & Memberships (Multi-Tenant Isolation)
-- ----------------------------------------------------------------------------
create table if not exists public.workspaces (
  id uuid primary key default gen_random_uuid(),
  name text not null,
  plan_id text not null default 'free',
  created_by uuid references auth.users(id) on delete set null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.memberships (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null references public.workspaces(id) on delete cascade,
  user_id uuid not null references auth.users(id) on delete cascade,
  role text not null default 'member' check (role in ('owner', 'admin', 'member', 'viewer')),
  created_at timestamptz not null default now(),
  unique (workspace_id, user_id)
);

create index if not exists idx_memberships_workspace_id on public.memberships(workspace_id);
create index if not exists idx_memberships_user_id on public.memberships(user_id);

-- Helper function for RLS workspace membership checks
create or replace function public.is_workspace_member(ws_id uuid)
returns boolean
language sql
stable
security definer
set search_path = ''
as $$
  select exists (
    select 1
    from public.memberships m
    where m.workspace_id = ws_id
      and m.user_id = (select auth.uid())
  );
$$;

create or replace function public.is_workspace_admin(ws_id uuid)
returns boolean
language sql
stable
security definer
set search_path = ''
as $$
  select exists (
    select 1
    from public.memberships m
    where m.workspace_id = ws_id
      and m.user_id = (select auth.uid())
      and m.role in ('owner', 'admin')
  );
$$;

-- ----------------------------------------------------------------------------
-- 3. Company Profiles & Uploaded SOP Documents
-- ----------------------------------------------------------------------------
create table if not exists public.company_profiles (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null references public.workspaces(id) on delete cascade,
  company_name text not null,
  industry text not null default '',
  country text not null default 'Bangladesh',
  description text,
  manufacturing_activities text,
  factory_location text,
  factory_category text,
  employee_count integer,
  products_and_processes text,
  tin_number text,
  bin_number text,
  env_license_status text,
  operational_licenses text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists idx_company_profiles_workspace_id on public.company_profiles(workspace_id);

create table if not exists public.documents (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null references public.workspaces(id) on delete cascade,
  company_profile_id uuid references public.company_profiles(id) on delete set null,
  filename text not null,
  content_text text not null default '',
  chunk_count integer not null default 0,
  extraction_method text not null default 'text',
  ocr_confidence double precision,
  ocr_notes text,
  created_at timestamptz not null default now()
);

create index if not exists idx_documents_workspace_id on public.documents(workspace_id);
create index if not exists idx_documents_company_profile_id on public.documents(company_profile_id);

-- ----------------------------------------------------------------------------
-- 4. Alert Center, Resend Email Recipients & Delivery Tracking (Schema V14)
-- ----------------------------------------------------------------------------
create table if not exists public.workspace_email_recipients (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null references public.workspaces(id) on delete cascade,
  email text not null,
  label text not null default 'Company Contact',
  recipient_type text not null default 'additional' check (recipient_type in ('company', 'primary', 'additional')),
  categories jsonb not null default '["regulatory_updates","sop_gaps","deadlines","critical_findings"]'::jsonb,
  frequency text not null default 'immediate' check (frequency in ('immediate', 'daily_digest', 'weekly_digest')),
  critical_immediate boolean not null default true,
  verified_at timestamptz,
  opted_out_at timestamptz,
  created_by uuid references auth.users(id) on delete set null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (workspace_id, email)
);

create index if not exists idx_ws_email_recipients_workspace_id on public.workspace_email_recipients(workspace_id);

create table if not exists public.alert_events (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null references public.workspaces(id) on delete cascade,
  event_type text not null,
  severity text not null default 'medium',
  entity_type text not null,
  entity_id text not null,
  version_hash text,
  payload jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);

create index if not exists idx_alert_events_workspace_id on public.alert_events(workspace_id);

create table if not exists public.alerts (
  id uuid primary key default gen_random_uuid(),
  alert_event_id uuid not null references public.alert_events(id) on delete cascade,
  workspace_id uuid not null references public.workspaces(id) on delete cascade,
  recipient_user_id uuid references auth.users(id) on delete set null,
  status text not null default 'pending',
  held_until timestamptz,
  ack_required boolean not null default false,
  acked_at timestamptz,
  acked_via text,
  escalation_level integer not null default 0,
  idempotency_key text unique,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists idx_alerts_workspace_id on public.alerts(workspace_id);
create index if not exists idx_alerts_event_id on public.alerts(alert_event_id);

create table if not exists public.alert_deliveries (
  id uuid primary key default gen_random_uuid(),
  alert_id uuid not null references public.alerts(id) on delete cascade,
  channel text not null,
  provider text not null,
  status text not null default 'queued'
    check (status in ('queued','sending','smtp_accepted','sent','delivered','failed','bounced','complained','cancelled','rate_limited','not_configured')),
  provider_message_id text,
  recipient_email text,
  subject text,
  related_regulation text,
  related_company text,
  related_sop text,
  error_code text,
  segments integer not null default 1,
  cost_estimate numeric(10,4) not null default 0,
  attempt integer not null default 1,
  sent_at timestamptz,
  delivered_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists idx_alert_deliveries_alert_id on public.alert_deliveries(alert_id);
create index if not exists idx_alert_deliveries_provider_msg on public.alert_deliveries(provider_message_id);

-- ----------------------------------------------------------------------------
-- 5. Regulatory Data Acquisition, Provisions & Legal Audit Logs
-- ----------------------------------------------------------------------------
create table if not exists public.acquired_documents (
  id uuid primary key default gen_random_uuid(),
  connector_id text not null,
  source_url text not null,
  final_url text not null,
  local_file_path text,
  downloaded_at timestamptz not null default now(),
  http_status integer not null default 200,
  content_type text not null,
  file_size bigint not null default 0,
  sha256_hash text not null,
  document_title text not null,
  document_number text,
  issuing_authority text not null,
  publication_date text,
  effective_date text,
  language text not null default 'unknown',
  file_format text not null,
  fetch_status text not null default 'SUCCESS',
  extraction_status text not null default 'PENDING',
  identity_status text not null default 'UNVERIFIED',
  legal_status text not null default 'UNKNOWN',
  latest_version integer not null default 1,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (connector_id, sha256_hash)
);

create table if not exists public.extracted_provisions (
  id uuid primary key default gen_random_uuid(),
  document_id uuid not null references public.acquired_documents(id) on delete cascade,
  document_version integer not null default 1,
  source_url text not null,
  document_title text,
  document_number text,
  issuing_authority text,
  publication_date text,
  effective_date text,
  chapter_label text,
  section_number text,
  subsection_number text,
  clause_number text,
  heading text,
  verbatim_text text not null,
  corrected_text text,
  language text not null default 'unknown',
  page_number integer not null default 1,
  extraction_method text not null,
  extraction_confidence double precision not null default 0.0,
  review_status text not null default 'EXTRACTED'
    check (review_status in ('EXTRACTED','EXTRACTION_REVIEW_REQUIRED','IDENTITY_VERIFICATION_REQUIRED','LEGAL_VERIFICATION_REQUIRED','VERIFIED','REJECTED','SUPERSEDED')),
  verified_by text,
  verified_at timestamptz,
  review_note text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists idx_extracted_provisions_document_id on public.extracted_provisions(document_id);
create index if not exists idx_extracted_provisions_status on public.extracted_provisions(review_status);

create table if not exists public.legal_audit_logs (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid references public.workspaces(id) on delete set null,
  event_type text not null,
  entity_type text not null,
  entity_id text not null,
  actor_id text,
  verification_status text,
  details jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);

create index if not exists idx_legal_audit_logs_workspace_id on public.legal_audit_logs(workspace_id);
create index if not exists idx_legal_audit_logs_entity on public.legal_audit_logs(entity_type, entity_id);

-- ----------------------------------------------------------------------------
-- 6. Row Level Security (RLS) Policies
-- ----------------------------------------------------------------------------
alter table public.profiles enable row level security;
alter table public.workspaces enable row level security;
alter table public.memberships enable row level security;
alter table public.company_profiles enable row level security;
alter table public.documents enable row level security;
alter table public.workspace_email_recipients enable row level security;
alter table public.alert_events enable row level security;
alter table public.alerts enable row level security;
alter table public.alert_deliveries enable row level security;
alter table public.acquired_documents enable row level security;
alter table public.extracted_provisions enable row level security;
alter table public.legal_audit_logs enable row level security;

-- Profiles: users read/update only their own profile
drop policy if exists "profiles_select_own" on public.profiles;
create policy "profiles_select_own" on public.profiles
  for select to authenticated using ((select auth.uid()) = id);

drop policy if exists "profiles_update_own" on public.profiles;
create policy "profiles_update_own" on public.profiles
  for update to authenticated using ((select auth.uid()) = id)
  with check ((select auth.uid()) = id);

-- Workspaces: members read; authenticated users create; admins update
drop policy if exists "workspaces_select_member" on public.workspaces;
create policy "workspaces_select_member" on public.workspaces
  for select to authenticated using (public.is_workspace_member(id));

drop policy if exists "workspaces_insert_auth" on public.workspaces;
create policy "workspaces_insert_auth" on public.workspaces
  for insert to authenticated with check (created_by = (select auth.uid()));

drop policy if exists "workspaces_update_admin" on public.workspaces;
create policy "workspaces_update_admin" on public.workspaces
  for update to authenticated using (public.is_workspace_admin(id))
  with check (public.is_workspace_admin(id));

-- Memberships: members view own workspace; admins manage
drop policy if exists "memberships_select_member" on public.memberships;
create policy "memberships_select_member" on public.memberships
  for select to authenticated using (public.is_workspace_member(workspace_id));

drop policy if exists "memberships_insert_admin_or_self_creator" on public.memberships;
create policy "memberships_insert_admin_or_self_creator" on public.memberships
  for insert to authenticated
  with check (
    public.is_workspace_admin(workspace_id)
    or user_id = (select auth.uid())
  );

-- Company Profiles & SOP Documents: strictly workspace-isolated
drop policy if exists "company_profiles_member_all" on public.company_profiles;
create policy "company_profiles_member_all" on public.company_profiles
  for all to authenticated
  using (public.is_workspace_member(workspace_id))
  with check (public.is_workspace_member(workspace_id));

drop policy if exists "documents_member_all" on public.documents;
create policy "documents_member_all" on public.documents
  for all to authenticated
  using (public.is_workspace_member(workspace_id))
  with check (public.is_workspace_member(workspace_id));

-- Workspace Email Recipients: members read; admins write
drop policy if exists "ws_recipients_select_member" on public.workspace_email_recipients;
create policy "ws_recipients_select_member" on public.workspace_email_recipients
  for select to authenticated using (public.is_workspace_member(workspace_id));

drop policy if exists "ws_recipients_write_admin" on public.workspace_email_recipients;
create policy "ws_recipients_write_admin" on public.workspace_email_recipients
  for all to authenticated
  using (public.is_workspace_admin(workspace_id))
  with check (public.is_workspace_admin(workspace_id));

-- Alert Events, Alerts & Deliveries: strictly workspace-isolated
drop policy if exists "alert_events_select_member" on public.alert_events;
create policy "alert_events_select_member" on public.alert_events
  for select to authenticated using (public.is_workspace_member(workspace_id));

drop policy if exists "alerts_select_member" on public.alerts;
create policy "alerts_select_member" on public.alerts
  for select to authenticated using (public.is_workspace_member(workspace_id));

drop policy if exists "alerts_update_member" on public.alerts;
create policy "alerts_update_member" on public.alerts
  for update to authenticated using (public.is_workspace_member(workspace_id))
  with check (public.is_workspace_member(workspace_id));

drop policy if exists "alert_deliveries_select_member" on public.alert_deliveries;
create policy "alert_deliveries_select_member" on public.alert_deliveries
  for select to authenticated
  using (
    exists (
      select 1 from public.alerts a
      where a.id = alert_deliveries.alert_id
        and public.is_workspace_member(a.workspace_id)
    )
  );

-- Government acquired documents & provisions: read-only for authenticated users
-- (Writes occur via service_role on backend only)
drop policy if exists "acquired_documents_read_auth" on public.acquired_documents;
create policy "acquired_documents_read_auth" on public.acquired_documents
  for select to authenticated using (true);

drop policy if exists "extracted_provisions_read_auth" on public.extracted_provisions;
create policy "extracted_provisions_read_auth" on public.extracted_provisions
  for select to authenticated using (true);

-- Legal Audit Logs: members read only their workspace logs (immutable — no client updates/deletes)
drop policy if exists "legal_audit_logs_select_member" on public.legal_audit_logs;
create policy "legal_audit_logs_select_member" on public.legal_audit_logs
  for select to authenticated
  using (workspace_id is not null and public.is_workspace_member(workspace_id));

-- ----------------------------------------------------------------------------
-- 7. Serverless Durable Subscription & Legacy Account Sync (backend-only RLS)
-- ----------------------------------------------------------------------------
create table if not exists public.app_subscriptions (
  user_email text primary key,
  plan_id text not null default 'free',
  status text not null default 'active',
  period_start text,
  period_end text,
  cancel_at_period_end boolean not null default false,
  updated_at timestamptz not null default now()
);

create table if not exists public.app_users (
  email text primary key,
  user_id text not null,
  password_hash text not null,
  salt text not null,
  full_name text,
  workspace_name text,
  is_platform_admin boolean not null default false,
  updated_at timestamptz not null default now()
);

alter table public.app_subscriptions enable row level security;
alter table public.app_users enable row level security;

create table if not exists public.app_company_profiles (
  id text primary key,
  owner_email text not null,
  company_name text not null,
  industry text not null default '',
  country text not null default 'Bangladesh',
  description text,
  created_at text not null,
  updated_at timestamptz not null default now()
);
create index if not exists idx_app_company_profiles_owner on public.app_company_profiles(owner_email);

create table if not exists public.app_documents (
  id text primary key,
  owner_email text not null,
  company_profile_id text not null,
  filename text not null,
  text text not null,
  chunk_count integer not null default 0,
  extraction_method text not null default 'text',
  ocr_confidence double precision,
  ocr_notes text,
  created_at text not null,
  updated_at timestamptz not null default now()
);
create index if not exists idx_app_documents_owner on public.app_documents(owner_email);

create table if not exists public.app_action_plans (
  id text primary key,
  owner_email text not null,
  company_profile_id text not null,
  document_id text not null,
  data_json text not null,
  created_at text not null,
  updated_at timestamptz not null default now()
);
create index if not exists idx_app_action_plans_owner on public.app_action_plans(owner_email);

alter table public.app_company_profiles enable row level security;
alter table public.app_documents enable row level security;
alter table public.app_action_plans enable row level security;
