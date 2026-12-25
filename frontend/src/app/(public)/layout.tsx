import { cookies, headers } from 'next/headers';
import { redirect } from 'next/navigation';
import type { ReactNode } from 'react';
import { getServerApiBase } from '@/lib/serverApi';

export const dynamic = 'force-dynamic';
export const revalidate = 0;

export default async function PublicLayout({ children }: { children: ReactNode }) {
  const cookieStore = await cookies();
  const session = cookieStore.get('complianceos_session')?.value;
  const headersList = await headers();
  const currentUrl = headersList.get('x-current-path') || '';
  const isReauth = currentUrl.includes('reauth=1');

  let isAuthenticated = false;
  if (session && !isReauth) {
    try {
      const apiBase = getServerApiBase();
      const res = await fetch(`${apiBase}/me`, {
        headers: {
          Cookie: `complianceos_session=${session}`,
          Authorization: `Bearer ${session}`,
        },
        cache: 'no-store',
      });
      isAuthenticated = res.ok;
    } catch {
      // Backend unreachable or check failed — let user view login/signup
      isAuthenticated = false;
    }
  }

  if (isAuthenticated) {
    redirect('/');
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-[#eceeee] p-4 sm:p-6 lg:p-8">
      {children}
    </div>
  );
}
