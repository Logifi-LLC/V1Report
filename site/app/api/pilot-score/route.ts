import { NextResponse } from 'next/server';
import { handleGetPilotScore } from '@/lib/vote/handler';

export const runtime = 'nodejs';
export const dynamic = 'force-dynamic';

export async function GET(request: Request) {
  const result = await handleGetPilotScore(request);
  return NextResponse.json(result.body, {
    status: result.status,
    headers: result.headers,
  });
}
