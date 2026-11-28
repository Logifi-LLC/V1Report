import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: 'V1 Report - Airline Pilot Hiring Meter',
  description: 'Real-time gauge of airline pilot hiring market conditions based on government employment data and regional carrier postings.',
  keywords: 'pilot hiring, airline jobs, aviation careers, pilot careers, airline employment',
  authors: [{ name: 'Derek Farmer' }],
  robots: 'index, follow',
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
