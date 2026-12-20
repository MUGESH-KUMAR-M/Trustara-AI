'use client'

import { useEffect, useMemo, useState } from 'react'
import {
    Building2, Check, Copy, KeyRound, Lock, Plus, ShieldCheck, Trash2, UserPlus, Users,
} from 'lucide-react'
import { Alert, Badge, Button, Card, CardHeader, Field, LoadingState, PageHeader } from '@/components/ui'
import Listbox, { type ListboxOption } from '@/components/ui/Listbox'
import { apiKeyAPI, orgAPI, v1Auth } from '@/lib/api'
import { session } from '@/lib/session'
import { errorMessage } from '@/lib/errors'
import { cn, relativeTime } from '@/lib/utils'
import type { ApiKey, InvitableRole, Me, Membership, Org, Role } from '@/lib/types'

// ── Vocabulary ─────────────────────────────────────────────────────
const ROLE_INFO: Record<Role, { label: string; description: string }> = {
    owner: { label: 'Owner', description: 'Everything, including billing and deleting the organization' },
    admin: { label: 'Admin', description: 'Manage members, API keys and settings; build and review' },
    builder: { label: 'Builder', description: 'Upload data, train models, run checks and issue notices' },
    reviewer: { label: 'Reviewer', description: 'Approve or reject runs and sign off evidence packs' },
    viewer: { label: 'Viewer', description: 'Read everything in the organization, change nothing' },
}

const SCOPE_GROUPS: { title: string; scopes: { id: string; label: string }[] }[] = [
    {
        title: 'Read',
        scopes: [
            { id: 'projects:read', label: 'Projects' },
            { id: 'runs:read', label: 'Evidence runs' },
            { id: 'ledger:read', label: 'Ledger' },
        ],
    },
    {
        title: 'Write',
        scopes: [
            { id: 'projects:write', label: 'Projects' },
            { id: 'datasets:write', label: 'Datasets' },
            { id: 'models:write', label: 'Models' },
            { id: 'runs:write', label: 'Start runs' },
            { id: 'notices:write', label: 'Notices' },
            { id: 'packs:write', label: 'Evidence packs' },
        ],
    },
]

const REGIONS: ListboxOption<'in' | 'eu' | 'us'>[] = [
    { value: 'in', label: 'India', description: 'Data stored and processed in India' },
    { value: 'eu', label: 'European Union', description: 'Data stored and processed in the EU' },
    { value: 'us', label: 'United States', description: 'Data stored and processed in the US' },
]

const LLM_MODES: ListboxOption<Org['llm_mode']>[] = [
    { value: 'off', label: 'Off', description: 'No language model is used; all text comes from templates' },
    { value: 'local_only', label: 'Local only', description: 'Only a model running inside this deployment' },
    { value: 'any', label: 'Any configured', description: 'Hosted providers allowed; only aggregates are ever sent' },
]

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

type Tab = 'security' | 'members' | 'keys' | 'organization'

function initials(text: string) {
    return text.split(/[@.\s_-]+/).filter(Boolean).slice(0, 2).map((p) => p[0]?.toUpperCase()).join('')
}

/** A button that asks once more before doing something destructive. */
function ConfirmButton({ label, confirmLabel, onConfirm, disabled, title }: {
    label: string; confirmLabel: string; onConfirm: () => void; disabled?: boolean; title?: string
}) {
    const [armed, setArmed] = useState(false)
    useEffect(() => {
        if (!armed) return
        const t = setTimeout(() => setArmed(false), 4000)
        return () => clearTimeout(t)
    }, [armed])
    return (
        <button
            type="button"
            title={title}
            disabled={disabled}
            onClick={() => (armed ? (setArmed(false), onConfirm()) : setArmed(true))}
            className={cn(
                'inline-flex items-center gap-1.5 h-8 px-3 rounded-lg border text-[12.5px] font-semibold transition-colors',
                armed ? 'bg-red-600 border-red-600 text-white hover:bg-red-700'
                    : 'bg-white border-gray-200 text-gray-600 hover:border-red-300 hover:text-red-600',
                disabled && 'opacity-50 cursor-not-allowed hover:border-gray-200 hover:text-gray-600',
            )}
        >
            <Trash2 size={13.5} strokeWidth={2.2} />
            {armed ? confirmLabel : label}
        </button>
    )
}

