'use client'

/**
 * Trustara UI primitives.
 *
 * Every page composes from this file so spacing, radius, elevation and
 * motion stay identical across the product. Colours come from the tokens
 * in globals.css, so these all follow light/dark automatically.
 */

import React from 'react'
import { cn } from '@/lib/utils'
import {
    AlertTriangle, CheckCircle2, Info, XCircle, Loader2,
    ArrowUpRight, ArrowDownRight, Minus, type LucideIcon,
} from 'lucide-react'

/* ══════════════════════════════════════════════════════════════════
   Card
   ══════════════════════════════════════════════════════════════════ */

type CardProps = React.HTMLAttributes<HTMLDivElement> & {
    /** Disable the hover lift — use inside lists and tables. */
    static?: boolean
    padded?: boolean
}

export function Card({ className, static: isStatic, padded = true, ...props }: CardProps) {
    return (
        <div
            className={cn(
                'card-custom',
                isStatic && 'card-static',
                padded && 'p-6',
                className,
            )}
            {...props}
        />
    )
}

export function CardHeader({
    title, subtitle, icon: Icon, action, className,
}: {
    title: React.ReactNode
    subtitle?: React.ReactNode
    icon?: LucideIcon
    action?: React.ReactNode
    className?: string
}) {
    return (
        <div className={cn('flex items-start justify-between gap-4 mb-5', className)}>
            <div className="flex items-start gap-3 min-w-0">
                {Icon && (
                    <span className="shrink-0 w-9 h-9 rounded-xl bg-brand-50 border border-brand-200 flex items-center justify-center">
                        <Icon size={17} className="text-brand-600" />
                    </span>
                )}
                <div className="min-w-0">
                    <h2 className="text-base font-bold text-gray-900 leading-tight truncate">{title}</h2>
                    {subtitle && (
                        <p className="text-[13px] text-gray-500 mt-0.5 leading-snug">{subtitle}</p>
                    )}
                </div>
            </div>
            {action && <div className="shrink-0">{action}</div>}
        </div>
    )
}

/* ══════════════════════════════════════════════════════════════════
   Page header
   ══════════════════════════════════════════════════════════════════ */

export function PageHeader({
    title, description, icon: Icon, actions, eyebrow,
}: {
    title: string
    description?: string
    icon?: LucideIcon
    actions?: React.ReactNode
    eyebrow?: string
}) {
    return (
        <header className="mb-7 fade-in">
            <div className="flex flex-wrap items-start justify-between gap-4">
                <div className="flex items-start gap-4 min-w-0">
                    {Icon && (
                        <span className="shrink-0 w-12 h-12 rounded-2xl gradient-primary flex items-center justify-center shadow-lg">
                            <Icon size={22} className="text-white" strokeWidth={2.1} />
                        </span>
                    )}
                    <div className="min-w-0">
                        {eyebrow && (
                            <p className="text-[11px] font-bold uppercase tracking-[0.14em] text-brand-600 mb-1">
                                {eyebrow}
                            </p>
                        )}
                        <h1 className="text-2xl sm:text-[28px] font-extrabold text-gray-900 leading-tight">
                            {title}
                        </h1>
                        {description && (
                            <p className="text-sm text-gray-500 mt-1.5 max-w-2xl leading-relaxed text-pretty">
                                {description}
                            </p>
                        )}
                    </div>
                </div>
                {actions && <div className="flex items-center gap-2 shrink-0">{actions}</div>}
            </div>
        </header>
    )
}

/* ══════════════════════════════════════════════════════════════════
   Button
   ══════════════════════════════════════════════════════════════════ */

type ButtonProps = React.ButtonHTMLAttributes<HTMLButtonElement> & {
    variant?: 'primary' | 'secondary' | 'danger' | 'success' | 'ghost'
    size?: 'sm' | 'md' | 'lg'
    loading?: boolean
    icon?: LucideIcon
    iconRight?: LucideIcon
    fullWidth?: boolean
}

