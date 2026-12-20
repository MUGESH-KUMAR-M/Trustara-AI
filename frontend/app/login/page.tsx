'use client'

import { useState } from 'react'
import { useRouter } from 'next/navigation'
import Link from 'next/link'
import { ArrowRight, Mail } from 'lucide-react'
import { authAPI } from '@/lib/api'
import { auth } from '@/lib/auth'
import AuthLayout from '@/components/AuthLayout'
import PasswordField from '@/components/PasswordField'
import { Alert, Button, Field } from '@/components/ui'
import { errorMessage, errorStatus } from '@/lib/errors'

export default function LoginPage() {
    const router = useRouter()
    const [loading, setLoading] = useState(false)
    const [error, setError] = useState('')
    const [rateLimited, setRateLimited] = useState(false)

    async function handleSubmit(e: React.FormEvent<HTMLFormElement>) {
        e.preventDefault()
        setLoading(true)
        setError('')
        setRateLimited(false)

        const formData = new FormData(e.currentTarget)

        try {
            const data = await authAPI.login(formData)
            auth.setToken(data.access_token)
            router.push('/')
        } catch (err) {
            const status = errorStatus(err)
            if (status === 429) {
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
                        {/* OAuth2PasswordRequestForm requires this field to be `username` */}
                        <input
                            name="username"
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