// ── Security ───────────────────────────────────────────────────────
function SecurityTab({ me, onChanged }: { me: Me; onChanged: () => void }) {
    const [enrol, setEnrol] = useState<{ otpauth_uri: string; secret: string } | null>(null)
    const [codes, setCodes] = useState<string[] | null>(null)
    const [code, setCode] = useState('')
    const [error, setError] = useState('')
    const [busy, setBusy] = useState(false)
    const [copied, setCopied] = useState(false)

    async function begin() {
        setBusy(true); setError('')
        try { setEnrol(await v1Auth.totpBegin()) } catch (err) { setError(errorMessage(err, 'Could not start set-up.')) }
        finally { setBusy(false) }
    }

    async function confirm(e: React.FormEvent) {
        e.preventDefault()
        if (!/^[0-9]{6}$/.test(code)) { setError('Enter the 6-digit code shown in your app.'); return }
        setBusy(true); setError('')
        try {
            setCodes((await v1Auth.totpConfirm(code)).recovery_codes)
            setEnrol(null); setCode('')
            onChanged()
        } catch (err) { setError(errorMessage(err, 'That code was not accepted.')) }
        finally { setBusy(false) }
    }

    return (
        <Card>
            <CardHeader icon={ShieldCheck} title="Two-factor authentication"
                subtitle="Ask for a code from an authenticator app at every sign-in"
                action={<Badge tone={me.mfa_enabled ? 'success' : 'warning'}>{me.mfa_enabled ? 'On' : 'Off'}</Badge>} />
            {error && <Alert tone="error" className="mb-4">{error}</Alert>}

            {codes && (
                <div className="mb-5 rounded-xl border border-green-200 bg-green-50 p-4">
                    <p className="text-[13.5px] font-bold text-green-800">Two-factor is on. Save these recovery codes.</p>
                    <p className="text-[12.5px] text-green-700 mt-0.5">Each works once if you lose your phone. They are not shown again.</p>
                    <div className="mt-3 grid grid-cols-2 sm:grid-cols-5 gap-2">
                        {codes.map((c) => (
                            <code key={c} className="rounded-md bg-white border border-green-200 px-2 py-1 text-center font-mono text-[12.5px]">{c}</code>
                        ))}
                    </div>
                    <Button size="sm" variant="secondary" icon={copied ? Check : Copy} className="mt-3"
                        onClick={() => { void navigator.clipboard?.writeText(codes.join('\n')); setCopied(true) }}>
                        {copied ? 'Copied' : 'Copy all'}
                    </Button>
                </div>
            )}

            {!me.mfa_enabled && !enrol && (
                <div className="flex flex-wrap items-center gap-4">
                    <p className="text-[13.5px] text-gray-600 flex-1 min-w-[16rem]">
                        Protects your account even if your password leaks. Works with Google Authenticator, 1Password, Authy and similar apps.
                    </p>
                    <Button icon={KeyRound} onClick={begin} loading={busy}>Set up two-factor</Button>
                </div>
            )}

            {me.mfa_enabled && !codes && (
                <p className="text-[13.5px] text-gray-600 flex items-center gap-2">
                    <Lock size={15} className="text-green-600" /> Your account asks for a code at every sign-in.
                </p>
            )}

            {enrol && (
                <ol className="space-y-5">
                    <li className="flex gap-3">
                        <span className="step-dot">1</span>
                        <div className="min-w-0 flex-1">
                            <p className="text-[13.5px] font-semibold text-gray-800">Add Trustara to your authenticator app</p>
                            <p className="text-[12.5px] text-gray-500">Choose &ldquo;enter a setup key&rdquo; and paste this key, or open the link on your phone.</p>
                            <div className="mt-2 flex flex-wrap items-center gap-2">
                                <code className="rounded-lg bg-gray-100 border border-gray-200 px-3 py-2 font-mono text-[14px] tracking-wider break-all">{enrol.secret}</code>
                                <Button size="sm" variant="secondary" icon={Copy} onClick={() => navigator.clipboard?.writeText(enrol.secret)}>Copy</Button>
                                <a href={enrol.otpauth_uri} className="text-[12.5px] font-semibold text-brand-600 hover:text-brand-700">Open in app</a>
                            </div>
                        </div>
                    </li>
                    <li className="flex gap-3">
                        <span className="step-dot">2</span>
                        <form onSubmit={confirm} className="flex flex-wrap items-end gap-3" noValidate>
                            <Field label="Enter the 6-digit code">
                                <input value={code} onChange={(e) => setCode(e.target.value.replace(/\D/g, '').slice(0, 6))}
                                    inputMode="numeric" autoComplete="one-time-code" autoFocus placeholder="123456"
                                    className="input-custom font-mono w-40 tracking-[0.3em]" />
                            </Field>
                            <Button type="submit" loading={busy} disabled={code.length !== 6}>Turn on</Button>
                            <Button type="button" variant="secondary" onClick={() => { setEnrol(null); setCode('') }}>Cancel</Button>
                        </form>
                    </li>
                </ol>
            )}
        </Card>
    )
}