const BUTTON_SIZE = {
    sm: 'text-[13px] px-3 py-1.5 gap-1.5',
    md: '',
    lg: 'text-[15px] px-6 py-3 gap-2.5',
}

export function Button({
    variant = 'primary', size = 'md', loading, icon: Icon, iconRight: IconRight,
    fullWidth, className, children, disabled, ...props
}: ButtonProps) {
    const iconSize = size === 'sm' ? 14 : size === 'lg' ? 18 : 16
    return (
        <button
            className={cn(
                `btn-${variant}`,
                BUTTON_SIZE[size],
                fullWidth && 'w-full',
                className,
            )}
            disabled={disabled || loading}
            {...props}
        >
            {loading
                ? <Loader2 size={iconSize} className="animate-spin" />
                : Icon && <Icon size={iconSize} strokeWidth={2.2} />}
            {children}
            {IconRight && !loading && <IconRight size={iconSize} strokeWidth={2.2} />}
        </button>
    )
}

/* ══════════════════════════════════════════════════════════════════
   Badge
   ══════════════════════════════════════════════════════════════════ */

export function Badge({
    tone = 'neutral', children, icon: Icon, className,
}: {
    tone?: 'success' | 'warning' | 'error' | 'info' | 'neutral'
    children: React.ReactNode
    icon?: LucideIcon
    className?: string
}) {
    return (
        <span className={cn('badge', `badge-${tone}`, className)}>
            {Icon && <Icon size={12} strokeWidth={2.5} />}
            {children}
        </span>
    )
}

/* ══════════════════════════════════════════════════════════════════
   Alert
   ══════════════════════════════════════════════════════════════════ */

const ALERT_ICON = {
    success: CheckCircle2,
    warning: AlertTriangle,
    error: XCircle,
    info: Info,
} as const

export function Alert({
    tone = 'info', title, children, className,
}: {
    tone?: keyof typeof ALERT_ICON
    title?: string
    children?: React.ReactNode
    className?: string
}) {
    const Icon = ALERT_ICON[tone]
    return (
        <div className={cn(`alert-${tone}`, 'scale-in', className)} role="alert">
            <Icon size={17} className="shrink-0 mt-0.5" strokeWidth={2.2} />
            <div className="min-w-0">
                {title && <p className="font-bold mb-0.5">{title}</p>}
                {children && <div className="opacity-90">{children}</div>}
            </div>
        </div>
    )
}

/* ══════════════════════════════════════════════════════════════════
   Stat tile
   ══════════════════════════════════════════════════════════════════ */

export function Stat({
    label, value, unit, hint, icon: Icon, tone = 'neutral', delta, className,
}: {
    label: string
    value: React.ReactNode
    unit?: string
    hint?: string
    icon?: LucideIcon
    tone?: 'brand' | 'success' | 'warning' | 'error' | 'neutral'
    delta?: number
    className?: string
}) {
    const TONE: Record<string, string> = {
        brand: 'text-brand-600 bg-brand-50 border-brand-200',
        success: 'text-green-600 bg-green-50 border-green-200',
        warning: 'text-amber-600 bg-amber-50 border-amber-200',
        error: 'text-red-600 bg-red-50 border-red-200',
        neutral: 'text-gray-500 bg-gray-100 border-gray-200',
    }
    const DeltaIcon = delta === undefined ? null : delta > 0 ? ArrowUpRight : delta < 0 ? ArrowDownRight : Minus
    const deltaTone = delta === undefined ? '' : delta > 0 ? 'text-green-600' : delta < 0 ? 'text-red-600' : 'text-gray-400'

    return (
        <Card static className={cn('p-5', className)}>
            <div className="flex items-start justify-between gap-3 mb-3">
                <p className="text-[11px] font-bold uppercase tracking-[0.1em] text-gray-400">{label}</p>
                {Icon && (
                    <span className={cn('shrink-0 w-8 h-8 rounded-lg border flex items-center justify-center', TONE[tone])}>
                        <Icon size={15} strokeWidth={2.2} />
                    </span>
                )}
            </div>
            <div className="flex items-baseline gap-1.5">
                <span className="text-[26px] font-extrabold text-gray-900 leading-none tabular">{value}</span>
                {unit && <span className="text-sm font-semibold text-gray-400">{unit}</span>}
                {DeltaIcon && (
                    <span className={cn('flex items-center gap-0.5 text-xs font-bold ml-1', deltaTone)}>
                        <DeltaIcon size={13} strokeWidth={2.6} />
                        {Math.abs(delta!).toFixed(1)}
                    </span>
                )}
            </div>
            {hint && <p className="text-xs text-gray-400 mt-2 leading-snug">{hint}</p>}
        </Card>
    )
}

