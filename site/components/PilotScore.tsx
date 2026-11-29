'use client';

import { useEffect, useState } from 'react';

type GaugeId = 'majors' | 'regionals';

type PilotScoreData = {
  available: boolean;
  gauge: GaugeId;
  month_key: string;
  official_score: number;
  pilot_score: number;
  higher_votes: number;
  lower_votes: number;
  week_key: string;
};

type Status = 'loading' | 'ready' | 'hidden' | 'voting' | 'error';

function storageKey(gauge: GaugeId, weekKey: string): string {
  return `v1-pilot-vote:${gauge}:${weekKey}`;
}

function hasVotedLocally(gauge: GaugeId, weekKey: string): boolean {
  try {
    if (typeof window === 'undefined') return false;
    if (window.localStorage.getItem(storageKey(gauge, weekKey)) === '1') {
      return true;
    }
    const cookie = document.cookie
      .split(';')
      .map((c) => c.trim())
      .find((c) => c.startsWith(`v1_vote_${gauge}=`));
    return cookie?.split('=')[1] === weekKey;
  } catch {
    return false;
  }
}

function markVotedLocally(gauge: GaugeId, weekKey: string): void {
  try {
    window.localStorage.setItem(storageKey(gauge, weekKey), '1');
    const maxAge = 7 * 24 * 60 * 60;
    document.cookie = `v1_vote_${gauge}=${encodeURIComponent(weekKey)}; path=/; max-age=${maxAge}; SameSite=Lax`;
  } catch {
    // Ignore storage failures; server IP limit still applies.
  }
}

interface PilotScoreProps {
  gauge: GaugeId;
  officialScore: number;
}

