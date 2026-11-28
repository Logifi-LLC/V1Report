import type { Metadata, Viewport } from 'next';
import { Quicksand } from 'next/font/google';
import './globals.css';

// Self-hosted at build time via next/font (no runtime CDN)
const quicksand = Quicksand({
  subsets: ['latin'],
  weight: ['400', '500', '600', '700'],
  display: 'swap',
  variable: '--font-quicksand',
});

export const metadata: Metadata = {
  title: 'V1 Report - Airline Pilot Hiring Meter',
  description:
    'Hot/cold gauge of airline pilot hiring at the Majors and Regionals, built on free public data.',
  keywords:
    'pilot hiring, airline jobs, aviation careers, pilot careers, airline employment',
  authors: [{ name: 'Derek Farmer' }],
  robots: 'index, follow',
};

export const viewport: Viewport = {
  themeColor: '#0a0e1a',
  colorScheme: 'dark',
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" className={quicksand.variable}>
      <body className={`${quicksand.className} antialiased`}>{children}</body>
    </html>
  );
}
