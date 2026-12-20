'use client'

import { Suspense, useEffect, useState } from 'react'
import Link from 'next/link'
import { useSearchParams } from 'next/navigation'
import { Building2 } from 'lucide-react'
import { Alert, Button, Card, CardHeader, LoadingState } from '@/components/ui'
import { orgAPI } from '@/lib/api'
import { session } from '@/lib/session'
import { errorMessage } from '@/lib/errors'
import type { Membership } from '@/lib/types'

function Accept() {
    const token = useSearchParams().get('token')
    const [result, setResult] = useState<{ joined?: Membership; error?: string } | null>(null)

    useEffect(() => {
        if (!token) return
        let cancelled = false
        orgAPI.acceptInvitation(token)
            .then((m) => {
                if (cancelled) return
                session.setOrg(m.org_id)
                setResult({ joined: m })
            })
            .catch((err) => { if (!cancelled) setResult({ error: errorMessage(err, 'Could not accept the invitation.') }) })
        return () => { cancelled = true }
    }, [token])

    if (!token) return <Alert tone="error">This invitation link is missing its token.</Alert>
    if (!result) return <LoadingState label="Joining the organization…" />
    if (result.error) return <Alert tone="error">{result.error}</Alert>
    return (
        <div className="space-y-4">
            <Alert tone="success" title="You're in">
                You joined <strong>{result.joined?.org_name}</strong> as <strong>{result.joined?.role}</strong>.
            </Alert>
            <Link href="/" onClick={() => window.location.assign('/')}><Button>Open the workspace</Button></Link>
        </div>
    )
}

export default function AcceptInvitationPage() {
    return (
        <Card className="max-w-xl">
            <CardHeader icon={Building2} title="Invitation" subtitle="Join an organization on Trustara" />
            <Suspense fallback={<LoadingState label="Loading…" />}>
                <Accept />
            </Suspense>
        </Card>
    )
}
