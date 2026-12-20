import type { Metadata, Viewport } from 'next'
import './globals.css'
import LayoutShell from '@/components/LayoutShell'

export const metadata: Metadata = {
  title: {
    default: 'Trustara AI — Trustworthy Machine Learning',
    template: '%s · Trustara AI',
  },
  description:
    'End-to-end trustworthy AI platform: automated data quality, explainable models, fairness auditing and audit trails — self-hostable.',
  keywords: [
    'AI', 'Machine Learning', 'Data Quality', 'Explainable AI',
    'Fairness', 'Audit Trail', 'MLOps', 'AI Governance',
  ],
  applicationName: 'Trustara AI',
  icons: {
    icon: [
      { url: '/favicon.ico', sizes: '16x16 32x32 48x48' },
      { url: '/icon-512.png', type: 'image/png', sizes: '512x512' },
    ],
    apple: '/apple-touch-icon.png',
  },
}

export const viewport: Viewport = {
  width: 'device-width',
  initialScale: 1,
  themeColor: '#131a2e',
}

export default function RootLayout({
  children,
}: {
  children: React.ReactNode
}) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body className="antialiased" suppressHydrationWarning>
        <LayoutShell>{children}</LayoutShell>
      </body>
    </html>
  )
}
