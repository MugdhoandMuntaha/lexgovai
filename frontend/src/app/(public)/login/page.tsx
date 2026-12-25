'use client';

import React, { useState, Suspense } from 'react';
import { useSearchParams } from 'next/navigation';
import { AlertCircle, CheckCircle2, ArrowLeft, Mail } from 'lucide-react';
import { login, forgotPassword } from '@/lib/api';
import { clearSession } from '@/lib/session';
import { createClient } from '@/lib/supabase/client';
import {
  AuthFloatingInput,
  AuthLegalModal,
  AuthSplitShell,
} from '@/components/AuthSplitShell';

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

function isSupabaseConfigured(): boolean {
  const url = process.env.NEXT_PUBLIC_SUPABASE_URL || '';
  return Boolean(url && !url.includes('placeholder.supabase.co'));
}

function buildSessionCookie(accessToken: string, rememberMe: boolean): string {
  const isHttps = typeof window !== 'undefined' && window.location.protocol === 'https:';
  const parts = [
    `complianceos_session=${encodeURIComponent(accessToken)}`,
    'path=/',
    'SameSite=Lax',
  ];
  if (rememberMe) {
    parts.push('max-age=604800');
  }
  if (isHttps) {
    parts.push('Secure');
  }
  return parts.join('; ');
}

