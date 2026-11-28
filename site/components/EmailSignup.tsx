'use client';

import { FormEvent, useState } from 'react';

type Status = 'idle' | 'loading' | 'success' | 'error';

export default function EmailSignup() {
  const [email, setEmail] = useState('');
  const [company, setCompany] = useState('');
  const [status, setStatus] = useState<Status>('idle');
  const [message, setMessage] = useState('');

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setStatus('loading');
    setMessage('');

    try {
      const response = await fetch('/api/subscribe/', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, company }),
      });
      const data = (await response.json().catch(() => ({}))) as {
        ok?: boolean;
        message?: string;
        error?: string;
      };

      if (!response.ok || data.ok === false) {
        setStatus('error');
        setMessage(
          data.error ||
            'Could not complete signup right now. Try again later.'
        );
        return;
      }

      setStatus('success');
      setMessage(
        data.message ||
          'Check your email to confirm. One message a month, unsubscribe anytime.'
      );
      setEmail('');
    } catch {
      setStatus('error');
      setMessage('Could not reach the signup service. Try again later.');
    }
  }

  return (
    <div
      className="w-full sm:max-w-md"
      data-testid="email-signup"
    >
      <form
        onSubmit={onSubmit}
        className="flex flex-col sm:flex-row gap-2 sm:items-stretch"
        noValidate
      >
        <label className="sr-only" htmlFor="v1-signup-email">
          Email for monthly gauge updates
        </label>
        <input
          id="v1-signup-email"
          name="email"
          type="email"
          autoComplete="email"
          required
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          placeholder="you@email.com"
          disabled={status === 'loading' || status === 'success'}
          className="w-full rounded-lg border border-gray-700 bg-page px-3 py-2 text-sm text-ink placeholder:text-ink-muted focus:outline-none focus:border-v1 disabled:opacity-60"
          data-testid="email-signup-input"
        />
        {/* Honeypot: hidden from people, filled by many bots */}
        <div
          aria-hidden="true"
          className="absolute -left-[9999px] h-0 w-0 overflow-hidden"
        >
          <label htmlFor="v1-signup-company">Company</label>
          <input
            id="v1-signup-company"
            name="company"
            type="text"
            tabIndex={-1}
            autoComplete="off"
            value={company}
            onChange={(e) => setCompany(e.target.value)}
          />
        </div>
        <button
          type="submit"
          disabled={status === 'loading' || status === 'success'}
          className="rounded-lg bg-v1 px-4 py-2 text-sm font-bold text-page hover:bg-v1-hover transition-colors disabled:opacity-60 shrink-0"
          data-testid="email-signup-submit"
        >
          {status === 'loading' ? 'Sending...' : 'Get updates'}
        </button>
      </form>
      <p
        className="mt-2 text-xs text-ink-muted leading-snug"
        data-testid="email-signup-privacy"
      >
        One email a month when gauges update. No spam. Unsubscribe anytime.
      </p>
      {message ? (
        <p
          className={`mt-2 text-xs leading-snug ${
            status === 'error' ? 'text-hot' : 'text-v1'
          }`}
          role="status"
          data-testid="email-signup-message"
        >
          {message}
        </p>
      ) : null}
    </div>
  );
}
