import type { Metadata, Viewport } from 'next';
import localFont from 'next/font/local';
import './globals.css';

// Self-hosted Quicksand woff2 (no Google Fonts fetch at build or runtime)
const quicksand = localFont({
  src: [
    {
      path: './fonts/quicksand-latin-400-normal.woff2',
      weight: '400',
      style: 'normal',
    },
    {
      path: './fonts/quicksand-latin-500-normal.woff2',
      weight: '500',
      style: 'normal',
    },
    {
      path: './fonts/quicksand-latin-600-normal.woff2',
      weight: '600',
      style: 'normal',
    },
    {
      path: './fonts/quicksand-latin-700-normal.woff2',
      weight: '700',
      style: 'normal',
    },
  ],
  display: 'swap',
  variable: '--font-quicksand',
  fallback: ['Quicksand', 'sans-serif'],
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