function LoginForm() {
  const searchParams = useSearchParams();
  const rawNext = searchParams.get('next') || searchParams.get('redirect');
  const callbackError = searchParams.get('error');
  const nextUrl = sanitizeNextUrl(rawNext);
  const signupHref = nextUrl !== '/' ? `/signup?next=${encodeURIComponent(nextUrl)}` : '/signup';

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [rememberMe, setRememberMe] = useState(true);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(
    callbackError === 'auth_callback_failed'
      ? 'Email verification or reset link is invalid or expired. Please sign in or request a new link.'
      : null,
  );
  const [needsEmailConfirm, setNeedsEmailConfirm] = useState(false);
  const [resendMessage, setResendMessage] = useState<string | null>(null);
  const [isResending, setIsResending] = useState(false);

  const [mode, setMode] = useState<'login' | 'forgot'>('login');
  const [forgotMessage, setForgotMessage] = useState<string | null>(null);
  const [legalTopic, setLegalTopic] = useState<'privacy' | 'terms' | null>(null);

  const handleResendConfirmation = async () => {
    if (!email.trim()) return;
    setIsResending(true);
    setResendMessage(null);
    setError(null);
    try {
      const supabase = createClient();
      const { error: resendErr } = await supabase.auth.resend({
        type: 'signup',
        email: email.trim(),
        options: {
          emailRedirectTo: `${window.location.origin}/auth/callback?next=${encodeURIComponent(nextUrl)}`,
        },
      });
      if (resendErr) {
        setError(resendErr.message);
      } else {
        setResendMessage('Confirmation email sent. Please check your inbox and spam folder.');
      }
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Unable to resend confirmation email.');
    } finally {
      setIsResending(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!email.trim() || !password) {
      setError('Please provide both email and password.');
      return;
    }

    setIsLoading(true);
    setError(null);
    setNeedsEmailConfirm(false);
    setResendMessage(null);

    try {
      if (isSupabaseConfigured()) {
        const supabase = createClient();
        const { data, error: signInError } = await supabase.auth.signInWithPassword({
          email: email.trim(),
          password,
        });

        if (!signInError && data.session) {
          document.cookie = buildSessionCookie(data.session.access_token, rememberMe);
          clearSession();
          window.location.href = nextUrl;
          return;
        }

        if (signInError) {
          const msgLow = signInError.message.toLowerCase();
          if (msgLow.includes('email not confirmed')) {
            setNeedsEmailConfirm(true);
            setError('Your email address has not been verified yet. Please check your inbox or resend the verification link.');
            return;
          }
          if (msgLow.includes('too many') || signInError.status === 429) {
            setError('Too many failed login attempts. Please wait a few minutes before trying again.');
            return;
          }
        }
      }

      // Fallback to legacy local backend login
      await login(email.trim(), password);
      clearSession();
      window.location.href = nextUrl;
    } catch (err: unknown) {
      if (err && typeof err === 'object' && 'status' in err && (err as { status: number }).status === 429) {
        setError('Too many failed login attempts. Please wait a few minutes before trying again.');
      } else {
        setError('Incorrect email or password.');
      }
    } finally {
      setIsLoading(false);
    }
  };

  const handleForgotSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!email.trim()) {
      setError('Enter your registered email address.');
      return;
    }

    setIsLoading(true);
    setError(null);
    setForgotMessage(null);

    try {
      if (isSupabaseConfigured()) {
        const supabase = createClient();
        const { error: resetErr } = await supabase.auth.resetPasswordForEmail(email.trim(), {
          redirectTo: `${window.location.origin}/auth/callback?next=/settings`,
        });
        if (!resetErr) {
          setForgotMessage('If an account exists for this email, a password reset link has been sent to your inbox.');
          return;
        }
      }
      const res = await forgotPassword(email.trim());
      setForgotMessage(res.message || 'If an account exists for this email, a reset link has been prepared.');
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Unable to send reset request. Please try again.');
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <>
      <AuthSplitShell
        panelSide="right"
        panelTitle="Hello, Friend!"
        panelDescription="Fill up personal information and start your compliance journey with us."
        panelCtaLabel="Sign Up"
        panelCtaHref={signupHref}
      >
        {mode === 'login' ? (
          <div>
            <div className="text-center">
              <h1 className="text-[28px] font-bold leading-tight tracking-tight text-[#0e9e64]">
                Sign in to Account
              </h1>
              <div className="mx-auto mt-3 h-[3px] w-10 rounded-full bg-[#12b875]" />
              <p className="mt-5 text-xs text-slate-400">
                Use your work email account to continue
              </p>
            </div>

            {error && (
              <div
                role="alert"
                className="mt-5 space-y-2 rounded-lg border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs text-rose-700"
              >
                <div className="flex items-start gap-2">
                  <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-500" />
                  <span>{error}</span>
                </div>
                {needsEmailConfirm && (
                  <button
                    type="button"
                    onClick={handleResendConfirmation}
                    disabled={isResending}
                    className="inline-flex items-center gap-1.5 font-semibold text-[#0d6e6e] underline hover:opacity-80 disabled:opacity-50"
                  >
                    <Mail className="h-3.5 w-3.5" />
                    {isResending ? 'Sending verification link...' : 'Resend verification email'}
                  </button>
                )}
              </div>
            )}

            {resendMessage && (
              <div className="mt-4 flex items-start gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-xs text-emerald-800">
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[#0e935d]" />
                <span>{resendMessage}</span>
              </div>
            )}

            <form className="mt-6 space-y-4" onSubmit={handleSubmit} noValidate>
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

              <AuthFloatingInput
                id="password"
                name="password"
                type="password"
                label="Password"
                autoComplete="current-password"
                required
                allowTogglePassword
                value={password}
                onChange={setPassword}
              />

              <div className="flex items-center justify-between pt-1 text-xs">
                <label className="inline-flex cursor-pointer items-center gap-2 text-slate-600 select-none">
                  <input
                    type="checkbox"
                    checked={rememberMe}
                    onChange={(e) => setRememberMe(e.target.checked)}
                    className="h-4 w-4 rounded border-slate-300 text-[#12b875] accent-[#12b875] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#12b875]"
                  />
                  <span>Remember me</span>
                </label>

                <button
                  type="button"
                  onClick={() => {
                    setError(null);
                    setForgotMessage(null);
                    setNeedsEmailConfirm(false);
                    setResendMessage(null);
                    setMode('forgot');
                  }}
                  className="font-semibold text-slate-700 transition-colors hover:text-[#0e935d] focus-visible:outline-none focus-visible:underline"
                >
                  Forgot Password?
                </button>
              </div>

              <div className="flex justify-center pt-4">
                <button
                  type="submit"
                  disabled={isLoading}
                  className="inline-flex h-11 min-w-[176px] cursor-pointer items-center justify-center rounded-full bg-[#12b875] px-10 text-[13px] font-semibold tracking-wide text-white transition-colors duration-150 hover:bg-[#0ea366] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#12b875] focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-60"
                >
                  {isLoading ? 'Signing in...' : 'Sign In'}
                </button>
              </div>
            </form>

            <div className="mt-8 flex items-center justify-center gap-3 text-[11px] text-slate-400">
              <button
                type="button"
                onClick={() => setLegalTopic('privacy')}
                className="transition-colors hover:text-slate-600 focus-visible:outline-none focus-visible:underline"
              >
                Privacy Policy
              </button>
              <span aria-hidden="true">•</span>
              <button
                type="button"
                onClick={() => setLegalTopic('terms')}
                className="transition-colors hover:text-slate-600 focus-visible:outline-none focus-visible:underline"
              >
                Terms &amp; Conditions
              </button>
            </div>
          </div>
        ) : (
          <div>
            <div className="text-center">
              <h1 className="text-[28px] font-bold leading-tight tracking-tight text-[#0e9e64]">
                Reset Password
              </h1>
              <div className="mx-auto mt-3 h-[3px] w-10 rounded-full bg-[#12b875]" />
              <p className="mt-5 text-xs text-slate-400">
                Enter your email to receive a password reset link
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

            {forgotMessage && (
              <div className="mt-5 flex items-start gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-xs text-emerald-800">
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[#0e935d]" />
                <span>{forgotMessage}</span>
              </div>
            )}

            <form className="mt-6 space-y-4" onSubmit={handleForgotSubmit} noValidate>
              <AuthFloatingInput
                id="reset-email"
                name="email"
                type="email"
                label="Email"
                autoComplete="email"
                required
                value={email}
                onChange={setEmail}
              />

              <div className="flex justify-center pt-3">
                <button
                  type="submit"
                  disabled={isLoading}
                  className="inline-flex h-11 min-w-[176px] cursor-pointer items-center justify-center rounded-full bg-[#12b875] px-10 text-[13px] font-semibold tracking-wide text-white transition-colors duration-150 hover:bg-[#0ea366] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#12b875] focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-60"
                >
                  {isLoading ? 'Sending...' : 'Send Reset Link'}
                </button>
              </div>
            </form>

            <div className="mt-6 flex justify-center">
              <button
                type="button"
                onClick={() => {
                  setError(null);
                  setForgotMessage(null);
                  setMode('login');
                }}
                className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-600 transition-colors hover:text-[#0e935d] focus-visible:outline-none focus-visible:underline"
              >
                <ArrowLeft className="h-3.5 w-3.5" />
                <span>Back to Sign In</span>
              </button>
            </div>
          </div>
        )}
      </AuthSplitShell>

      <AuthLegalModal topic={legalTopic} onClose={() => setLegalTopic(null)} />
    </>
  );
}

export default function LoginPage() {
  return (
    <Suspense
      fallback={
        <div className="h-[580px] w-full max-w-[960px] animate-pulse rounded-[20px] bg-white shadow-[0_16px_48px_rgba(15,23,42,0.08)]" />
      }
    >
      <LoginForm />
    </Suspense>
  );
}
