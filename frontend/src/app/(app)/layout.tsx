import { cookies, headers } from 'next/headers';
import { redirect } from 'next/navigation';
import type { ReactNode } from 'react';
import { Navbar } from '@/components/Navbar';
import { Footer } from '@/components/Footer';
import { BackendStatus } from '@/components/BackendStatus';
import { AuthProvider } from '@/context/AuthContext';
import { UpgradeModal } from '@/components/UpgradeModal';
import { MeResponse } from '@/lib/types';
import { getServerApiBase } from '@/lib/serverApi';

export const dynamic = 'force-dynamic';
export const revalidate = 0;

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

export default async function AppLayout({ children }: { children: ReactNode }) {
  const cookieStore = await cookies();
  const session = cookieStore.get('complianceos_session')?.value;
  const headersList = await headers();
  const currentPath = sanitizeNextUrl(headersList.get('x-current-path') || '/');
  const barePath = currentPath.split('?')[0];
  const isPublicBrowseRoute = barePath === '/' || barePath === '/pricing';

  if (!session) {
    if (!isPublicBrowseRoute) {
      redirect(`/login?next=${encodeURIComponent(currentPath)}`);
    }
    return (
      <AuthProvider initialData={null}>
        <div className="min-h-screen flex flex-col bg-gradient-to-b from-[#e9f5f4] via-[#f6fafa] to-slate-50 text-slate-900 antialiased selection:bg-[#0d6e6e] selection:text-white">
          <Navbar />
          <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 pt-4 pb-8">
            <BackendStatus />
            {children}
          </main>
          <UpgradeModal />
          <Footer />
        </div>
      </AuthProvider>
    );
  }

  let meData: MeResponse | null = null;
  const apiBase = getServerApiBase();
  const cookieHeader = headersList.get('cookie') || `complianceos_session=${session}`;

  try {
    const res = await fetch(`${apiBase}/me`, {
      headers: {
        Cookie: cookieHeader,
        Authorization: `Bearer ${session}`,
        ...(headersList.get('x-vercel-protection-bypass')
          ? { 'x-vercel-protection-bypass': headersList.get('x-vercel-protection-bypass')! }
          : {}),
      },
      cache: 'no-store',
    });
    if (res.ok) {
      meData = (await res.json()) as MeResponse;
    }
  } catch (err) {
    console.error('Failed to fetch /me in AppLayout:', err);
    meData = null;
  }

  if (!meData && !isPublicBrowseRoute) {
    redirect(`/login?reauth=1&next=${encodeURIComponent(currentPath)}`);
  }

  return (
    <AuthProvider initialData={meData}>
      <div className="min-h-screen flex flex-col bg-gradient-to-b from-[#e9f5f4] via-[#f6fafa] to-slate-50 text-slate-900 antialiased selection:bg-[#0d6e6e] selection:text-white">
        <Navbar />
        <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 pt-4 pb-8">
          <BackendStatus />
          {children}
        </main>
        <UpgradeModal />
        <Footer />
      </div>
    </AuthProvider>
  );
}

