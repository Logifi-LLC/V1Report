import { NextResponse } from 'next/server';
import { handleGetPilotScore } from '@/lib/vote/handler';

export const runtime = 'nodejs';
export const dynamic = 'force-dynamic';
export const fetchCache = 'force-no-store';
export const revalidate = 0;

export async function GET(request: Request) {
  const result = await handleGetPilotScore(request);
  return NextResponse.json(result.body, {
    status: result.status,
    headers: {
      'Cache-Control': 'no-store, no-cache, must-revalidate',
      ...result.headers,
    },
  });
}
