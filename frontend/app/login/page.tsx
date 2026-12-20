'use client'

import { useState } from 'react'
import { useRouter } from 'next/navigation'
import Link from 'next/link'
import { ArrowRight, KeyRound, Mail } from 'lucide-react'
import { v1Auth } from '@/lib/api'
import { session } from '@/lib/session'
import AuthLayout from '@/components/AuthLayout'
import PasswordField from '@/components/PasswordField'
import { Alert, Button, Field } from '@/components/ui'
import { errorCode, errorMessage, errorStatus } from '@/lib/errors'

export default function LoginPage() {
    const router = useRouter()
    const [loading, setLoading] = useState(false)
    const [error, setError] = useState('')
    const [rateLimited, setRateLimited] = useState(false)
    /** Set once the password was accepted but a second factor is needed */
    const [needsCode, setNeedsCode] = useState(false)

    async function handleSubmit(e: React.FormEvent<HTMLFormElement>) {
        e.preventDefault()
        setLoading(true)
        setError('')
        setRateLimited(false)

        const formData = new FormData(e.currentTarget)
        const email = String(formData.get('email') ?? '')
        const password = String(formData.get('password') ?? '')
        const code = String(formData.get('totp_code') ?? '').trim().toLowerCase()

        try {
            const me = await v1Auth.login(email, password, needsCode ? code : undefined)
            const current = session.getOrg()
            if (!current || !me.memberships.some((m) => m.org_id === current)) {
                session.setOrg(me.memberships[0]?.org_id ?? null)
            }
            // Only same-site relative paths, never an absolute URL from the query string
            const next = new URLSearchParams(window.location.search).get('next')
            router.push(next && next.startsWith('/') && !next.startsWith('//') ? next : '/')
        } catch (err) {
            const status = errorStatus(err)
            const code = errorCode(err)
            if (code === 'auth.mfa_required') {
                setNeedsCode(true)
                setError('')
            } else if (code === 'auth.email_unverified') {
                setError('Verify your email address first — check your inbox for the link we sent.')
            } else if (status === 429) {
                // The backend locks an account out after repeated failures;
                // say so plainly rather than repeating "wrong password".
                setRateLimited(true)
                setError(
                    errorMessage(err, 'Too many failed attempts. Please wait a few minutes and try again.'),
                )
            } else {
                setError(errorMessage(err, 'Incorrect email or password.'))
            }
            setLoading(false)
        }
    }

    return (
        <AuthLayout
            title="Welcome back"
            subtitle="Sign in to continue to your Trustara workspace."
            footer={
                <>
                    New to Trustara?{' '}
                    <Link
                        href="/register"
                        className="font-bold text-brand-600 hover:text-brand-700 transition-colors"
                    >
                        Create an account
                    </Link>
                </>
            }
        >
            <form onSubmit={handleSubmit} className="space-y-5" noValidate>
                {error && (
                    <Alert tone={rateLimited ? 'warning' : 'error'}>{error}</Alert>
                )}

                <Field label="Email address" required>
                    <div className="relative">
                        <Mail
                            size={16}
                            className="absolute left-3.5 top-1/2 -translate-y-1/2 text-gray-400 pointer-events-none"
                        />
                        <input
                            name="email"
                            type="email"
                            autoComplete="email"
                            required
                            autoFocus
                            placeholder="you@company.com"
                            className="input-custom pl-10"
                        />
                    </div>
                </Field>

                <Field label="Password" required>
                    <PasswordField name="password" autoComplete="current-password" />
                </Field>

                {needsCode && (
                    <Field label="Authentication code" hint="6-digit code from your app, or a recovery code" required>
                        <div className="relative">
                            <KeyRound
                                size={16}
                                className="absolute left-3.5 top-1/2 -translate-y-1/2 text-gray-400 pointer-events-none"
                            />
                            <input
                                name="totp_code"
                                inputMode="text"
                                autoComplete="one-time-code"
                                required
                                autoFocus
                                placeholder="123456"
                                className="input-custom pl-10 font-mono"
                            />
                        </div>
                    </Field>
                )}

                <div className="flex justify-end -mt-2">
                    <Link href="/reset-password" className="text-[12.5px] font-semibold text-brand-600 hover:text-brand-700">
                        Forgot password?
                    </Link>
                </div>

                <Button
                    type="submit"
                    size="lg"
                    fullWidth
                    loading={loading}
                    iconRight={ArrowRight}
                    className="sheen-host mt-1"
                >
                    {loading ? 'Signing in…' : 'Sign in'}
                </Button>
            </form>
        </AuthLayout>
    )
}
