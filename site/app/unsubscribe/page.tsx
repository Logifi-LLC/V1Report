import Link from 'next/link';

type SearchParams = { status?: string; detail?: string };

export default function UnsubscribePage({
  searchParams,
}: {
  searchParams?: SearchParams;
}) {
  const status = searchParams?.status;
  const detail = searchParams?.detail;

  let title = 'Unsubscribe';
  let body = 'Use the unsubscribe link from a V1 Report email.';

  if (status === 'unsubscribed') {
    title = 'You are unsubscribed';
    body = 'No more V1 Report emails will be sent to this address.';
  } else if (status === 'error') {
    title = 'Could not unsubscribe';
    body =
      detail ||
      'This unsubscribe link is invalid or expired. Reply to any V1 Report email and we will remove you.';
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
