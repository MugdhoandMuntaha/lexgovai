'use client';

import React, { useState, Suspense } from 'react';
import { useSearchParams } from 'next/navigation';
import { AlertCircle, CheckCircle2 } from 'lucide-react';
import { signup } from '@/lib/api';
import { clearSession } from '@/lib/session';
import { createClient } from '@/lib/supabase/client';
import {
  AuthFloatingInput,
  AuthLegalModal,
  AuthSplitShell,
} from '@/components/AuthSplitShell';

const COMMON_PASSWORDS = new Set([
  'password',
  'password123',
  'password1234',
  '1234567890',
  '12345678901',
  'qwerty1234',
  'admin12345',
  'administrator',
  'compliance123',
  'complianceos',
  'letmein123',
  'welcome123',
  'pass123456',
  'iloveyou123',
  'bangladesh1',
  'dhaka12345',
  'testing123',
  'changeme123',
  'secret1234',
]);

function sanitizeNextUrl(rawNext: string | null): string {
  if (!rawNext) return '/';
  if (rawNext.startsWith('//') || rawNext.includes('\\') || rawNext.includes(':')) {
    return '/';
  }
  if (rawNext.startsWith('/')) {
    return rawNext;
  }
  return '/';
}

function SignupForm() {
  const searchParams = useSearchParams();
  const rawNext = searchParams.get('next') || searchParams.get('redirect');
  const nextUrl = sanitizeNextUrl(rawNext);
  const loginHref = nextUrl !== '/' ? `/login?next=${encodeURIComponent(nextUrl)}` : '/login';

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [fullName, setFullName] = useState('');
  const [companyName, setCompanyName] = useState('');
  const [acceptedTerms, setAcceptedTerms] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [legalTopic, setLegalTopic] = useState<'privacy' | 'terms' | null>(null);

  const validatePasswordRules = (pwd: string): string | null => {
    if (pwd.length < 10) {
      return 'Password must be at least 10 characters long.';
    }
    if (COMMON_PASSWORDS.has(pwd.toLowerCase())) {
      return 'Password is too common or easily guessed. Please choose a stronger password.';
    }
    if (pwd.trim() !== pwd || /^\s+$/.test(pwd)) {
      return 'Password cannot start or end with whitespace.';
    }
    return null;
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!email.trim() || !password) {
      setError('Email and password are required.');
      return;
    }

    const pwdError = validatePasswordRules(password);
    if (pwdError) {
      setError(pwdError);
      return;
    }

    if (password !== confirmPassword) {
      setError('Passwords do not match. Please verify your password confirmation.');
      return;
    }

    if (!acceptedTerms) {
      setError('Please accept the Terms & Conditions to create your account.');
      return;
    }

    setIsLoading(true);
    setError(null);

    try {
      const supabase = createClient();
      const { data, error: signUpError } = await supabase.auth.signUp({
        email: email.trim(),
        password,
        options: {
          data: {
            full_name: fullName.trim(),
            company_name: companyName.trim(),
          },
        },
      });

      if (!signUpError && data.session) {
        document.cookie = `complianceos_session=${data.session.access_token}; path=/; max-age=604800; SameSite=Lax`;
        clearSession();
        window.location.href = nextUrl;
        return;
      }

      // Fall back to backend signup (for local/mock environments)
      await signup(email, password, fullName.trim() || undefined, companyName.trim() || undefined);
      clearSession();
      window.location.href = nextUrl;
    } catch (err: unknown) {
      if (err && typeof err === 'object' && 'status' in err && (err as { status: number }).status === 409) {
        setError('An account with this email already exists. Please sign in instead.');
      } else if (err instanceof Error) {
        setError(err.message);
      } else {
        setError('Registration failed. Please check your information and try again.');
      }
    } finally {
      setIsLoading(false);
    }
  };

  const isPasswordValidLength = password.length >= 10;
  const isPasswordNotCommon = password.length > 0 && !COMMON_PASSWORDS.has(password.toLowerCase());
  const doPasswordsMatch =
    password.length > 0 && confirmPassword.length > 0 && password === confirmPassword;

  return (
    <>
      <AuthSplitShell
        panelSide="left"
        panelTitle="Hello, Friend!"
        panelDescription="If you already have an account, sign in. We've missed you!"
        panelCtaLabel="Sign In"
        panelCtaHref={loginHref}
      >
        <div>
          <div className="text-center">
            <h1 className="text-[28px] font-bold leading-tight tracking-tight text-[#0e9e64]">
              Create Account
            </h1>
            <div className="mx-auto mt-3 h-[3px] w-10 rounded-full bg-[#12b875]" />
            <p className="mt-5 text-xs text-slate-400">
              or use your email to create an account
            </p>
          </div>

          {error && (
            <div
              role="alert"
              className="mt-5 flex items-start gap-2 rounded-lg border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs text-rose-700"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-500" />
              <span>{error}</span>
            </div>
          )}

          <form className="mt-6 space-y-3.5" onSubmit={handleSubmit} noValidate>
            <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2">
              <AuthFloatingInput
                id="fullName"
                name="fullName"
                label="Name"
                autoComplete="name"
                value={fullName}
                onChange={setFullName}
              />

              <AuthFloatingInput
                id="companyName"
                name="companyName"
                label="Company (optional)"
                autoComplete="organization"
                value={companyName}
                onChange={setCompanyName}
              />
            </div>

            <AuthFloatingInput
              id="email"
              name="email"
              type="email"
              label="Email"
              autoComplete="email"
              required
              value={email}
              onChange={setEmail}
            />

            <div>
              <AuthFloatingInput
                id="password"
                name="password"
                type="password"
                label="Password"
                autoComplete="new-password"
                required
                allowTogglePassword
                value={password}
                onChange={setPassword}
              />
              <div className="mt-1.5 flex items-center gap-4 px-1 text-[11px] text-slate-500">
                <span
                  className={`inline-flex items-center gap-1 ${
                    isPasswordValidLength ? 'font-medium text-[#0e935d]' : ''
                  }`}
                >
                  <CheckCircle2
                    className={`h-3 w-3 ${
                      isPasswordValidLength ? 'text-[#0e935d]' : 'text-slate-300'
                    }`}
                  />
                  Min 10 characters
                </span>
                <span
                  className={`inline-flex items-center gap-1 ${
                    isPasswordNotCommon ? 'font-medium text-[#0e935d]' : ''
                  }`}
                >
                  <CheckCircle2
                    className={`h-3 w-3 ${
                      isPasswordNotCommon ? 'text-[#0e935d]' : 'text-slate-300'
                    }`}
                  />
                  Not common
                </span>
              </div>
            </div>

            <div>
              <AuthFloatingInput
                id="confirmPassword"
                name="confirmPassword"
                type="password"
                label="Confirm Password"
                autoComplete="new-password"
                required
                allowTogglePassword
                value={confirmPassword}
                onChange={setConfirmPassword}
              />
              {confirmPassword.length > 0 && (
                <p
                  className={`mt-1 px-1 text-[11px] ${
                    doPasswordsMatch ? 'text-[#0e935d]' : 'text-rose-600'
                  }`}
                >
                  {doPasswordsMatch ? 'Passwords match' : 'Passwords do not match'}
                </p>
              )}
            </div>

            <div className="pt-1">
              <label className="inline-flex cursor-pointer items-center gap-2.5 text-xs text-slate-600 select-none">
                <input
                  type="checkbox"
                  checked={acceptedTerms}
                  onChange={(e) => setAcceptedTerms(e.target.checked)}
                  className="h-4 w-4 rounded border-slate-300 text-[#12b875] accent-[#12b875] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#12b875]"
                />
                <span>
                  I have read the{' '}
                  <button
                    type="button"
                    onClick={() => setLegalTopic('terms')}
                    className="font-semibold text-[#0e935d] transition-colors hover:underline focus-visible:outline-none focus-visible:underline"
                  >
                    Terms &amp; Conditions
                  </button>
                </span>
              </label>
            </div>

            <div className="flex justify-center pt-3">
              <button
                type="submit"
                disabled={isLoading}
                className="inline-flex h-11 min-w-[176px] cursor-pointer items-center justify-center rounded-full bg-[#12b875] px-10 text-[13px] font-semibold tracking-wide text-white transition-colors duration-150 hover:bg-[#0ea366] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#12b875] focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-60"
              >
                {isLoading ? 'Creating account...' : 'Sign Up'}
              </button>
            </div>
          </form>
        </div>
      </AuthSplitShell>

      <AuthLegalModal topic={legalTopic} onClose={() => setLegalTopic(null)} />
    </>
  );
}

export default function SignupPage() {
  return (
    <Suspense
      fallback={
        <div className="h-[580px] w-full max-w-[960px] animate-pulse rounded-[20px] bg-white shadow-[0_16px_48px_rgba(15,23,42,0.08)]" />
      }
    >
      <SignupForm />
    </Suspense>
  );
}
