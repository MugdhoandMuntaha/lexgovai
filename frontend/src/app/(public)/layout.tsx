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
      if (res.ok) {
        redirect('/');
      }
    } catch {
      // If backend check fails or redirects, allow viewing login/signup
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-[#eceeee] p-4 sm:p-6 lg:p-8">
      {children}
    </div>
  );
}
