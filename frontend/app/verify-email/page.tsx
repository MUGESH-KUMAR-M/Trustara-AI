'use client'

import { Suspense, useEffect, useState } from 'react'
import Link from 'next/link'
import { useSearchParams } from 'next/navigation'
import AuthLayout from '@/components/AuthLayout'
import { Alert, Button, LoadingState } from '@/components/ui'
import { v1Auth } from '@/lib/api'
import { errorMessage } from '@/lib/errors'

function Verify() {
    const token = useSearchParams().get('token')
    const [state, setState] = useState<{ status: 'working' | 'done' | 'failed'; message?: string }>({ status: 'working' })

    useEffect(() => {
        if (!token) return
        let cancelled = false
        v1Auth.verifyEmail(token)
            .then(() => { if (!cancelled) setState({ status: 'done' }) })
            .catch((err) => { if (!cancelled) setState({ status: 'failed', message: errorMessage(err, 'Verification failed.') }) })
        return () => { cancelled = true }
    }, [token])

    if (!token) return <Alert tone="error">This link is missing its token. Open the link from the email again.</Alert>
    if (state.status === 'working') return <LoadingState label="Verifying your email…" />
    if (state.status === 'failed') return <Alert tone="error">{state.message}</Alert>
    return (
        <div className="space-y-4">
            <Alert tone="success" title="Email verified">Your account is active.</Alert>
            <Link href="/login"><Button fullWidth>Sign in</Button></Link>
        </div>
    )
}

export default function VerifyEmailPage() {
    return (
        <AuthLayout
            title="Verify your email"
            subtitle="Confirming the address on your Trustara account."
            footer={<Link href="/login" className="font-bold text-brand-600 hover:text-brand-700">Back to sign in</Link>}
        >
            <Suspense fallback={<LoadingState label="Loading…" />}>
                <Verify />
            </Suspense>
        </AuthLayout>
    )
}
