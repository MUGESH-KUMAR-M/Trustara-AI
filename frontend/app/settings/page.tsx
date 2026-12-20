'use client'

import { useEffect, useState } from 'react'
import { Building2, Copy, KeyRound, Plus, ShieldCheck, Trash2, UserPlus, Users } from 'lucide-react'
import {
    Alert, Badge, Button, Card, CardHeader, Field, LoadingState, PageHeader, Select,
} from '@/components/ui'
import { apiKeyAPI, orgAPI, v1Auth } from '@/lib/api'
import { session } from '@/lib/session'
import { errorMessage } from '@/lib/errors'
import { relativeTime } from '@/lib/utils'
import type { ApiKey, InvitableRole, Me, Membership, Role } from '@/lib/types'

const ROLES: Role[] = ['owner', 'admin', 'builder', 'reviewer', 'viewer']
const INVITABLE: InvitableRole[] = ['admin', 'builder', 'reviewer', 'viewer']
const SCOPES = [
    'projects:read', 'projects:write', 'datasets:write', 'models:write', 'runs:write',
    'runs:read', 'notices:write', 'ledger:read', 'packs:write',
]

// ── Two-factor authentication ──────────────────────────────────────
function SecurityCard({ me, onChanged }: { me: Me; onChanged: () => void }) {
    const [enrol, setEnrol] = useState<{ otpauth_uri: string; secret: string } | null>(null)
    const [codes, setCodes] = useState<string[] | null>(null)
    const [error, setError] = useState('')
    const [busy, setBusy] = useState(false)

    async function begin() {
        setBusy(true); setError('')
        try { setEnrol(await v1Auth.totpBegin()) } catch (err) { setError(errorMessage(err, 'Could not start enrolment.')) }
        finally { setBusy(false) }
    }

    async function confirm(e: React.FormEvent<HTMLFormElement>) {
        e.preventDefault()
        setBusy(true); setError('')
        try {
            const res = await v1Auth.totpConfirm(String(new FormData(e.currentTarget).get('code') ?? '').trim())
            setCodes(res.recovery_codes)
            setEnrol(null)
            onChanged()
        } catch (err) { setError(errorMessage(err, 'That code was not accepted.')) }
        finally { setBusy(false) }
    }

    return (
        <Card>
            <CardHeader icon={ShieldCheck} title="Two-factor authentication"
                subtitle="A code from an authenticator app is required at every sign-in"
                action={<Badge tone={me.mfa_enabled ? 'success' : 'warning'}>{me.mfa_enabled ? 'On' : 'Off'}</Badge>} />
            {error && <Alert tone="error" className="mb-4">{error}</Alert>}

            {codes && (
                <Alert tone="success" title="Save your recovery codes" className="mb-4">
                    Each code works once if you lose your device. They will not be shown again.
                    <pre className="mt-3 grid grid-cols-2 gap-x-6 gap-y-1 font-mono text-[13px]">{codes.join('\n')}</pre>
                </Alert>
            )}

            {!me.mfa_enabled && !enrol && (
                <Button icon={KeyRound} onClick={begin} loading={busy}>Set up two-factor</Button>
            )}

            {enrol && (
                <form onSubmit={confirm} className="space-y-4">
                    <p className="text-[13.5px] text-gray-600">
                        Add this account to your authenticator app (Google Authenticator, 1Password, Authy…) with the
                        setup key below, or open the link on a phone that has the app installed.
                    </p>
                    <div className="p-3 rounded-lg bg-gray-100 border border-gray-200">
                        <p className="text-[11px] font-bold uppercase tracking-[0.1em] text-gray-400">Setup key</p>
                        <p className="font-mono text-[14px] tracking-wider break-all">{enrol.secret}</p>
                        <a href={enrol.otpauth_uri} className="text-[12.5px] font-semibold text-brand-600">Open in authenticator app</a>
                    </div>
                    <Field label="6-digit code from the app" required>
                        <input name="code" inputMode="numeric" pattern="[0-9]{6}" maxLength={6} required autoFocus
                            autoComplete="one-time-code" className="input-custom font-mono w-40" />
                    </Field>
                    <Button type="submit" loading={busy}>Turn on</Button>
                </form>
            )}
        </Card>
    )
}