export default function PilotScore({ gauge, officialScore }: PilotScoreProps) {
  const [status, setStatus] = useState<Status>('loading');
  const [data, setData] = useState<PilotScoreData | null>(null);
  const [alreadyVoted, setAlreadyVoted] = useState(false);
  const [message, setMessage] = useState('');
  const [honeypot, setHoneypot] = useState('');

  useEffect(() => {
    let cancelled = false;

    async function load() {
      try {
        const res = await fetch(`/api/pilot-score/?gauge=${gauge}`, {
          method: 'GET',
          headers: { Accept: 'application/json' },
          cache: 'no-store',
        });
        const body = (await res.json().catch(() => ({}))) as Partial<PilotScoreData> & {
          ok?: boolean;
          available?: boolean;
        };

        if (cancelled) return;

        if (!res.ok || body.available === false || body.ok === false) {
          setStatus('hidden');
          return;
        }

        const next: PilotScoreData = {
          available: true,
          gauge,
          month_key: String(body.month_key || ''),
          official_score:
            typeof body.official_score === 'number'
              ? body.official_score
              : officialScore,
          pilot_score:
            typeof body.pilot_score === 'number'
              ? body.pilot_score
              : officialScore,
          higher_votes:
            typeof body.higher_votes === 'number' ? body.higher_votes : 0,
          lower_votes:
            typeof body.lower_votes === 'number' ? body.lower_votes : 0,
          week_key: String(body.week_key || ''),
        };

        setData(next);
        setAlreadyVoted(hasVotedLocally(gauge, next.week_key));
        setStatus('ready');
      } catch {
        if (!cancelled) setStatus('hidden');
      }
    }

    load();
    return () => {
      cancelled = true;
    };
  }, [gauge, officialScore]);

  async function castVote(direction: 'higher' | 'lower') {
    if (!data || alreadyVoted || status === 'voting') return;
    setStatus('voting');
    setMessage('');

    try {
      const res = await fetch('/api/vote/', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          gauge,
          direction,
          company: honeypot,
        }),
      });
      const body = (await res.json().catch(() => ({}))) as Partial<PilotScoreData> & {
        ok?: boolean;
        error?: string;
        ignored?: boolean;
      };

      if (body.ignored) {
        setStatus('ready');
        return;
      }

      if (!res.ok || body.ok === false) {
        if (res.status === 429) {
          markVotedLocally(gauge, data.week_key);
          setAlreadyVoted(true);
        }
        setMessage(body.error || 'Could not record vote. Try again later.');
        setStatus('ready');
        return;
      }

      const next: PilotScoreData = {
        available: true,
        gauge,
        month_key: String(body.month_key || data.month_key),
        official_score:
          typeof body.official_score === 'number'
            ? body.official_score
            : data.official_score,
        pilot_score:
          typeof body.pilot_score === 'number'
            ? body.pilot_score
            : data.pilot_score,
        higher_votes:
          typeof body.higher_votes === 'number'
            ? body.higher_votes
            : data.higher_votes,
        lower_votes:
          typeof body.lower_votes === 'number'
            ? body.lower_votes
            : data.lower_votes,
        week_key: String(body.week_key || data.week_key),
      };

      markVotedLocally(gauge, next.week_key);
      setData(next);
      setAlreadyVoted(true);
      setMessage('Thanks for voting.');
      setStatus('ready');
    } catch {
      setMessage('Could not reach voting. Try again later.');
      setStatus('ready');
    }
  }

  if (status === 'loading' || status === 'hidden') {
    return null;
  }

  if (!data) return null;

  const disabled = alreadyVoted || status === 'voting';

  return (
    <div
      className="relative mt-4 w-full max-w-sm mx-auto text-center"
      data-testid={`pilot-score-${gauge}`}
    >
      <div className="rounded-xl border border-gray-800/50 bg-panel px-4 py-3">
        <p className="text-xs font-semibold uppercase tracking-wide text-ink-muted">
          Pilot score
        </p>
        <p
          className="text-3xl font-bold tabular-nums text-ink mt-1"
          data-testid={`pilot-score-value-${gauge}`}
        >
          {data.pilot_score.toFixed(1)}
        </p>
        <p className="text-xs text-ink-muted mt-1">
          Official stays {data.official_score.toFixed(1)}. Reader sentiment only.
        </p>

        <div className="mt-3 flex items-center justify-center gap-2">
          <button
            type="button"
            disabled={disabled}
            onClick={() => castVote('higher')}
            className="rounded-lg bg-v1 px-3 py-1.5 text-sm font-bold text-page hover:bg-v1-hover transition-colors disabled:opacity-50"
            data-testid={`pilot-score-higher-${gauge}`}
          >
            Higher
          </button>
          <button
            type="button"
            disabled={disabled}
            onClick={() => castVote('lower')}
            className="rounded-lg border border-gray-700 px-3 py-1.5 text-sm font-bold text-ink hover:border-v1-hover transition-colors disabled:opacity-50"
            data-testid={`pilot-score-lower-${gauge}`}
          >
            Lower
          </button>
        </div>

        <p
          className="mt-2 text-xs text-ink-muted"
          data-testid={`pilot-score-counts-${gauge}`}
        >
          Higher {data.higher_votes} · Lower {data.lower_votes}
          {alreadyVoted ? ' · Voted this week' : ''}
        </p>

        {/* Honeypot: hidden from people, filled by many bots */}
        <div
          aria-hidden="true"
          className="absolute -left-[9999px] h-0 w-0 overflow-hidden"
        >
          <label htmlFor={`v1-vote-company-${gauge}`}>Company</label>
          <input
            id={`v1-vote-company-${gauge}`}
            name="company"
            type="text"
            tabIndex={-1}
            autoComplete="off"
            value={honeypot}
            onChange={(e) => setHoneypot(e.target.value)}
          />
        </div>

        {message ? (
          <p
            className={`mt-2 text-xs ${
              status === 'error' ? 'text-hot' : 'text-v1'
            }`}
            role="status"
            data-testid={`pilot-score-message-${gauge}`}
          >
            {message}
          </p>
        ) : null}
      </div>
    </div>
  );
}
