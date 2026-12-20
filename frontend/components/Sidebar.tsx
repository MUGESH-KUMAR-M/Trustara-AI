'use client'

import Image from 'next/image'
import Link from 'next/link'
import { usePathname } from 'next/navigation'
import {
  Brain, ChevronLeft, ChevronRight, Clock, FileCheck, HeartPulse,
  Home, MessageSquare, Scale, ScanSearch, Shield, ShieldCheck,
  Upload, type LucideIcon,
} from 'lucide-react'
import { cn } from '@/lib/utils'

/** The navy the logo artwork was designed on — the rail matches it exactly. */
const NAVY = '#131a2e'
const GOLD = '#e8c25f'

export type NavItem = {
  name: string
  href: string
  icon: LucideIcon
  short: string
}

export const NAV_GROUPS: { label: string; items: NavItem[] }[] = [
  {
    label: 'Overview',
    items: [
      { name: 'Home', href: '/', icon: Home, short: 'Workspace dashboard' },
    ],
  },
  {
    label: 'Data',
    items: [
      { name: 'Upload', href: '/upload', icon: Upload, short: 'Ingest a dataset' },
      { name: 'Data Health', href: '/health', icon: HeartPulse, short: 'Quality score' },
      { name: 'Explore', href: '/explore', icon: ScanSearch, short: 'Automated EDA' },
    ],
  },
  {
    label: 'Modelling',
    items: [
      { name: 'Build Model', href: '/models', icon: Brain, short: 'Train & evaluate' },
      { name: 'Explain', href: '/explain', icon: MessageSquare, short: 'SHAP per prediction' },
      { name: 'Temporal XAI', href: '/temporal', icon: Clock, short: 'Explanation drift' },
    ],
  },
  {
    label: 'Governance',
    items: [
      { name: 'Fairness', href: '/fairness', icon: Scale, short: 'Bias & mitigation' },
      { name: 'Trust Monitor', href: '/trust', icon: Shield, short: 'Continuous score' },
      { name: 'Audit Trail', href: '/audit', icon: FileCheck, short: 'Lineage & compliance' },
    ],
  },
]

/**
 * Ambient navy texture.
 *
 * Kept in its own absolutely-positioned layer with overflow-hidden. Putting
 * overflow-hidden on the <aside> itself clipped the collapse button, which
 * hangs outside the rail at -right-3.
 */
function RailTexture() {
  return (
    <div className="absolute inset-0 overflow-hidden pointer-events-none" aria-hidden>
      <div
        className="absolute -top-32 -left-24 w-80 h-80 rounded-full blur-3xl opacity-[0.14] aurora"
        style={{ background: `radial-gradient(circle, ${GOLD}, transparent 68%)` }}
      />
      <div
        className="absolute -bottom-40 -right-28 w-72 h-72 rounded-full blur-3xl opacity-[0.16] aurora-alt"
        style={{ background: 'radial-gradient(circle, #2f4370, transparent 70%)' }}
      />
      <div
        className="absolute inset-0 opacity-[0.045]"
        style={{
          backgroundImage:
            'linear-gradient(to right, #fff 1px, transparent 1px), linear-gradient(to bottom, #fff 1px, transparent 1px)',
          backgroundSize: '48px 48px',
        }}
      />
      {/* Machined gold edge, brightest where the active nav sits */}
      <div
        className="absolute inset-y-0 right-0 w-px"
        style={{
          background: `linear-gradient(180deg, transparent, ${GOLD}55 18%, ${GOLD}22 55%, transparent)`,
        }}
      />
    </div>
  )
}

interface SidebarProps {
  isOpen: boolean
  setIsOpen: (value: boolean) => void
  mobileOpen?: boolean
  onMobileClose?: () => void
}

