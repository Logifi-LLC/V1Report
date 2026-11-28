import Link from 'next/link';

type SearchParams = { status?: string; detail?: string };

export default function ConfirmPage({
  searchParams,
}: {
  searchParams?: SearchParams;
}) {
  const status = searchParams?.status;
  const detail = searchParams?.detail;

  let title = 'Confirming subscription';
  let body = 'Open the link from your email to finish signing up.';

  if (status === 'confirmed') {
    title = 'You are subscribed';
    body =
      'Expect one email a month when the gauges update. Unsubscribe anytime from any message.';
  } else if (status === 'error') {
    title = 'Could not confirm';
    body =
      detail ||
      'This confirmation link is invalid or expired. Sign up again from the home page.';
  }

  return (
    <main className="min-h-screen bg-page text-ink">
      <div className="max-w-xl mx-auto px-4 py-16">
        <h1 className="text-3xl font-bold mb-3">{title}</h1>
        <p className="text-ink-secondary mb-8">{body}</p>
        <Link href="/" className="text-v1 hover:underline font-semibold">
          Back to V1 Report
        </Link>
      </div>
    </main>
  );
}