// ── Members ────────────────────────────────────────────────────────
function MembersTab({ me, orgId, myRole }: { me: Me; orgId: string; myRole: Role }) {
    const [members, setMembers] = useState<Membership[] | null>(null)
    const [error, setError] = useState('')
    const [notice, setNotice] = useState('')
    const [reload, setReload] = useState(0)
    const [email, setEmail] = useState('')
    const [emailError, setEmailError] = useState('')
    const [inviteRole, setInviteRole] = useState<InvitableRole>('builder')
    const [sending, setSending] = useState(false)
    const canManage = myRole === 'owner' || myRole === 'admin'

    useEffect(() => {
        let cancelled = false
        orgAPI.members(orgId)
            .then((m) => { if (!cancelled) setMembers(m) })
            .catch((err) => { if (!cancelled) setError(errorMessage(err, 'Could not load members.')) })
        return () => { cancelled = true }
    }, [orgId, reload])

    const ownerCount = useMemo(() => (members ?? []).filter((m) => m.role === 'owner').length, [members])

    async function invite(e: React.FormEvent) {
        e.preventDefault()
        setNotice(''); setError('')
        const value = email.trim()
        if (!value) { setEmailError('Enter the email address of the person to invite.'); return }
        if (!EMAIL_RE.test(value)) { setEmailError('That does not look like an email address.'); return }
        if (members?.some((m) => m.email.toLowerCase() === value.toLowerCase())) {
            setEmailError('This person is already a member.'); return
        }
        setSending(true)
        try {
            const inv = await orgAPI.invite(orgId, value, inviteRole)
            setNotice(`Invitation sent to ${inv.email} as ${ROLE_INFO[inv.role].label}. The link expires ${relativeTime(inv.expires_at)}.`)
            setEmail('')
        } catch (err) { setError(errorMessage(err, 'Could not send the invitation.')) }
        finally { setSending(false) }
    }

    async function change(userId: string, role: Role) {
        setError(''); setNotice('')
        try { await orgAPI.changeRole(orgId, userId, role); setReload((k) => k + 1) }
        catch (err) { setError(errorMessage(err, 'Could not change the role.')) }
    }

    async function remove(m: Membership) {
        setError(''); setNotice('')
        try {
            await orgAPI.removeMember(orgId, m.user_id)
            if (m.user_id === me.id) { window.location.assign('/'); return }
            setNotice(`${m.email} was removed.`)
            setReload((k) => k + 1)
        } catch (err) { setError(errorMessage(err, 'Could not remove the member.')) }
    }

    const roleOptions = (m: Membership): ListboxOption<Role>[] =>
        (Object.keys(ROLE_INFO) as Role[]).map((r) => ({
            value: r,
            ...ROLE_INFO[r],
            // Only owners grant or take away the owner role
            disabled: (r === 'owner' || m.role === 'owner') && myRole !== 'owner',
        }))

    return (
        <div className="space-y-5">
            <Card>
                <CardHeader icon={Users} title="Members"
                    subtitle={members ? `${members.length} ${members.length === 1 ? 'person' : 'people'} in this organization` : 'People in this organization'} />
                {error && <Alert tone="error" className="mb-4">{error}</Alert>}
                {notice && <Alert tone="success" className="mb-4">{notice}</Alert>}
                {!members ? <LoadingState label="Loading members…" /> : (
                    <ul className="divide-y divide-gray-100">
                        {members.map((m) => {
                            const isMe = m.user_id === me.id
                            const soleOwner = m.role === 'owner' && ownerCount === 1
                            const canChange = canManage && !(soleOwner)
                            const canRemove = (canManage || isMe) && !soleOwner && !(m.role === 'owner' && myRole !== 'owner' && !isMe)
                            return (
                                <li key={m.user_id} className="flex flex-wrap items-center gap-3 py-3">
                                    <span className="w-9 h-9 shrink-0 rounded-full gradient-primary text-white text-[12px] font-bold flex items-center justify-center">
                                        {initials(m.email)}
                                    </span>
                                    <span className="min-w-0 flex-1">
                                        <span className="block text-[13.5px] font-semibold text-gray-900 truncate">
                                            {m.email}{isMe && <span className="ms-1.5 text-[11px] font-bold text-brand-600 bg-brand-50 rounded px-1.5 py-0.5">You</span>}
                                        </span>
                                        <span className="block text-[11.5px] text-gray-400">Joined {relativeTime(m.joined_at)}</span>
                                    </span>
                                    <div className="w-44">
                                        {canChange ? (
                                            <Listbox size="sm" align="end" label={`Role of ${m.email}`} value={m.role}
                                                options={roleOptions(m)} onChange={(r) => change(m.user_id, r)} />
                                        ) : (
                                            <span title={soleOwner ? 'The only owner; promote someone else to owner first' : undefined}
                                                className="inline-flex h-8 items-center gap-1.5 rounded-lg bg-gray-100 px-2.5 text-[12.5px] font-semibold text-gray-700">
                                                {soleOwner && <Lock size={12} className="text-gray-400" />}{ROLE_INFO[m.role].label}
                                            </span>
                                        )}
                                    </div>
                                    <div className="w-36 text-end">
                                        {canRemove ? (
                                            <ConfirmButton label={isMe ? 'Leave' : 'Remove'} confirmLabel={isMe ? 'Confirm leave' : 'Confirm remove'}
                                                onConfirm={() => remove(m)} />
                                        ) : soleOwner && isMe ? (
                                            <span className="text-[11.5px] text-gray-400">Only owner</span>
                                        ) : null}
                                    </div>
                                </li>
                            )
                        })}
                    </ul>
                )}
            </Card>

            {canManage && (
                <Card>
                    <CardHeader icon={UserPlus} title="Invite someone" subtitle="They get an email link that is valid for 7 days" />
                    <form onSubmit={invite} noValidate className="grid gap-3 md:grid-cols-[1fr_13rem_auto] md:items-start">
                        <div>
                            <label htmlFor="invite-email" className="label-custom">Email address</label>
                            <input id="invite-email" type="email" value={email} autoComplete="off"
                                onChange={(e) => { setEmail(e.target.value); setEmailError('') }}
                                aria-invalid={Boolean(emailError)} aria-describedby={emailError ? 'invite-email-error' : undefined}
                                placeholder="colleague@company.com"
                                className={cn('input-custom', emailError && 'border-red-400 focus:border-red-500')} />
                            {emailError && <p id="invite-email-error" className="mt-1.5 text-[12px] font-medium text-red-600">{emailError}</p>}
                        </div>
                        <div>
                            <span className="label-custom">Role</span>
                            <Listbox label="Role for the invited person" value={inviteRole}
                                options={(Object.keys(ROLE_INFO) as Role[]).filter((r) => r !== 'owner')
                                    .map((r) => ({ value: r as InvitableRole, ...ROLE_INFO[r] }))}
                                onChange={setInviteRole} />
                        </div>
                        <div className="md:pt-[1.6rem]">
                            <Button type="submit" icon={UserPlus} loading={sending} className="w-full md:w-auto">Send invitation</Button>
                        </div>
                    </form>
                    <p className="mt-3 text-[12px] text-gray-500">{ROLE_INFO[inviteRole].label}: {ROLE_INFO[inviteRole].description}.</p>
                </Card>
            )}
        </div>
    )
}

