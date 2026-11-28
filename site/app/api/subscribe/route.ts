import { NextResponse } from 'next/server';
import { handleSubscribe } from '@/lib/subscribe/handler';

export const runtime = 'nodejs';
export const dynamic = 'force-dynamic';

export async function POST(request: Request) {
  const result = await handleSubscribe(request);
  return NextResponse.json(result.body, {
    status: result.status,
    headers: result.headers,
  });
}
