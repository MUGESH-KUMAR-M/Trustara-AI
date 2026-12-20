'use client'

import { useState } from 'react'
import { Eye, EyeOff, Lock } from 'lucide-react'
import { cn } from '@/lib/utils'

/**
 * Password input with a visibility toggle and a caps-lock warning.
 *
 * Caps lock is the single most common cause of "my password stopped
 * working", and the browser gives no indication on its own.
 */
export default function PasswordField({
    name,
    value,
    onChange,
    autoComplete,
    placeholder = '••••••••',
    autoFocus,
    required = true,
}: {
    name: string
    value?: string
    onChange?: (v: string) => void
    autoComplete: 'current-password' | 'new-password'
    placeholder?: string
    autoFocus?: boolean
    required?: boolean
}) {
    const [visible, setVisible] = useState(false)
    const [capsLock, setCapsLock] = useState(false)

    const detectCaps = (e: React.KeyboardEvent<HTMLInputElement>) => {
        // getModifierState is unavailable on some synthetic events
        if (typeof e.getModifierState === 'function') {
            setCapsLock(e.getModifierState('CapsLock'))
        }
    }

    return (
        <div>
            <div className="relative">
                <Lock
                    size={16}
                    className="absolute left-3.5 top-1/2 -translate-y-1/2 text-gray-400 pointer-events-none"
                />
                <input
                    name={name}
                    type={visible ? 'text' : 'password'}
                    autoComplete={autoComplete}
                    required={required}
                    autoFocus={autoFocus}
                    placeholder={placeholder}
                    className="input-custom pl-10 pr-10"
                    {...(onChange
                        ? { value: value ?? '', onChange: (e) => onChange(e.target.value) }
                        : {})}
                    onKeyUp={detectCaps}
                    onKeyDown={detectCaps}
                    onBlur={() => setCapsLock(false)}
                />
                <button
                    type="button"
                    onClick={() => setVisible((v) => !v)}
                    aria-label={visible ? 'Hide password' : 'Show password'}
                    tabIndex={-1}
                    className="absolute right-3 top-1/2 -translate-y-1/2 text-gray-400 hover:text-gray-700 transition-colors"
                >
                    {visible ? <EyeOff size={16} /> : <Eye size={16} />}
                </button>
            </div>

            <p
                className={cn(
                    'flex items-center gap-1.5 text-[11.5px] font-medium text-amber-600 overflow-hidden transition-all duration-200',
                    capsLock ? 'mt-1.5 max-h-6 opacity-100' : 'mt-0 max-h-0 opacity-0',
                )}
                aria-live="polite"
            >
                <span className="kbd" style={{ height: '1.05rem', minWidth: '2.4rem', fontSize: '9.5px' }}>
                    CAPS
                </span>
                Caps Lock is on
            </p>
        </div>
    )
}