// ── API keys ───────────────────────────────────────────────────────
function KeysTab() {
    const [keys, setKeys] = useState<ApiKey[] | null>(null)
    const [secret, setSecret] = useState<string | null>(null)
    const [copied, setCopied] = useState(false)
    const [error, setError] = useState('')
    const [reload, setReload] = useState(0)
    const [name, setName] = useState('')
    const [scopes, setScopes] = useState<Set<string>>(new Set(['projects:read', 'runs:read']))
    const [busy, setBusy] = useState(false)

    useEffect(() => {
        let cancelled = false
        apiKeyAPI.list()
            .then((k) => { if (!cancelled) setKeys(k) })
            .catch((err) => { if (!cancelled) setError(errorMessage(err, 'Could not load API keys.')) })
        return () => { cancelled = true }
    }, [reload])

    const toggle = (id: string) => setScopes((s) => {
        const next = new Set(s)
        if (next.has(id)) next.delete(id)
        else next.add(id)
        return next
    })

    async function create(e: React.FormEvent) {
        e.preventDefault()
        setError('')
        if (!name.trim()) { setError('Give the key a name so you can recognise it later.'); return }
        if (scopes.size === 0) { setError('Pick at least one permission.'); return }
        setBusy(true)
        try {
            const created = await apiKeyAPI.create(name.trim(), [...scopes])
            setSecret(created.secret); setCopied(false); setName('')
            setReload((k) => k + 1)
        } catch (err) { setError(errorMessage(err, 'Could not create the key.')) }
        finally { setBusy(false) }
    }

    async function revoke(id: string) {
        setError('')
        try { await apiKeyAPI.revoke(id); setReload((k) => k + 1) }
        catch (err) { setError(errorMessage(err, 'Could not revoke the key.')) }
    }

    return (
        <div className="space-y-5">
            {secret && (
                <div className="rounded-xl border border-amber-300 bg-amber-50 p-4">
                    <p className="text-[13.5px] font-bold text-amber-900">Copy your new key now — it is shown only once</p>
                    <div className="mt-2 flex flex-wrap items-center gap-2">
                        <code className="rounded-lg bg-white border border-amber-200 px-3 py-2 font-mono text-[13px] break-all">{secret}</code>
                        <Button size="sm" icon={copied ? Check : Copy}
                            onClick={() => { void navigator.clipboard?.writeText(secret); setCopied(true) }}>
                            {copied ? 'Copied' : 'Copy'}
                        </Button>
                        <Button size="sm" variant="secondary" onClick={() => setSecret(null)}>Done</Button>
                    </div>
                </div>
            )}

            <Card>
                <CardHeader icon={KeyRound} title="Active keys" subtitle="Used by the CLI, CI pipelines and other machines. Each key belongs to this organization only." />
                {!keys ? <LoadingState label="Loading keys…" /> : keys.length === 0 ? (
                    <p className="text-[13px] text-gray-500 py-2">No active keys yet. Create one below.</p>
                ) : (
                    <ul className="divide-y divide-gray-100">
                        {keys.map((k) => (
                            <li key={k.id} className="py-3 flex flex-wrap items-center gap-x-4 gap-y-1.5">
                                <span className="min-w-0 flex-1">
                                    <span className="block text-[13.5px] font-semibold text-gray-900">{k.name}</span>
                                    <span className="block text-[11.5px] text-gray-400">
                                        <code className="font-mono">{k.prefix}…</code> · created {relativeTime(k.created_at)} ·{' '}
                                        {k.last_used_at ? `last used ${relativeTime(k.last_used_at)}` : 'never used'}
                                    </span>
                                </span>
                                <span className="flex flex-wrap gap-1">
                                    {k.scopes.map((s) => <span key={s} className="rounded bg-gray-100 px-1.5 py-0.5 font-mono text-[11px] text-gray-600">{s}</span>)}
                                </span>
                                <ConfirmButton label="Revoke" confirmLabel="Confirm revoke" onConfirm={() => revoke(k.id)} />
                            </li>
                        ))}
                    </ul>
                )}
            </Card>

            <Card>
                <CardHeader icon={Plus} title="Create a key" subtitle="Grant only what the machine needs. A key never has more access than your own role." />
                {error && <Alert tone="error" className="mb-4">{error}</Alert>}
                <form onSubmit={create} noValidate className="space-y-4">
                    <div className="max-w-sm">
                        <label htmlFor="key-name" className="label-custom">Name</label>
                        <input id="key-name" value={name} onChange={(e) => setName(e.target.value)} maxLength={120}
                            placeholder="e.g. github-actions" className="input-custom" />
                    </div>
                    {SCOPE_GROUPS.map((g) => (
                        <fieldset key={g.title}>
                            <legend className="label-custom">{g.title} access</legend>
                            <div className="flex flex-wrap gap-2">
                                {g.scopes.map((s) => {
                                    const on = scopes.has(s.id)
                                    return (
                                        <button key={s.id} type="button" role="switch" aria-checked={on} onClick={() => toggle(s.id)}
                                            className={cn(
                                                'inline-flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-[12.5px] font-semibold transition-colors',
                                                on ? 'bg-brand-600 border-brand-600 text-white' : 'bg-white border-gray-200 text-gray-600 hover:border-gray-300',
                                            )}>
                                            {on && <Check size={13} strokeWidth={2.8} />}{s.label}
                                            <span className={cn('font-mono text-[10.5px]', on ? 'text-white/70' : 'text-gray-400')}>{s.id}</span>
                                        </button>
                                    )
                                })}
                            </div>
                        </fieldset>
                    ))}
                    <Button type="submit" icon={Plus} loading={busy}>Create key</Button>
                </form>
            </Card>
        </div>
    )
}

