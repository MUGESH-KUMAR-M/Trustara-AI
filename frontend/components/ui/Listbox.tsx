'use client'

import { useEffect, useId, useRef, useState } from 'react'
import { Check, ChevronDown } from 'lucide-react'
import { cn } from '@/lib/utils'

export interface ListboxOption<T extends string> {
    value: T
    label: string
    description?: string
    disabled?: boolean
}

/**
 * Accessible single-select dropdown with an optional description per option.
 * Keyboard: Enter/Space/ArrowDown opens; ArrowUp/Down moves; Enter selects;
 * Escape or Tab closes. Uses logical properties so it works in RTL.
 */
export default function Listbox<T extends string>({
    value, options, onChange, label, disabled, size = 'md', className, align = 'start',
}: {
    value: T
    options: ListboxOption<T>[]
    onChange: (value: T) => void
    label: string                 // accessible name (visually hidden when no visible label is used)
    disabled?: boolean
    size?: 'sm' | 'md'
    className?: string
    align?: 'start' | 'end'
}) {
    const [open, setOpen] = useState(false)
    const [active, setActive] = useState(0)
    const rootRef = useRef<HTMLDivElement>(null)
    const listRef = useRef<HTMLUListElement>(null)
    const id = useId()
    const selected = options.find((o) => o.value === value)

    useEffect(() => {
        if (!open) return
        const onDown = (e: MouseEvent) => {
            if (rootRef.current && !rootRef.current.contains(e.target as Node)) setOpen(false)
        }
        document.addEventListener('mousedown', onDown)
        return () => document.removeEventListener('mousedown', onDown)
    }, [open])

    useEffect(() => {
        if (open) listRef.current?.focus()
    }, [open])

    const openList = () => {
        if (disabled) return
        setActive(Math.max(0, options.findIndex((o) => o.value === value)))
        setOpen(true)
    }

    const move = (delta: number) => {
        let i = active
        for (let n = 0; n < options.length; n++) {
            i = (i + delta + options.length) % options.length
            if (!options[i].disabled) break
        }
        setActive(i)
    }

    const choose = (i: number) => {
        const opt = options[i]
        if (!opt || opt.disabled) return
        setOpen(false)
        if (opt.value !== value) onChange(opt.value)
    }

    return (
        <div ref={rootRef} className={cn('relative', className)}>
            <button
                type="button"
                aria-haspopup="listbox"
                aria-expanded={open}
                aria-label={`${label}: ${selected?.label ?? ''}`}
                disabled={disabled}
                onClick={() => (open ? setOpen(false) : openList())}
                onKeyDown={(e) => {
                    if (['ArrowDown', 'Enter', ' '].includes(e.key)) { e.preventDefault(); openList() }
                }}
                className={cn(
                    'w-full inline-flex items-center justify-between gap-2 rounded-lg border bg-white text-start transition-colors',
                    'border-gray-200 hover:border-gray-300 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500/40',
                    size === 'sm' ? 'h-8 ps-2.5 pe-2 text-[12.5px]' : 'h-10 ps-3 pe-2.5 text-[13.5px]',
                    disabled && 'opacity-60 cursor-not-allowed hover:border-gray-200',
                    open && 'border-brand-400 ring-2 ring-brand-500/20',
                )}
            >
                <span className="truncate font-medium text-gray-800">{selected?.label ?? 'Select…'}</span>
                <ChevronDown size={size === 'sm' ? 14 : 16}
                    className={cn('shrink-0 text-gray-400 transition-transform', open && 'rotate-180')} />
            </button>

            {open && (
                <ul
                    ref={listRef}
                    role="listbox"
                    tabIndex={-1}
                    aria-label={label}
                    aria-activedescendant={`${id}-${active}`}
                    onKeyDown={(e) => {
                        if (e.key === 'ArrowDown') { e.preventDefault(); move(1) }
                        else if (e.key === 'ArrowUp') { e.preventDefault(); move(-1) }
                        else if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); choose(active) }
                        else if (e.key === 'Escape' || e.key === 'Tab') setOpen(false)
                    }}
                    className={cn(
                        'absolute z-50 mt-1.5 min-w-full w-72 max-h-80 overflow-auto rounded-xl border border-gray-200 bg-white p-1.5 shadow-xl scale-in focus:outline-none',
                        align === 'end' ? 'end-0 origin-top-right' : 'start-0 origin-top-left',
                    )}
                >
                    {options.map((o, i) => {
                        const isSel = o.value === value
                        return (
                            <li
                                key={o.value}
                                id={`${id}-${i}`}
                                role="option"
                                aria-selected={isSel}
                                aria-disabled={o.disabled || undefined}
                                onMouseEnter={() => setActive(i)}
                                onMouseDown={(e) => e.preventDefault()}
                                onClick={() => choose(i)}
                                className={cn(
                                    'flex items-start gap-2.5 rounded-lg px-2.5 py-2 cursor-pointer select-none',
                                    i === active && !o.disabled && 'bg-brand-50',
                                    o.disabled && 'opacity-45 cursor-not-allowed',
                                )}
                            >
                                <span className="mt-0.5 w-4 shrink-0">
                                    {isSel && <Check size={15} strokeWidth={2.6} className="text-brand-600" />}
                                </span>
                                <span className="min-w-0">
                                    <span className={cn('block text-[13px] font-semibold', isSel ? 'text-brand-700' : 'text-gray-800')}>
                                        {o.label}
                                    </span>
                                    {o.description && (
                                        <span className="block text-[11.5px] leading-snug text-gray-500 mt-0.5">{o.description}</span>
                                    )}
                                </span>
                            </li>
                        )
                    })}
                </ul>
            )}
        </div>
    )
}
