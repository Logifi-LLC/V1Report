import { NextResponse } from 'next/server';
import { handleVote } from '@/lib/vote/handler';

export const runtime = 'nodejs';
export const dynamic = 'force-dynamic';
export const fetchCache = 'force-no-store';
export const revalidate = 0;

export async function POST(request: Request) {
  const result = await handleVote(request);
  return NextResponse.json(result.body, {
    status: result.status,
    headers: {
      'Cache-Control': 'no-store, no-cache, must-revalidate',
      ...result.headers,
    },
  });
}