// ── Organization ───────────────────────────────────────────────────
function OrganizationTab({ orgId, myRole }: { orgId: string; myRole: Role }) {
    const [org, setOrg] = useState<Org | null>(null)
    const [draft, setDraft] = useState<{ name: string; llm_mode: Org['llm_mode']; retention_days: number } | null>(null)
    const [error, setError] = useState('')
    const [saved, setSaved] = useState(false)
    const [busy, setBusy] = useState(false)
    const [newName, setNewName] = useState('')
    const [newRegion, setNewRegion] = useState<'in' | 'eu' | 'us'>('in')
    const [newError, setNewError] = useState('')
    const canManage = myRole === 'owner' || myRole === 'admin'

    useEffect(() => {
        let cancelled = false
        orgAPI.list()
            .then((list) => {
                if (cancelled) return
                const o = list.find((x) => x.id === orgId) ?? null
                setOrg(o)
                if (o) setDraft({ name: o.name, llm_mode: o.llm_mode, retention_days: o.retention_days })
            })
            .catch((err) => { if (!cancelled) setError(errorMessage(err, 'Could not load the organization.')) })
        return () => { cancelled = true }
    }, [orgId])

    const dirty = org && draft && (draft.name !== org.name || draft.llm_mode !== org.llm_mode || draft.retention_days !== org.retention_days)

    async function save(e: React.FormEvent) {
        e.preventDefault()
        if (!draft) return
        if (draft.name.trim().length < 2) { setError('The name needs at least 2 characters.'); return }
        if (draft.retention_days < 30 || draft.retention_days > 3650) { setError('Retention must be between 30 and 3650 days.'); return }
        setBusy(true); setError(''); setSaved(false)
        try {
            const o = await orgAPI.update(orgId, { ...draft, name: draft.name.trim() })
            setOrg(o); setSaved(true)
        } catch (err) { setError(errorMessage(err, 'Could not save.')) }
        finally { setBusy(false) }
    }

    async function createOrg(e: React.FormEvent) {
        e.preventDefault()
        if (newName.trim().length < 2) { setNewError('The name needs at least 2 characters.'); return }
        setNewError('')
        try {
            const created = await orgAPI.create(newName.trim(), newRegion)
            session.setOrg(created.id)
            window.location.assign('/settings')
        } catch (err) { setNewError(errorMessage(err, 'Could not create the organization.')) }
    }

    return (
        <div className="space-y-5">
            <Card>
                <CardHeader icon={Building2} title="This organization"
                    action={org ? <Badge tone="info">{org.plan} plan</Badge> : undefined}
                    subtitle={org ? `Data region: ${REGIONS.find((r) => r.value === org.region)?.label} · created ${relativeTime(org.created_at)}` : undefined} />
                {error && <Alert tone="error" className="mb-4">{error}</Alert>}
                {saved && !dirty && <Alert tone="success" className="mb-4">Saved.</Alert>}
                {!draft ? <LoadingState label="Loading…" /> : (
                    <form onSubmit={save} noValidate className="grid gap-4 md:grid-cols-2">
                        <div className="md:col-span-2 max-w-lg">
                            <label htmlFor="org-name" className="label-custom">Name</label>
                            <input id="org-name" value={draft.name} disabled={!canManage} maxLength={120}
                                onChange={(e) => { setDraft({ ...draft, name: e.target.value }); setSaved(false) }} className="input-custom" />
                        </div>
                        <div>
                            <span className="label-custom">Language model use</span>
                            <Listbox label="Language model use" value={draft.llm_mode} options={LLM_MODES} disabled={!canManage}
                                onChange={(v) => { setDraft({ ...draft, llm_mode: v }); setSaved(false) }} />
                        </div>
                        <div>
                            <label htmlFor="org-retention" className="label-custom">Keep evidence for (days)</label>
                            <input id="org-retention" type="number" min={30} max={3650} value={draft.retention_days} disabled={!canManage}
                                onChange={(e) => { setDraft({ ...draft, retention_days: Number(e.target.value) }); setSaved(false) }}
                                className="input-custom w-40" />
                        </div>
                        {canManage && (
                            <div className="md:col-span-2">
                                <Button type="submit" loading={busy} disabled={!dirty}>Save changes</Button>
                            </div>
                        )}
                    </form>
                )}
            </Card>

            <Card>
                <CardHeader icon={Plus} title="New organization" subtitle="A separate workspace with its own members, data and keys. You become its owner." />
                <form onSubmit={createOrg} noValidate className="grid gap-3 md:grid-cols-[1fr_15rem_auto] md:items-start">
                    <div>
                        <label htmlFor="new-org-name" className="label-custom">Name</label>
                        <input id="new-org-name" value={newName} onChange={(e) => { setNewName(e.target.value); setNewError('') }}
                            maxLength={120} placeholder="Acme Lending"
                            className={cn('input-custom', newError && 'border-red-400')} aria-invalid={Boolean(newError)} />
                        {newError && <p className="mt-1.5 text-[12px] font-medium text-red-600">{newError}</p>}
                    </div>
                    <div>
                        <span className="label-custom">Data region</span>
                        <Listbox label="Data region" value={newRegion} options={REGIONS} onChange={setNewRegion} />
                        <p className="mt-1 text-[11.5px] text-gray-400">Cannot be changed later</p>
                    </div>
                    <div className="md:pt-[1.6rem]">
                        <Button type="submit" icon={Plus} className="w-full md:w-auto">Create</Button>
                    </div>
                </form>
            </Card>
        </div>
    )
}

