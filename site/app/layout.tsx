import type { Metadata, Viewport } from 'next';
import localFont from 'next/font/local';
import { Analytics } from '@vercel/analytics/next';
import { SpeedInsights } from '@vercel/speed-insights/next';
import './globals.css';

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
  metadataBase: new URL('https://v1report.com'),
  title: 'V1 Report - Pilot Hiring Meter',
  description:
    'Hot/cold gauges for Majors and Regionals pilot hiring. Public BTS, FRED, and recruiting data.',
  keywords:
    'pilot hiring, airline jobs, aviation careers, pilot careers, airline employment',
  robots: {
    index: true,
    follow: true,
  },
  openGraph: {
    title: 'V1 Report - Pilot Hiring Meter',
    description:
      'Majors and Regionals hiring gauges from public data. Not career advice.',
    url: 'https://v1report.com',
    siteName: 'V1 Report',
    type: 'website',
    locale: 'en_US',
  },
  twitter: {
    card: 'summary',
    title: 'V1 Report - Pilot Hiring Meter',
    description:
      'Majors and Regionals hiring gauges from public data. Not career advice.',
  },
  icons: {
    icon: '/favicon.svg',
  },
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
      <body className={`${quicksand.className} antialiased`}>
        {children}
        <Analytics />
        <SpeedInsights />
      </body>
    </html>
  );
}
