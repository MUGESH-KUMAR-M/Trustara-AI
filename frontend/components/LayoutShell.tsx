'use client'

import { useEffect, useRef, useState } from 'react'
import { usePathname, useRouter } from 'next/navigation'
import Link from 'next/link'
import {
    Building2, Check, ChevronDown, ChevronRight, Folder, Loader2, LogOut,
    Menu, Plus, Settings, User as UserIcon,
} from 'lucide-react'
import Sidebar, { NAV_GROUPS } from './Sidebar'
import { auth } from '@/lib/auth'
import type { Me, Project } from '@/lib/types'
import { projectsV1, v1Auth } from '@/lib/api'
import { session } from '@/lib/session'
import { cn } from '@/lib/utils'

const PUBLIC_ROUTES = ['/login', '/register', '/verify-email', '/reset-password']


/** Flat lookup of href → { name, group } for the breadcrumb. */
const ROUTE_INDEX: Record<string, { name: string; group: string }> = Object.fromEntries(
    NAV_GROUPS.flatMap((g) => g.items.map((i) => [i.href, { name: i.name, group: g.label }])),
)

export default function LayoutShell({ children }: { children: React.ReactNode }) {
    // The shell only renders client-side (see the authState gate), so reading
    // localStorage in the initializer cannot cause a hydration mismatch.
    const [isSidebarOpen, setIsSidebarOpen] = useState(
        () => typeof window === 'undefined' || localStorage.getItem('sidebar_collapsed') !== '1',
    )
    const [scrolled, setScrolled] = useState(false)
    const [mobileOpen, setMobileOpen] = useState(false)
    const [projects, setProjects] = useState<Project[]>([])
    const [activeProject, setActiveProject] = useState<Project | null>(null)
    const [user, setUser] = useState<Me | null>(null)
    const [sessionState, setSessionState] = useState<'checking' | 'authed'>('checking')
    const [activeOrgId, setActiveOrgId] = useState<string | null>(null)
    const [showProjectDropdown, setShowProjectDropdown] = useState(false)
    const [showUserDropdown, setShowUserDropdown] = useState(false)
    const pathname = usePathname()
    const router = useRouter()
    const isPublic = PUBLIC_ROUTES.includes(pathname)

    /** 'checking' blocks render so protected content never flashes to a visitor. */
    const authState: 'checking' | 'authed' | 'public' = isPublic ? 'public' : sessionState

    // Close the mobile drawer on navigation (state adjusted during render).
    const [lastPath, setLastPath] = useState(pathname)
    if (lastPath !== pathname) {
        setLastPath(pathname)
        setMobileOpen(false)
    }

    const projectRef = useRef<HTMLDivElement>(null)
    const userRef = useRef<HTMLDivElement>(null)


    /* ── Route guard: the session cookie is HttpOnly, so ask the API ── */
    useEffect(() => {
        if (isPublic) return
        let cancelled = false
        v1Auth.me()
            .then((me) => {
                if (cancelled) return
                const current = session.getOrg()
                const org = me.memberships.some((m) => m.org_id === current) ? current : (me.memberships[0]?.org_id ?? null)
                session.setOrg(org)
                setActiveOrgId(org)
                setUser(me)
                setSessionState('authed')
            })
            .catch(() => {
                if (!cancelled) router.replace(`/login?next=${encodeURIComponent(window.location.pathname)}`)
            })
        return () => { cancelled = true }
    }, [isPublic, router])

    useEffect(() => {
        if (authState !== 'authed') return
        let cancelled = false
        projectsV1.list()
            .then((list) => {
                if (cancelled) return
                // project_id = the /v1 id; the legacy mirror id travels alongside (bridge period)
                const data: Project[] = list.map((p) => ({
                    project_id: p.id, name: p.name, description: p.description, created_at: p.created_at,
                    legacy_project_id: p.legacy_project_id,
                }))
                setProjects(data)
                const saved = localStorage.getItem('active_core_project_id')
                const active = data.find((p) => p.project_id === saved) ?? data[0] ?? null
                if (active) {
                    localStorage.setItem('active_core_project_id', active.project_id)
                    if (active.legacy_project_id) localStorage.setItem('active_project_id', active.legacy_project_id)
                }
                setActiveProject(active)
            })
            .catch(() => {})
        return () => { cancelled = true }
    }, [authState])

    /* ── Ctrl/Cmd+B toggles the rail, matching editor convention ── */
    useEffect(() => {
        if (authState !== 'authed') return
        const onKey = (e: KeyboardEvent) => {
            if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'b') {
                e.preventDefault()
                setIsSidebarOpen((v) => !v)
            }
        }
        window.addEventListener('keydown', onKey)
        return () => window.removeEventListener('keydown', onKey)
    }, [authState])

    /* ── Dismiss dropdowns ── */
    useEffect(() => {
        const onClick = (e: MouseEvent) => {
            const t = e.target as Node
            if (projectRef.current && !projectRef.current.contains(t)) setShowProjectDropdown(false)
            if (userRef.current && !userRef.current.contains(t)) setShowUserDropdown(false)
        }
        const onKey = (e: KeyboardEvent) => {
            if (e.key === 'Escape') { setShowProjectDropdown(false); setShowUserDropdown(false) }
        }
        document.addEventListener('mousedown', onClick)
        document.addEventListener('keydown', onKey)
        return () => {
            document.removeEventListener('mousedown', onClick)
            document.removeEventListener('keydown', onKey)
        }
    }, [])

    /* ── Persist the rail's collapsed state across reloads ── */
    useEffect(() => {
        localStorage.setItem('sidebar_collapsed', isSidebarOpen ? '0' : '1')
    }, [isSidebarOpen])

    /* ── The header only earns a shadow once content sits behind it ── */
    useEffect(() => {
        const onScroll = () => setScrolled(window.scrollY > 8)
        onScroll()
        window.addEventListener('scroll', onScroll, { passive: true })
        return () => window.removeEventListener('scroll', onScroll)
    }, [])

    const crumb = ROUTE_INDEX[pathname]

    if (isPublic) return <>{children}</>

    if (authState !== 'authed') {
        return (
            <div className="min-h-screen flex items-center justify-center bg-gray-50">
                <Loader2 size={26} className="animate-spin text-brand-500" />
            </div>
        )
    }

    const handleSelectProject = (project: Project) => {
        localStorage.setItem('active_core_project_id', project.project_id)
        if (project.legacy_project_id) localStorage.setItem('active_project_id', project.legacy_project_id)
        setActiveProject(project)
        setShowProjectDropdown(false)
        window.location.reload()          // pages read the active project when they mount
    }

    const initials = (user?.full_name || user?.email || '?')
        .split(/[\s@.]+/).filter(Boolean).slice(0, 2)
        .map((s) => s[0]?.toUpperCase()).join('')

    return (
        <div className="min-h-screen bg-gray-50">
            <Sidebar
                isOpen={isSidebarOpen}
                setIsOpen={setIsSidebarOpen}
                mobileOpen={mobileOpen}
                onMobileClose={() => setMobileOpen(false)}
            />

            {/* ══ Top bar ══════════════════════════════════════════ */}
            <header className={cn(
                'fixed top-0 right-0 left-0 h-16 z-30 border-b',
                'bg-white/80 backdrop-blur-xl supports-[backdrop-filter]:bg-white/65',
                'transition-[padding,box-shadow,border-color] duration-300 ease-out',
                scrolled ? 'border-gray-200 shadow-sm' : 'border-transparent',
                isSidebarOpen ? 'lg:pl-64' : 'lg:pl-20',
            )}>
                <div className="h-full px-4 sm:px-6 flex items-center gap-3">
                    <button
                        onClick={() => setMobileOpen(true)}
                        aria-label="Open navigation"
                        className="lg:hidden w-9 h-9 shrink-0 flex items-center justify-center rounded-lg text-gray-500 hover:bg-gray-100 hover:text-gray-900 transition-colors"
                    >
                        <Menu size={19} />
                    </button>

                    {/* ── Project switcher ── */}
                    <div className="relative min-w-0 shrink-0" ref={projectRef}>
                        <button
                            onClick={() => setShowProjectDropdown((v) => !v)}
                            aria-haspopup="listbox"
                            aria-expanded={showProjectDropdown}
                            className={cn(
                                'flex items-center gap-2 max-w-[42vw] sm:max-w-[15rem] px-3 py-1.5 rounded-lg border transition-colors',
                                showProjectDropdown
                                    ? 'bg-white border-brand-300 shadow-sm'
                                    : 'bg-gray-100 border-gray-200 hover:border-gray-300',
                            )}
                        >
                            <Folder size={15} className="text-gray-400 shrink-0" strokeWidth={2.2} />
                            <span className="text-[13px] font-semibold text-gray-800 truncate">
                                {activeProject?.name || 'Select project'}
                            </span>
                            <ChevronDown
                                size={14}
                                className={cn(
                                    'text-gray-400 shrink-0 transition-transform duration-200',
                                    showProjectDropdown && 'rotate-180',
                                )}
                            />
                        </button>

                        {showProjectDropdown && (
                            <div
                                role="listbox"
                                className="absolute top-full left-0 mt-2 w-72 bg-white border border-gray-200 rounded-xl shadow-xl z-50 overflow-hidden scale-in origin-top-left"
                            >
                                <div className="max-h-64 overflow-y-auto py-1.5">
                                    {projects.length === 0 ? (
                                        <p className="px-3 py-4 text-[13px] text-gray-400 text-center">
                                            No projects yet.
                                        </p>
                                    ) : (
                                        projects.map((p) => {
                                            const active = activeProject?.project_id === p.project_id
                                            return (
                                                <button
                                                    key={p.project_id}
                                                    role="option"
                                                    aria-selected={active}
                                                    onClick={() => handleSelectProject(p)}
                                                    className={cn(
                                                        'w-full flex items-center gap-2 px-3 py-2 text-left text-[13px] transition-colors',
                                                        active
                                                            ? 'bg-brand-50 text-brand-700 font-semibold'
                                                            : 'text-gray-600 hover:bg-gray-100',
                                                    )}
                                                >
                                                    <span className="flex-1 truncate">{p.name}</span>
                                                    {active && (
                                                        <Check size={14} strokeWidth={2.8} className="shrink-0" />
                                                    )}
                                                </button>
                                            )
                                        })
                                    )}
                                </div>

                                <div className="border-t border-gray-200">
                                    <button
                                        onClick={() => { setShowProjectDropdown(false); router.push('/projects') }}
                                        className="w-full flex items-center gap-2 px-3 py-2.5 text-left text-[13px] font-semibold text-brand-600 hover:bg-brand-50 transition-colors"
                                    >
                                        <Plus size={15} strokeWidth={2.4} />
                                        Manage projects
                                    </button>
                                </div>
                            </div>
                        )}
                    </div>

                    {/* ── Breadcrumb ── */}
                    {crumb && (
                        <nav aria-label="Breadcrumb" className="hidden md:flex items-center gap-1.5 min-w-0">
                            <ChevronRight size={14} className="shrink-0 text-gray-300" />
                            <span className="text-[12.5px] text-gray-400 shrink-0">{crumb.group}</span>
                            <ChevronRight size={14} className="shrink-0 text-gray-300" />
                            <span className="text-[13px] font-semibold text-gray-800 truncate">
                                {crumb.name}
                            </span>
                        </nav>
                    )}

                    {/* ── Right cluster ── */}
                    <div className="ml-auto flex items-center gap-1.5 sm:gap-2 shrink-0">
                        <div className="hidden sm:block h-5 w-px bg-gray-200 mx-0.5" />

                        {/* ── User menu ── */}
                        <div className="relative" ref={userRef}>
                            <button
                                onClick={() => setShowUserDropdown((v) => !v)}
                                aria-haspopup="menu"
                                aria-expanded={showUserDropdown}
                                className="flex items-center gap-2 pl-1 pr-1.5 sm:pr-2 py-1 rounded-full hover:bg-gray-100 transition-colors"
                            >
                                <span className="w-8 h-8 rounded-full gradient-primary flex items-center justify-center text-white text-[11px] font-bold shadow-sm">
                                    {initials || <UserIcon size={14} />}
                                </span>
                                <span className="hidden md:block text-[13px] font-semibold text-gray-800 max-w-[8rem] truncate">
                                    {user?.full_name || user?.email || '…'}
                                </span>
                                <ChevronDown
                                    size={14}
                                    className={cn(
                                        'hidden md:block text-gray-400 transition-transform duration-200',
                                        showUserDropdown && 'rotate-180',
                                    )}
                                />
                            </button>

                            {showUserDropdown && (
                                <div
                                    role="menu"
                                    className="absolute top-full right-0 mt-2 w-64 bg-white border border-gray-200 rounded-xl shadow-xl z-50 py-2 scale-in origin-top-right"
                                >
                                    <div className="flex items-center gap-3 px-4 pb-3 mb-2 border-b border-gray-200">
                                        <span className="w-10 h-10 shrink-0 rounded-full gradient-primary flex items-center justify-center text-white text-[13px] font-bold">
                                            {initials || <UserIcon size={16} />}
                                        </span>
                                        <span className="min-w-0">
                                            <span className="block text-[13.5px] font-bold text-gray-900 truncate">
                                                {user?.full_name || 'Account'}
                                            </span>
                                            <span className="block text-[11.5px] text-gray-500 font-mono truncate mt-0.5">
                                                {user?.email}
                                            </span>
                                        </span>
                                    </div>

                                    {user && user.memberships.length > 0 && (
                                        <div className="px-2 pb-2 mb-2 border-b border-gray-200">
                                            <p className="px-2 pb-1 text-[10px] font-bold uppercase tracking-[0.12em] text-gray-400">
                                                Organization
                                            </p>
                                            {user.memberships.map((m) => (
                                                <button
                                                    key={m.org_id}
                                                    role="menuitemradio"
                                                    aria-checked={m.org_id === activeOrgId}
                                                    onClick={() => {
                                                        session.setOrg(m.org_id)
                                                        window.location.reload()      // refetch everything in the new org
                                                    }}
                                                    className="w-full flex items-center gap-2 px-2 py-1.5 rounded-lg text-start text-[13px] text-gray-700 hover:bg-gray-100"
                                                >
                                                    <Building2 size={14} className="shrink-0 text-gray-400" />
                                                    <span className="min-w-0 flex-1 truncate">{m.org_name ?? m.org_id}</span>
                                                    <span className="text-[10.5px] text-gray-400">{m.role}</span>
                                                    {m.org_id === activeOrgId && <Check size={13} className="text-brand-600" />}
                                                </button>
                                            ))}
                                        </div>
                                    )}

                                    <Link
                                        href="/settings"
                                        role="menuitem"
                                        onClick={() => setShowUserDropdown(false)}
                                        className="w-full flex items-center gap-2.5 px-4 py-2 text-[13px] font-medium text-gray-600 hover:bg-gray-100 transition-colors"
                                    >
                                        <Settings size={15} strokeWidth={2.1} />
                                        Settings
                                    </Link>

                                    <Link
                                        href="/projects"
                                        role="menuitem"
                                        onClick={() => setShowUserDropdown(false)}
                                        className="w-full flex items-center gap-2.5 px-4 py-2 text-[13px] font-medium text-gray-600 hover:bg-gray-100 transition-colors"
                                    >
                                        <Folder size={15} strokeWidth={2.1} />
                                        Projects
                                    </Link>

                                    <div className="mt-2 pt-2 border-t border-gray-200">
                                        <button
                                            role="menuitem"
                                            onClick={() => auth.logout()}
                                            className="w-full flex items-center gap-2.5 px-4 py-2 text-left text-[13px] font-semibold text-red-600 hover:bg-red-50 transition-colors"
                                        >
                                            <LogOut size={15} strokeWidth={2.2} />
                                            Sign out
                                        </button>
                                    </div>
                                </div>
                            )}
                        </div>
                    </div>
                </div>
            </header>

            {/* ══ Content ══════════════════════════════════════════ */}
            <main className={cn(
                'min-w-0 transition-[padding] duration-300 ease-out',
                isSidebarOpen ? 'lg:pl-64' : 'lg:pl-20',
            )}>
                <div className="pt-16">
                    <div className="w-full max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-7 pb-16">
                        {children}
                    </div>
                </div>
            </main>
        </div>
    )
}
