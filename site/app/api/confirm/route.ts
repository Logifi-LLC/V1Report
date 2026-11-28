import { NextResponse } from 'next/server';
import { handleConfirm } from '@/lib/subscribe/handler';
import { getSubscribeConfig } from '@/lib/subscribe/config';

export const runtime = 'nodejs';
export const dynamic = 'force-dynamic';

function redirectWithStatus(status: 'confirmed' | 'error', detail?: string) {
  const config = getSubscribeConfig();
  const base = config.ok ? config.config.appUrl : 'https://v1report.com';
  const url = new URL('/confirm/', base);
  url.searchParams.set('status', status);
  if (detail) url.searchParams.set('detail', detail);
  return NextResponse.redirect(url.toString(), 302);
}

export async function GET(request: Request) {
  const result = await handleConfirm(request);
  if (result.status === 200) {
    return redirectWithStatus('confirmed');
  }
  const detail =
    typeof result.body.error === 'string'
      ? result.body.error
      : 'Could not confirm subscription.';
  return redirectWithStatus('error', detail);
}