/* ══════════════════════════════════════════════════════════════════
   Score ring — the CTS / health hero number
   ══════════════════════════════════════════════════════════════════ */

export function ScoreRing({
    score, size = 148, label, sublabel, strokeWidth = 11,
}: {
    score: number
    size?: number
    label?: string
    sublabel?: string
    strokeWidth?: number
}) {
    const clamped = Math.max(0, Math.min(100, Number.isFinite(score) ? score : 0))
    const r = (size - strokeWidth) / 2
    const circumference = 2 * Math.PI * r
    const offset = circumference * (1 - clamped / 100)

    // Three bands, not four. Gold is the brand accent and must not double
    // as a score grade, and the old gold/amber pair were too close to tell
    // apart at a glance.
    const stops =
        clamped >= 80 ? ['var(--color-green-400)', 'var(--color-green-600)']
            : clamped >= 50 ? ['var(--color-amber-400)', 'var(--color-amber-600)']
                : ['var(--color-red-400)', 'var(--color-red-600)']

    const gid = `ring-${Math.round(clamped)}-${size}`

    return (
        <div className="relative inline-flex items-center justify-center" style={{ width: size, height: size }}>
            <svg width={size} height={size} className="-rotate-90" aria-hidden>
                <defs>
                    <linearGradient id={gid} x1="0" y1="0" x2="1" y2="1">
                        <stop offset="0%" stopColor={stops[0]} />
                        <stop offset="100%" stopColor={stops[1]} />
                    </linearGradient>
                </defs>
                <circle
                    cx={size / 2} cy={size / 2} r={r} fill="none"
                    stroke="var(--color-gray-200)" strokeWidth={strokeWidth}
                />
                <circle
                    cx={size / 2} cy={size / 2} r={r} fill="none"
                    stroke={`url(#${gid})`} strokeWidth={strokeWidth}
                    strokeLinecap="round"
                    strokeDasharray={circumference}
                    strokeDashoffset={offset}
                    style={{ transition: 'stroke-dashoffset 1s cubic-bezier(0.22,1,0.36,1)' }}
                />
            </svg>
            <div className="absolute inset-0 flex flex-col items-center justify-center">
                <span className="text-[34px] font-extrabold text-gray-900 leading-none tabular">
                    {clamped.toFixed(clamped % 1 === 0 ? 0 : 1)}
                </span>
                {label && <span className="text-[10px] font-bold uppercase tracking-[0.12em] text-gray-400 mt-1.5">{label}</span>}
                {sublabel && <span className="text-[11px] text-gray-500 mt-0.5">{sublabel}</span>}
            </div>
        </div>
    )
}

/* ══════════════════════════════════════════════════════════════════
   Progress bar
   ══════════════════════════════════════════════════════════════════ */

export function Progress({
    value, label, tone, showValue = true, className,
}: {
    value: number
    label?: string
    tone?: 'brand' | 'success' | 'warning' | 'error'
    showValue?: boolean
    className?: string
}) {
    const v = Math.max(0, Math.min(100, Number.isFinite(value) ? value : 0))
    // Same thresholds as ScoreRing, so the two never disagree on a value
    const auto = v >= 80 ? 'success' : v >= 50 ? 'warning' : 'error'
    const resolved = tone ?? auto
    const FILL: Record<string, string> = {
        brand: 'bg-brand-500',
        success: 'bg-green-500',
        warning: 'bg-amber-500',
        error: 'bg-red-500',
    }
    return (
        <div className={className}>
            {(label || showValue) && (
                <div className="flex items-center justify-between mb-1.5">
                    {label && <span className="text-[13px] font-semibold text-gray-600">{label}</span>}
                    {showValue && <span className="text-[13px] font-bold text-gray-900 tabular">{v.toFixed(1)}</span>}
                </div>
            )}
            <div className="h-2 rounded-full bg-gray-200 overflow-hidden">
                <div
                    className={cn('h-full rounded-full', FILL[resolved])}
                    style={{ width: `${v}%`, transition: 'width 0.9s cubic-bezier(0.22,1,0.36,1)' }}
                />
            </div>
        </div>
    )
}