// ── Members and invitations ────────────────────────────────────────
function MembersCard({ me, orgId, myRole }: { me: Me; orgId: string; myRole: Role }) {
    const [members, setMembers] = useState<Membership[] | null>(null)
    const [error, setError] = useState('')
    const [notice, setNotice] = useState('')
    const [reload, setReload] = useState(0)
    const canManage = myRole === 'owner' || myRole === 'admin'

    useEffect(() => {
        let cancelled = false
        orgAPI.members(orgId)
            .then((m) => { if (!cancelled) setMembers(m) })
            .catch((err) => { if (!cancelled) setError(errorMessage(err, 'Could not load members.')) })
        return () => { cancelled = true }
    }, [orgId, reload])

    async function invite(e: React.FormEvent<HTMLFormElement>) {
        e.preventDefault()
        const form = new FormData(e.currentTarget)
        const target = e.currentTarget
        setError(''); setNotice('')
        try {
            const inv = await orgAPI.invite(orgId, String(form.get('email') ?? ''), String(form.get('role')) as InvitableRole)
            setNotice(`Invitation sent to ${inv.email}. It expires ${relativeTime(inv.expires_at)}.`)
            target.reset()
        } catch (err) { setError(errorMessage(err, 'Could not send the invitation.')) }
    }

    async function change(userId: string, role: Role) {
        setError('')
        try { await orgAPI.changeRole(orgId, userId, role); setReload((k) => k + 1) }
        catch (err) { setError(errorMessage(err, 'Could not change the role.')) }
    }

    async function remove(userId: string) {
        setError('')
        try {
            await orgAPI.removeMember(orgId, userId)
            if (userId === me.id) { window.location.assign('/'); return }
            setReload((k) => k + 1)
        } catch (err) { setError(errorMessage(err, 'Could not remove the member.')) }
    }

    return (
        <Card>
            <CardHeader icon={Users} title="Members" subtitle="People in this organization and their roles" />
            {error && <Alert tone="error" className="mb-4">{error}</Alert>}
            {notice && <Alert tone="success" className="mb-4">{notice}</Alert>}
            {!members ? <LoadingState label="Loading members…" /> : (
                <div className="overflow-x-auto">
                    <table className="w-full text-[13px]">
                        <caption className="sr-only">Organization members</caption>
                        <thead>
                            <tr className="text-start text-[11px] uppercase tracking-[0.08em] text-gray-400">
                                <th scope="col" className="py-2 text-start">Email</th>
                                <th scope="col" className="py-2 text-start">Role</th>
                                <th scope="col" className="py-2 text-start">Joined</th>
                                <th scope="col" className="py-2"><span className="sr-only">Actions</span></th>
                            </tr>
                        </thead>
                        <tbody>
                            {members.map((m) => (
                                <tr key={m.user_id} className="border-t border-gray-100">
                                    <td className="py-2 pe-3">{m.email}{m.user_id === me.id && <span className="text-gray-400"> (you)</span>}</td>
                                    <td className="py-2 pe-3">
                                        {canManage ? (
                                            <Select aria-label={`Role of ${m.email}`} value={m.role}
                                                onChange={(e) => change(m.user_id, e.target.value as Role)}>
                                                {ROLES.filter((r) => r !== 'owner' || myRole === 'owner' || m.role === 'owner')
                                                    .map((r) => <option key={r} value={r}>{r}</option>)}
                                            </Select>
                                        ) : <Badge tone="neutral">{m.role}</Badge>}
                                    </td>
                                    <td className="py-2 pe-3 text-gray-500">{relativeTime(m.joined_at)}</td>
                                    <td className="py-2 text-end">
                                        {(canManage || m.user_id === me.id) && (
                                            <Button size="sm" variant="secondary" icon={Trash2} onClick={() => remove(m.user_id)}>
                                                {m.user_id === me.id ? 'Leave' : 'Remove'}
                                            </Button>
                                        )}
                                    </td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                </div>
            )}

            {canManage && (
                <form onSubmit={invite} className="mt-5 pt-5 border-t border-gray-200 flex flex-wrap items-end gap-3">
                    <Field label="Invite by email" className="flex-1 min-w-[14rem]">
                        <input name="email" type="email" required placeholder="colleague@company.com" className="input-custom" />
                    </Field>
                    <Field label="Role">
                        <Select name="role" defaultValue="builder">
                            {INVITABLE.map((r) => <option key={r} value={r}>{r}</option>)}
                        </Select>
                    </Field>
                    <Button type="submit" icon={UserPlus}>Send invitation</Button>
                </form>
            )}
        </Card>
    )
}

// ── API keys ───────────────────────────────────────────────────────
function ApiKeysCard() {
    const [keys, setKeys] = useState<ApiKey[] | null>(null)
    const [secret, setSecret] = useState<string | null>(null)
    const [error, setError] = useState('')
    const [reload, setReload] = useState(0)

    useEffect(() => {
        let cancelled = false
        apiKeyAPI.list()
            .then((k) => { if (!cancelled) setKeys(k) })
            .catch((err) => { if (!cancelled) setError(errorMessage(err, 'Could not load API keys.')) })
        return () => { cancelled = true }
    }, [reload])

    async function create(e: React.FormEvent<HTMLFormElement>) {
        e.preventDefault()
        const form = new FormData(e.currentTarget)
        const target = e.currentTarget
        const scopes = SCOPES.filter((s) => form.get(s) === 'on')
        setError('')
        if (scopes.length === 0) { setError('Pick at least one scope.'); return }
        try {
            const created = await apiKeyAPI.create(String(form.get('name') ?? ''), scopes)
            setSecret(created.secret)
            target.reset()
            setReload((k) => k + 1)
        } catch (err) { setError(errorMessage(err, 'Could not create the key.')) }
    }

    async function revoke(id: string) {
        setError('')
        try { await apiKeyAPI.revoke(id); setReload((k) => k + 1) }
        catch (err) { setError(errorMessage(err, 'Could not revoke the key.')) }
    }

    return (
        <Card>
            <CardHeader icon={KeyRound} title="API keys" subtitle="For the CLI, CI pipelines and other machines; bound to this organization" />
            {error && <Alert tone="error" className="mb-4">{error}</Alert>}
            {secret && (
                <Alert tone="success" title="Copy the key now" className="mb-4">
                    It will not be shown again.
                    <div className="mt-2 flex items-center gap-2">
                        <code className="font-mono text-[13px] break-all">{secret}</code>
                        <Button size="sm" variant="secondary" icon={Copy} onClick={() => navigator.clipboard?.writeText(secret)}>Copy</Button>
                    </div>
                </Alert>
            )}
            {!keys ? <LoadingState label="Loading keys…" /> : keys.length === 0 ? (
                <p className="text-[13px] text-gray-500 mb-2">No active keys.</p>
            ) : (
                <ul className="divide-y divide-gray-100 mb-2">
                    {keys.map((k) => (
                        <li key={k.id} className="py-2.5 flex flex-wrap items-center gap-3">
                            <span className="font-semibold text-[13.5px]">{k.name}</span>
                            <code className="font-mono text-[12px] text-gray-500">{k.prefix}…</code>
                            <span className="text-[12px] text-gray-500">{k.scopes.join(', ')}</span>
                            <span className="ms-auto text-[12px] text-gray-400">
                                {k.last_used_at ? `used ${relativeTime(k.last_used_at)}` : 'never used'}
                            </span>
                            <Button size="sm" variant="secondary" icon={Trash2} onClick={() => revoke(k.id)}>Revoke</Button>
                        </li>
                    ))}
                </ul>
            )}
            <form onSubmit={create} className="mt-4 pt-4 border-t border-gray-200 space-y-3">
                <Field label="Key name" required>
                    <input name="name" required maxLength={120} placeholder="github-actions" className="input-custom max-w-sm" />
                </Field>
                <fieldset>
                    <legend className="label-custom">Scopes</legend>
                    <div className="grid sm:grid-cols-3 gap-1.5">
                        {SCOPES.map((s) => (
                            <label key={s} className="flex items-center gap-2 text-[13px] text-gray-700">
                                <input type="checkbox" name={s} defaultChecked={s.endsWith(':read')} /> <code>{s}</code>
                            </label>
                        ))}
                    </div>
                </fieldset>
                <Button type="submit" icon={Plus}>Create key</Button>
            </form>
        </Card>
    )
}

// ── New organization ───────────────────────────────────────────────
function NewOrgCard() {
    const [error, setError] = useState('')
    const [busy, setBusy] = useState(false)

    async function create(e: React.FormEvent<HTMLFormElement>) {
        e.preventDefault()
        const form = new FormData(e.currentTarget)
        setBusy(true); setError('')
        try {
            const org = await orgAPI.create(String(form.get('name') ?? '').trim(), String(form.get('region')) as 'in' | 'eu' | 'us')
            session.setOrg(org.id)
            window.location.assign('/settings')
        } catch (err) {
            setError(errorMessage(err, 'Could not create the organization.'))
            setBusy(false)
        }
    }

    return (
        <Card>
            <CardHeader icon={Building2} title="New organization" subtitle="A separate workspace with its own members, data and keys" />
            {error && <Alert tone="error" className="mb-4">{error}</Alert>}
            <form onSubmit={create} className="flex flex-wrap items-end gap-3">
                <Field label="Name" className="flex-1 min-w-[14rem]" required>
                    <input name="name" required minLength={2} maxLength={120} placeholder="Acme Lending" className="input-custom" />
                </Field>
                <Field label="Data region" hint="Cannot be changed later">
                    <Select name="region" defaultValue="in">
                        <option value="in">India</option>
                        <option value="eu">European Union</option>
                        <option value="us">United States</option>
                    </Select>
                </Field>
                <Button type="submit" icon={Plus} loading={busy}>Create</Button>
            </form>
        </Card>
    )
}

export default function SettingsPage() {
    const [me, setMe] = useState<Me | null>(null)
    const [error, setError] = useState('')
    const [reload, setReload] = useState(0)

    useEffect(() => {
        let cancelled = false
        v1Auth.me()
            .then((m) => { if (!cancelled) setMe(m) })
            .catch((err) => { if (!cancelled) setError(errorMessage(err, 'Could not load your account.')) })
        return () => { cancelled = true }
    }, [reload])

    if (error) return <Alert tone="error">{error}</Alert>
    if (!me) return <Card><LoadingState label="Loading settings…" /></Card>

    const orgId = session.getOrg()
    const membership = me.memberships.find((m) => m.org_id === orgId)
    const canManage = membership?.role === 'owner' || membership?.role === 'admin'

    return (
        <div className="space-y-6">
            <PageHeader title="Settings" description={`Signed in as ${me.email}${membership ? ` · ${membership.org_name} (${membership.role})` : ''}`} />
            <SecurityCard me={me} onChanged={() => setReload((k) => k + 1)} />
            {membership && <MembersCard me={me} orgId={membership.org_id} myRole={membership.role} />}
            {membership && canManage && <ApiKeysCard />}
            <NewOrgCard />
        </div>
    )
}
