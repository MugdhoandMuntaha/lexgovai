import { NextRequest, NextResponse } from 'next/server';
import { createClient } from '@/lib/supabase/server';

function sanitizeNextPath(rawNext: string | null): string {
  if (!rawNext) return '/';
  if (rawNext.startsWith('//') || rawNext.includes('\\') || rawNext.includes(':')) {
    return '/';
  }
  if (rawNext.startsWith('/')) {
    return rawNext;
  }
  return '/';
}

export async function GET(request: NextRequest) {
  const url = new URL(request.url);
  const code = url.searchParams.get('code');
  const nextPath = sanitizeNextPath(url.searchParams.get('next') || url.searchParams.get('redirect'));

  if (!code) {
    return NextResponse.redirect(new URL('/login?error=auth_callback_failed', url.origin));
  }

  try {
    const supabase = await createClient();
    const { data, error } = await supabase.auth.exchangeCodeForSession(code);

    if (error || !data.session) {
      return NextResponse.redirect(new URL('/login?error=auth_callback_failed', url.origin));
    }

    const res = NextResponse.redirect(new URL(nextPath, url.origin));
    res.cookies.set('complianceos_session', data.session.access_token, {
      httpOnly: false,
      sameSite: 'lax',
      secure: url.protocol === 'https:',
      maxAge: 604800,
      path: '/',
    });
    return res;
  } catch {
    return NextResponse.redirect(new URL('/login?error=auth_callback_failed', url.origin));
  }
}