/* ══════════════════════════════════════════════════════════════════
   Empty state
   ══════════════════════════════════════════════════════════════════ */

export function EmptyState({
    icon: Icon, title, description, action, className,
}: {
    icon?: LucideIcon
    title: string
    description?: string
    action?: React.ReactNode
    className?: string
}) {
    return (
        <div className={cn('flex flex-col items-center justify-center text-center py-16 px-6', className)}>
            {Icon && (
                <span className="w-14 h-14 rounded-2xl bg-gray-100 border border-gray-200 flex items-center justify-center mb-4">
                    <Icon size={24} className="text-gray-400" strokeWidth={1.8} />
                </span>
            )}
            <h3 className="text-base font-bold text-gray-900">{title}</h3>
            {description && (
                <p className="text-sm text-gray-500 mt-1.5 max-w-sm leading-relaxed text-pretty">{description}</p>
            )}
            {action && <div className="mt-5">{action}</div>}
        </div>
    )
}

/* ══════════════════════════════════════════════════════════════════
   Loading
   ══════════════════════════════════════════════════════════════════ */

export function Spinner({ size = 20, className }: { size?: number; className?: string }) {
    return <Loader2 size={size} className={cn('animate-spin text-brand-500', className)} />
}

export function LoadingState({ label = 'Loading…', className }: { label?: string; className?: string }) {
    return (
        <div className={cn('flex flex-col items-center justify-center py-16 gap-3', className)}>
            <Spinner size={26} />
            <p className="text-sm font-medium text-gray-500">{label}</p>
        </div>
    )
}

export function Skeleton({ className }: { className?: string }) {
    return <div className={cn('skeleton', className)} />
}

export function SkeletonCard() {
    return (
        <Card static className="space-y-3">
            <Skeleton className="h-3 w-24" />
            <Skeleton className="h-7 w-32" />
            <Skeleton className="h-2 w-full" />
        </Card>
    )
}

/* ══════════════════════════════════════════════════════════════════
   Form field
   ══════════════════════════════════════════════════════════════════ */

export function Field({
    label, hint, error, required, children, className,
}: {
    label?: string
    hint?: string
    error?: string
    required?: boolean
    children: React.ReactNode
    className?: string
}) {
    return (
        <div className={className}>
            {label && (
                <label className="label-custom">
                    {label}
                    {required && <span className="text-red-500 ml-0.5">*</span>}
                </label>
            )}
            {children}
            {error
                ? <p className="text-xs text-red-600 mt-1.5 font-medium">{error}</p>
                : hint && <p className="text-xs text-gray-400 mt-1.5">{hint}</p>}
        </div>
    )
}

export function Select({
    className, children, ...props
}: React.SelectHTMLAttributes<HTMLSelectElement>) {
    return (
        <select className={cn('input-custom', className)} {...props}>
            {children}
        </select>
    )
}

export function Input(props: React.InputHTMLAttributes<HTMLInputElement>) {
    const { className, ...rest } = props
    return <input className={cn('input-custom', className)} {...rest} />
}

/* ══════════════════════════════════════════════════════════════════
   Section — titled block inside a page
   ══════════════════════════════════════════════════════════════════ */