export default function Sidebar({
  isOpen, setIsOpen, mobileOpen, onMobileClose,
}: SidebarProps) {
  const pathname = usePathname()

  const body = (expanded: boolean, onNavigate?: () => void) => (
    <>
      <RailTexture />

      {/* ── Brand ─────────────────────────────────────────────── */}
      <div className={cn(
        'relative z-10 h-16 shrink-0 flex items-center border-b border-white/[0.09]',
        expanded ? 'px-5' : 'px-0 justify-center',
      )}>
        <Link
          href="/"
          onClick={onNavigate}
          className="flex items-center gap-3 group min-w-0"
          aria-label="Trustara AI — home"
        >
          <Image
            src="/logo-mark.png"
            alt=""
            width={32}
            height={32}
            priority
            className="shrink-0 w-8 h-8 transition-transform duration-300 group-hover:scale-110"
          />
          {expanded && (
            <span className="fade-in min-w-0">
              <span className="block text-[14px] font-extrabold text-white leading-none tracking-[0.07em]">
                TRUSTARA
              </span>
              <span
                className="block text-[8.5px] font-bold uppercase tracking-[0.32em] mt-1.5"
                style={{ color: GOLD }}
              >
                AI
              </span>
            </span>
          )}
        </Link>
      </div>

      {/* ── Navigation ────────────────────────────────────────── */}
      <nav className="relative z-10 flex-1 overflow-y-auto overflow-x-hidden px-3 py-4 space-y-4 scrollbar-on-navy">
        {NAV_GROUPS.map((group) => (
          <div key={group.label}>
            {expanded ? (
              <p className="px-3 mb-1.5 text-[8.5px] font-bold uppercase tracking-[0.22em] text-white/25">
                {group.label}
              </p>
            ) : (
              <div className="mx-3 mb-2 h-px bg-white/[0.08]" aria-hidden />
            )}

            <div className="space-y-px">
              {group.items.map((item) => {
                const isActive = pathname === item.href
                const Icon = item.icon
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    onClick={onNavigate}
                    aria-current={isActive ? 'page' : undefined}
                    className={cn(
                      'group/item relative flex items-center gap-3 rounded-lg transition-all duration-200',
                      expanded ? 'px-3 py-2' : 'px-0 py-2.5 justify-center',
                      isActive
                        ? 'bg-white/[0.09]'
                        : 'hover:bg-white/[0.06] hover:translate-x-0.5',
                    )}
                  >
                    {/* Gold rail marks the active page */}
                    <span
                      className={cn(
                        'absolute left-0 top-1/2 -translate-y-1/2 w-[3px] rounded-r-full transition-all duration-300',
                        isActive ? 'h-6 opacity-100' : 'h-0 opacity-0',
                      )}
                      style={{ backgroundColor: GOLD }}
                    />

                    <span className="relative shrink-0 flex items-center justify-center">
                      {isActive && (
                        <span
                          className="absolute inset-0 -m-1.5 rounded-full blur-md opacity-40"
                          style={{ background: GOLD }}
                          aria-hidden
                        />
                      )}
                      <Icon
                        size={17}
                        strokeWidth={isActive ? 2.4 : 2}
                        className="relative transition-colors duration-200"
                        style={{ color: isActive ? GOLD : 'rgb(255 255 255 / 0.45)' }}
                      />
                    </span>

                    {expanded ? (
                      <span className="min-w-0 flex-1 fade-in">
                        <span className={cn(
                          'block text-[13px] leading-tight truncate transition-colors',
                          isActive
                            ? 'text-white font-semibold'
                            : 'text-white/70 font-medium group-hover/item:text-white',
                        )}>
                          {item.name}
                        </span>
                        <span className={cn(
                          'block text-[10.5px] leading-tight truncate mt-0.5 transition-colors',
                          isActive ? 'text-white/45' : 'text-white/28',
                        )}>
                          {item.short}
                        </span>
                      </span>
                    ) : (
                      /* Collapsed rail gets a real tooltip rather than the
                         browser's delayed native one. */
                      <span
                        role="tooltip"
                        className="pointer-events-none absolute left-full ml-3 z-50 whitespace-nowrap rounded-lg bg-white px-2.5 py-1.5 text-[12px] font-semibold text-gray-900 shadow-xl border border-gray-200 opacity-0 -translate-x-1 transition-all duration-150 group-hover/item:opacity-100 group-hover/item:translate-x-0"
                      >
                        {item.name}
                        <span className="ml-2 font-normal text-gray-400">{item.short}</span>
                      </span>
                    )}
                  </Link>
                )
              })}
            </div>
          </div>
        ))}
      </nav>

      {/* ── Footer ────────────────────────────────────────────── */}
      <div className={cn(
        'relative z-10 shrink-0 border-t border-white/[0.09]',
        expanded ? 'px-3 py-2.5' : 'p-2',
      )}>
        {expanded ? (
          <div className="flex items-center gap-2">
            <span className="relative flex w-1.5 h-1.5 shrink-0">
              <span
                className="absolute inset-0 rounded-full opacity-70 animate-ping"
                style={{ backgroundColor: GOLD }}
              />
              <span className="relative w-1.5 h-1.5 rounded-full" style={{ backgroundColor: GOLD }} />
            </span>
            <span className="min-w-0">
              <span className="block text-[10.5px] font-bold text-white/80 leading-tight">
                Self-hostable
              </span>
              <span className="block text-[10px] text-white/35 leading-tight mt-0.5 truncate">
                Data stays in this deployment
              </span>
            </span>
          </div>
        ) : (
          <div
            title="Can be self-hosted on your own infrastructure"
            className="w-full flex justify-center py-1.5"
            style={{ color: GOLD }}
          >
            <ShieldCheck size={16} strokeWidth={2.3} />
          </div>
        )}
      </div>
    </>
  )

  return (
    <>
      {/* ── Desktop rail ───────────────────────────────────────── */}
      {/* No overflow-hidden here: the collapse button hangs outside the
          rail and would be clipped. The texture clips itself instead. */}
      <aside
        className={cn(
          'fixed left-0 top-0 h-screen flex-col z-40',
          'transition-[width] duration-300 ease-out hidden lg:flex',
          isOpen ? 'w-64' : 'w-20',
        )}
        style={{ backgroundColor: NAVY }}
      >
        <button
          onClick={() => setIsOpen(!isOpen)}
          aria-label={isOpen ? 'Collapse sidebar' : 'Expand sidebar'}
          title={`${isOpen ? 'Collapse' : 'Expand'} sidebar  (Ctrl+B)`}
          className="absolute -right-3.5 top-[72px] w-7 h-7 rounded-full flex items-center justify-center shadow-lg text-white/70 hover:text-white hover:scale-110 active:scale-95 transition-all duration-200 z-[60] border"
          style={{ backgroundColor: '#1f2c4a', borderColor: 'rgb(255 255 255 / 0.18)' }}
        >
          {isOpen
            ? <ChevronLeft size={14} strokeWidth={2.8} />
            : <ChevronRight size={14} strokeWidth={2.8} />}
        </button>
        {body(isOpen)}
      </aside>

      {/* ── Mobile drawer ──────────────────────────────────────── */}
      <div
        className={cn(
          'lg:hidden fixed inset-0 z-50 transition-opacity duration-300',
          mobileOpen ? 'opacity-100 pointer-events-auto' : 'opacity-0 pointer-events-none',
        )}
      >
        <div
          className="absolute inset-0 bg-gray-950/55 backdrop-blur-[3px]"
          onClick={onMobileClose}
        />
        <aside
          className={cn(
            'absolute left-0 top-0 h-full w-72 flex flex-col shadow-2xl overflow-hidden',
            'transition-transform duration-300 ease-out',
            mobileOpen ? 'translate-x-0' : '-translate-x-full',
          )}
          style={{ backgroundColor: NAVY }}
        >
          {body(true, onMobileClose)}
        </aside>
      </div>
    </>
  )
}
