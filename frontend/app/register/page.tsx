'use client'

import { useMemo, useState } from 'react'
import { useRouter } from 'next/navigation'
import Link from 'next/link'
import { ArrowRight, Check, Mail, User } from 'lucide-react'
import { v1Auth } from '@/lib/api'
import { session } from '@/lib/session'
import AuthLayout from '@/components/AuthLayout'
import PasswordField from '@/components/PasswordField'
import { Alert, Button, Field } from '@/components/ui'
import { cn } from '@/lib/utils'
import { errorCode, errorMessage } from '@/lib/errors'

/** Matches the backend (Argon2id hashes the whole password; no 72-byte cut). */
const MIN_PASSWORD_LENGTH = 12
const MAX_PASSWORD_LENGTH = 256

const RULES = [
    { label: `${MIN_PASSWORD_LENGTH}+ characters`, test: (p: string) => p.length >= MIN_PASSWORD_LENGTH },
    { label: 'One capital', test: (p: string) => /[A-Z]/.test(p) },
    { label: 'One number', test: (p: string) => /[0-9]/.test(p) },
] as const

const STRENGTH = [
    { label: 'Too short', bar: 'bg-gray-300', text: 'text-gray-400' },
    { label: 'Weak', bar: 'bg-red-500', text: 'text-red-600' },
    { label: 'Fair', bar: 'bg-amber-500', text: 'text-amber-600' },
    { label: 'Strong', bar: 'bg-green-500', text: 'text-green-600' },
]

export default function RegisterPage() {
    const router = useRouter()
    const [loading, setLoading] = useState(false)
    const [error, setError] = useState('')
    const [password, setPassword] = useState('')
    /** Set when the account needs email verification before the first sign-in */
    const [checkInbox, setCheckInbox] = useState<string | null>(null)

    const checks = useMemo(() => RULES.map((r) => ({ ...r, ok: r.test(password) })), [password])
    const passed = checks.filter((c) => c.ok).length
    const allPassed = passed === RULES.length
    const strength = password.length === 0 ? 0 : passed

    async function handleSubmit(e: React.FormEvent<HTMLFormElement>) {
        e.preventDefault()
        setError('')

        if (!allPassed) {
            setError('Please choose a password that meets all three requirements.')
            return
        }
        if (password.length > MAX_PASSWORD_LENGTH) {
            setError(`That password is too long — please use ${MAX_PASSWORD_LENGTH} characters or fewer.`)
            return
        }

        setLoading(true)
        const formData = new FormData(e.currentTarget)
        const data = {
            email: String(formData.get('email') ?? ''),
            password: String(formData.get('password') ?? ''),
            full_name: String(formData.get('full_name') ?? '').trim(),
        }

        try {
            await v1Auth.register(data)
        } catch (err) {
            setError(errorMessage(err, 'Registration failed. Please try again.'))
            setLoading(false)
            return
        }

        // Sign straight in when the server allows it (verification disabled);
        // otherwise, or if the address already had an account, ask the user to
        // check their inbox. Both cases look the same: no account enumeration.
        try {
            const me = await v1Auth.login(data.email, data.password)
            session.setOrg(me.memberships[0]?.org_id ?? null)
            router.push('/')
        } catch (err) {
            if (errorCode(err) === 'rate.limited') setError(errorMessage(err, 'Too many attempts.'))
            else setCheckInbox(data.email)
            setLoading(false)
        }
    }

    return (
        <AuthLayout
            title="Create your account"
            subtitle="Set up a workspace and start auditing models in minutes."
            footer={
                <>
                    Already have an account?{' '}
                    <Link
                        href="/login"
                        className="font-bold text-brand-600 hover:text-brand-700 transition-colors"
                    >
                        Sign in
                    </Link>
                </>
            }
        >
            {checkInbox ? (
                <Alert tone="success" title="Check your inbox">
                    We sent a verification link to <strong>{checkInbox}</strong>. Open it to activate the account,
                    then <Link href="/login" className="font-bold underline">sign in</Link>.
                </Alert>
            ) : (
            <form onSubmit={handleSubmit} className="space-y-5" noValidate>
                {error && <Alert tone="error">{error}</Alert>}

                <Field label="Full name" required>
                    <div className="relative">
                        <User
                            size={16}
                            className="absolute left-3.5 top-1/2 -translate-y-1/2 text-gray-400 pointer-events-none"
                        />
                        <input
                            name="full_name"
                            type="text"
                            autoComplete="name"
                            required
                            autoFocus
                            placeholder="Ada Lovelace"
                            className="input-custom pl-10"
                        />
                    </div>
                </Field>

                <Field label="Work email" required>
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
                            placeholder="you@company.com"
                            className="input-custom pl-10"
                        />
                    </div>
                </Field>

                <Field label="Password" required>
                    <PasswordField
                        name="password"
                        autoComplete="new-password"
                        value={password}
                        onChange={setPassword}
                    />
                </Field>

                {/* Strength meter — three segments, one per rule */}
                <div
                    className={cn(
                        'overflow-hidden transition-all duration-300',
                        password.length > 0 ? 'max-h-24 opacity-100' : 'max-h-0 opacity-0',
                    )}
                >
                    <div className="flex items-center gap-2 mb-2">
                        <div className="flex gap-1 flex-1">
                            {[0, 1, 2].map((i) => (
                                <span
                                    key={i}
                                    className={cn(
                                        'h-1 flex-1 rounded-full transition-colors duration-300',
                                        i < strength ? STRENGTH[strength].bar : 'bg-gray-200',
                                    )}
                                />
                            ))}
                        </div>
                        <span
                            className={cn(
                                'text-[11.5px] font-bold shrink-0 transition-colors duration-300',
                                STRENGTH[strength].text,
                            )}
                        >
                            {STRENGTH[strength].label}
                        </span>
                    </div>

                    <ul className="flex flex-wrap gap-x-4 gap-y-1">
                        {checks.map((c) => (
                            <li
                                key={c.label}
                                className={cn(
                                    'flex items-center gap-1.5 text-[11.5px] font-medium transition-colors duration-200',
                                    c.ok ? 'text-green-600' : 'text-gray-400',
                                )}
                            >
                                <span
                                    className={cn(
                                        'w-3.5 h-3.5 rounded-full flex items-center justify-center shrink-0 transition-colors duration-200',
                                        c.ok ? 'bg-green-500 text-white' : 'bg-gray-200',
                                    )}
                                >
                                    {c.ok && <Check size={9} strokeWidth={4} />}
                                </span>
                                {c.label}
                            </li>
                        ))}
                    </ul>
                </div>

                <Button
                    type="submit"
                    size="lg"
                    fullWidth
                    loading={loading}
                    iconRight={ArrowRight}
                    className="sheen-host"
                >
                    {loading ? 'Creating account…' : 'Create account'}
                </Button>
            </form>
            )}
        </AuthLayout>
    )
}