export function Section({
    title, description, action, children, className,
}: {
    title?: string
    description?: string
    action?: React.ReactNode
    children: React.ReactNode
    className?: string
}) {
    return (
        <section className={cn('mb-7', className)}>
            {(title || action) && (
                <div className="flex items-end justify-between gap-4 mb-3.5">
                    <div>
                        {title && <h2 className="text-lg font-bold text-gray-900 leading-tight">{title}</h2>}
                        {description && <p className="text-[13px] text-gray-500 mt-1">{description}</p>}
                    </div>
                    {action}
                </div>
            )}
            {children}
        </section>
    )
}

/* ══════════════════════════════════════════════════════════════════
   Table
   ══════════════════════════════════════════════════════════════════ */

export function TableWrap({ children, className }: { children: React.ReactNode; className?: string }) {
    return (
        <div className={cn('overflow-x-auto rounded-xl border border-gray-200 bg-white', className)}>
            <table className="w-full text-sm border-collapse">{children}</table>
        </div>
    )
}

export function Th({ children, className, align = 'left' }: {
    children?: React.ReactNode; className?: string; align?: 'left' | 'right' | 'center'
}) {
    return (
        <th className={cn(
            'px-4 py-3 text-[11px] font-bold uppercase tracking-[0.08em] text-gray-400 bg-gray-100/60 border-b border-gray-200 whitespace-nowrap',
            align === 'right' && 'text-right',
            align === 'center' && 'text-center',
            align === 'left' && 'text-left',
            className,
        )}>
            {children}
        </th>
    )
}

export function Td({ children, className, align = 'left', mono }: {
    children?: React.ReactNode; className?: string; align?: 'left' | 'right' | 'center'; mono?: boolean
}) {
    return (
        <td className={cn(
            'px-4 py-3 border-b border-gray-100 text-gray-700',
            align === 'right' && 'text-right',
            align === 'center' && 'text-center',
            mono && 'font-mono text-[13px]',
            className,
        )}>
            {children}
        </td>
    )
}

/* ══════════════════════════════════════════════════════════════════
   Tabs
   ══════════════════════════════════════════════════════════════════ */

export function Tabs<T extends string>({
    tabs, value, onChange, className,
}: {
    tabs: { id: T; label: string; icon?: LucideIcon; count?: number }[]
    value: T
    onChange: (id: T) => void
    className?: string
}) {
    return (
        <div className={cn('flex items-center gap-1 p-1 rounded-xl bg-gray-100 border border-gray-200 overflow-x-auto no-scrollbar', className)}>
            {tabs.map((t) => {
                const active = t.id === value
                return (
                    <button
                        key={t.id}
                        onClick={() => onChange(t.id)}
                        className={cn(
                            'flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg text-[13px] font-semibold whitespace-nowrap transition-all duration-200',
                            active
                                ? 'bg-white text-brand-700 shadow-sm'
                                : 'text-gray-500 hover:text-gray-800',
                        )}
                    >
                        {t.icon && <t.icon size={14} strokeWidth={2.2} />}
                        {t.label}
                        {t.count !== undefined && (
                            <span className={cn(
                                'ml-0.5 px-1.5 py-px rounded-full text-[10px] font-bold',
                                active ? 'bg-accent-100 text-accent-800' : 'bg-gray-200 text-gray-500',
                            )}>
                                {t.count}
                            </span>
                        )}
                    </button>
                )
            })}
        </div>
    )
}

/* ══════════════════════════════════════════════════════════════════
   Modal
   ══════════════════════════════════════════════════════════════════ */