// ── Page ───────────────────────────────────────────────────────────
export default function SettingsPage() {
    const [me, setMe] = useState<Me | null>(null)
    const [error, setError] = useState('')
    const [reload, setReload] = useState(0)
    const [tab, setTab] = useState<Tab>('security')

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
    const membership = me.memberships.find((m) => m.org_id === orgId) ?? me.memberships[0]
    const canManage = membership?.role === 'owner' || membership?.role === 'admin'

    const tabs: { id: Tab; label: string; icon: typeof ShieldCheck; show: boolean }[] = [
        { id: 'security', label: 'Security', icon: ShieldCheck, show: true },
        { id: 'members', label: 'Members', icon: Users, show: Boolean(membership) },
        { id: 'keys', label: 'API keys', icon: KeyRound, show: Boolean(membership) && canManage },
        { id: 'organization', label: 'Organization', icon: Building2, show: Boolean(membership) },
    ]
    const visible = tabs.filter((t) => t.show)
    const current = visible.some((t) => t.id === tab) ? tab : 'security'

    return (
        <div className="space-y-6">
            <PageHeader title="Settings"
                description={`${me.email}${membership ? ` · ${membership.org_name} · ${ROLE_INFO[membership.role].label}` : ''}`} />

            <div role="tablist" aria-label="Settings sections" className="flex gap-1 border-b border-gray-200 overflow-x-auto">
                {visible.map((t) => (
                    <button key={t.id} role="tab" type="button" aria-selected={current === t.id} onClick={() => setTab(t.id)}
                        className={cn(
                            'inline-flex items-center gap-2 px-4 py-2.5 -mb-px border-b-2 text-[13.5px] font-semibold whitespace-nowrap transition-colors',
                            current === t.id ? 'border-brand-600 text-brand-700' : 'border-transparent text-gray-500 hover:text-gray-800',
                        )}>
                        <t.icon size={15} strokeWidth={2.2} />{t.label}
                    </button>
                ))}
            </div>

            <div role="tabpanel" className="max-w-4xl">
                {current === 'security' && <SecurityTab me={me} onChanged={() => setReload((k) => k + 1)} />}
                {current === 'members' && membership && <MembersTab me={me} orgId={membership.org_id} myRole={membership.role} />}
                {current === 'keys' && membership && <KeysTab />}
                {current === 'organization' && membership && <OrganizationTab orgId={membership.org_id} myRole={membership.role} />}
            </div>
        </div>
    )
}
