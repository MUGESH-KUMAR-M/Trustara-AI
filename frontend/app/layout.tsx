import type { Metadata } from 'next'
import './globals.css'
import LayoutShell from '@/components/LayoutShell'

export const metadata: Metadata = {
  title: 'Trustara AI | Trustworthy AI with Data Quality',
  description: 'End-to-end trustworthy AI platform with automated data quality checks, explainable models, and complete audit trails',
  keywords: ['AI', 'Machine Learning', 'Data Quality', 'Explainable AI', 'Audit Trail', 'MLOps'],
}

export default function RootLayout({
  children,
}: {
  children: React.ReactNode
}) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body className="bg-white text-black antialiased" suppressHydrationWarning>
        <LayoutShell>
          {children}
        </LayoutShell>
      </body>
    </html>
  )
}