export function Modal({
    open, onClose, title, description, children, footer, size = 'md',
}: {
    open: boolean
    onClose: () => void
    title?: string
    description?: string
    children: React.ReactNode
    footer?: React.ReactNode
    size?: 'sm' | 'md' | 'lg' | 'xl'
}) {
    React.useEffect(() => {
        if (!open) return
        const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose() }
        document.addEventListener('keydown', onKey)
        const prev = document.body.style.overflow
        document.body.style.overflow = 'hidden'
        return () => {
            document.removeEventListener('keydown', onKey)
            document.body.style.overflow = prev
        }
    }, [open, onClose])

    if (!open) return null

    const WIDTH = { sm: 'max-w-md', md: 'max-w-xl', lg: 'max-w-3xl', xl: 'max-w-5xl' }

    return (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
            <div
                className="absolute inset-0 bg-gray-950/45 backdrop-blur-[3px] fade-in"
                onClick={onClose}
            />
            <div
                role="dialog"
                aria-modal="true"
                className={cn(
                    'relative w-full bg-white border border-gray-200 rounded-2xl shadow-2xl scale-in',
                    'max-h-[88vh] flex flex-col',
                    WIDTH[size],
                )}
            >
                {(title || description) && (
                    <div className="px-6 pt-5 pb-4 border-b border-gray-200">
                        {title && <h2 className="text-lg font-bold text-gray-900">{title}</h2>}
                        {description && <p className="text-[13px] text-gray-500 mt-1">{description}</p>}
                    </div>
                )}
                <div className="px-6 py-5 overflow-y-auto">{children}</div>
                {footer && (
                    <div className="px-6 py-4 border-t border-gray-200 flex items-center justify-end gap-2 bg-gray-100/40 rounded-b-2xl">
                        {footer}
                    </div>
                )}
            </div>
        </div>
    )
}

/* ══════════════════════════════════════════════════════════════════
   Slider
   ══════════════════════════════════════════════════════════════════ */

/**
 * Range input with a visible fill.
 *
 * The native input is transparent and handles only interaction and
 * keyboard support; the track, fill and thumb are elements we draw. See
 * the note in globals.css for why relying on native rendering failed.
 *
 * The fill is normalised across [min, max], so a slider bounded at 10-40%
 * reads full at 40. The tick labels underneath make that scale explicit.
 */
export function Slider({
    label,
    value,
    onChange,
    min = 0,
    max = 1,
    step = 0.05,
    format = (v) => String(v),
    ticks,
    hint,
    disabled,
    className,
}: {
    label?: string
    value: number
    onChange: (v: number) => void
    min?: number
    max?: number
    step?: number
    format?: (v: number) => string
    /** Labels under the track; spread evenly from left to right. */
    ticks?: string[]
    hint?: string
    disabled?: boolean
    className?: string
}) {
    const span = max - min
    const raw = span > 0 ? ((value - min) / span) * 100 : 0
    const pct = Math.max(0, Math.min(100, raw))

    return (
        <div className={className}>
            {label && (
                <div className="flex items-center justify-between gap-3 mb-2">
                    <span className="label-custom mb-0">{label}</span>
                    <span className="px-2.5 py-1 rounded-lg bg-accent-50 border border-accent-200 text-[12px] font-bold text-accent-800 tabular">
                        {format(value)}
                    </span>
                </div>
            )}

            <div className={cn(
                'slider-track-group relative h-5 flex items-center',
                disabled && 'opacity-50',
            )}>
                {/* Track */}
                <span className="absolute inset-x-0 h-[6px] rounded-full bg-gray-200" aria-hidden />

                {/* Fill */}
                <span
                    className="absolute left-0 h-[6px] rounded-full gradient-gold"
                    style={{ width: `${pct}%` }}
                    aria-hidden
                />

                <input
                    type="range"
                    min={min}
                    max={max}
                    step={step}
                    value={value}
                    disabled={disabled}
                    onChange={(e) => onChange(parseFloat(e.target.value))}
                    aria-label={label}
                    aria-valuetext={format(value)}
                    className="slider-input"
                />

                {/* Thumb — inset so it never overhangs the track ends */}
                <span
                    className="slider-thumb"
                    style={{ left: `calc(10px + ${pct}% - ${(pct / 100) * 20}px)` }}
                    aria-hidden
                />
            </div>

            {ticks && ticks.length > 0 && (
                <div className="flex justify-between mt-1.5">
                    {ticks.map((t, i) => (
                        <span key={i} className="text-[10.5px] font-semibold text-gray-400 tabular">
                            {t}
                        </span>
                    ))}
                </div>
            )}

            {hint && <p className="text-[11.5px] text-gray-400 mt-1.5">{hint}</p>}
        </div>
    )
}
