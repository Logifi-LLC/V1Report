import { NextResponse } from 'next/server';
import { handleUnsubscribe } from '@/lib/subscribe/handler';
import { getSubscribeConfig } from '@/lib/subscribe/config';

export const runtime = 'nodejs';
export const dynamic = 'force-dynamic';

function redirectWithStatus(status: 'unsubscribed' | 'error', detail?: string) {
  const config = getSubscribeConfig();
  const base = config.ok ? config.config.appUrl : 'https://v1report.com';
  const url = new URL('/unsubscribe/', base);
  url.searchParams.set('status', status);
  if (detail) url.searchParams.set('detail', detail);
  return NextResponse.redirect(url.toString(), 302);
}

async function process(request: Request) {
  const result = await handleUnsubscribe(request);
  const accept = request.headers.get('accept') || '';
  const wantsHtml = accept.includes('text/html');

  if (!wantsHtml && request.method === 'POST') {
    // One-click unsubscribe agents often expect 200 JSON/empty.
    return NextResponse.json(result.body, { status: result.status });
  }

  if (result.status === 200) {
    return redirectWithStatus('unsubscribed');
  }
  const detail =
    typeof result.body.error === 'string'
      ? result.body.error
      : 'Could not unsubscribe.';
  return redirectWithStatus('error', detail);
}

export async function GET(request: Request) {
  return process(request);
}

export async function POST(request: Request) {
  return process(request);
}
