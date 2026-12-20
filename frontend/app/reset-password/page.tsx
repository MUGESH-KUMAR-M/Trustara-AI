'use client'

import { Suspense, useState } from 'react'
import Link from 'next/link'
import { useSearchParams } from 'next/navigation'
import { Mail } from 'lucide-react'
import AuthLayout from '@/components/AuthLayout'
import PasswordField from '@/components/PasswordField'
import { Alert, Button, Field, LoadingState } from '@/components/ui'
import { v1Auth } from '@/lib/api'
import { errorMessage } from '@/lib/errors'

function RequestLink() {
    const [sent, setSent] = useState(false)
    const [loading, setLoading] = useState(false)
    const [error, setError] = useState('')

    async function submit(e: React.FormEvent<HTMLFormElement>) {
        e.preventDefault()
        setLoading(true)
        setError('')
        try {
            await v1Auth.requestPasswordReset(String(new FormData(e.currentTarget).get('email') ?? ''))
            setSent(true)
        } catch (err) {
            setError(errorMessage(err, 'Could not send the email. Try again.'))
        } finally {
            setLoading(false)
        }
    }

    if (sent) {
        return (
            <Alert tone="success" title="Check your inbox">
                If an account exists for that address, a reset link is on its way. It expires in 1 hour.
            </Alert>
        )
    }
    return (
        <form onSubmit={submit} className="space-y-5" noValidate>
            {error && <Alert tone="error">{error}</Alert>}
            <Field label="Email address" required>
                <div className="relative">
                    <Mail size={16} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-gray-400 pointer-events-none" />
                    <input name="email" type="email" autoComplete="email" required autoFocus
                        placeholder="you@company.com" className="input-custom pl-10" />
                </div>
            </Field>
            <Button type="submit" size="lg" fullWidth loading={loading}>Send reset link</Button>
        </form>
    )
}

function ChooseNew({ token }: { token: string }) {
    const [done, setDone] = useState(false)
    const [loading, setLoading] = useState(false)
    const [error, setError] = useState('')

    async function submit(e: React.FormEvent<HTMLFormElement>) {
        e.preventDefault()
        const form = new FormData(e.currentTarget)
        const pw = String(form.get('password') ?? '')
        if (pw !== String(form.get('confirm') ?? '')) {
            setError('The two passwords do not match.')
            return
        }
        setLoading(true)
        setError('')
        try {
            await v1Auth.confirmPasswordReset(token, pw)
            setDone(true)
        } catch (err) {
            setError(errorMessage(err, 'Could not reset the password.'))
        } finally {
            setLoading(false)
        }
    }

    if (done) {
        return (
            <div className="space-y-4">
                <Alert tone="success" title="Password changed">You were signed out everywhere. Sign in with the new password.</Alert>
                <Link href="/login"><Button fullWidth>Sign in</Button></Link>
            </div>
        )
    }
    return (
        <form onSubmit={submit} className="space-y-5" noValidate>
            {error && <Alert tone="error">{error}</Alert>}
            <Field label="New password" hint="At least 12 characters" required>
                <PasswordField name="password" autoComplete="new-password" />
            </Field>
            <Field label="Repeat the new password" required>
                <PasswordField name="confirm" autoComplete="new-password" />
            </Field>
            <Button type="submit" size="lg" fullWidth loading={loading}>Set new password</Button>
        </form>
    )
}

function ResetFlow() {
    const token = useSearchParams().get('token')
    return token ? <ChooseNew token={token} /> : <RequestLink />
}

export default function ResetPasswordPage() {
    return (
        <AuthLayout
            title="Reset your password"
            subtitle="We will email you a link to choose a new one."
            footer={<Link href="/login" className="font-bold text-brand-600 hover:text-brand-700">Back to sign in</Link>}
        >
            <Suspense fallback={<LoadingState label="Loading…" />}>
                <ResetFlow />
            </Suspense>
        </AuthLayout>
    )
}
