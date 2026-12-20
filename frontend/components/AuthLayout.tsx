'use client'

import Image from 'next/image'
import Link from 'next/link'
import {
    FileCheck, Lock, Scale, ScanSearch, ServerCog, ShieldCheck,
    type LucideIcon,
} from 'lucide-react'

/** The navy the logo artwork was designed on, so the mark sits flush. */
const BRAND_NAVY = '#131a2e'
const BRAND_GOLD = '#e8c25f'

const PILLARS: { icon: LucideIcon; title: string; body: string }[] = [
    {
        icon: ScanSearch,
        title: 'Data health, before modelling',
        body: 'Missing values, outliers, duplicates and sentinel codes caught up front.',
    },
    {
        icon: ShieldCheck,
        title: 'Explainable by default',
        body: 'Every model ships with SHAP attributions. No black box leaves the platform.',
    },
    {
        icon: Scale,
        title: 'Fairness you can evidence',
        body: 'Disparate impact, counterfactual tests, bias-aware feature selection.',
    },
    {
        icon: FileCheck,
        title: 'A traceable decision',
        body: 'Prediction → model → training data → cleaning steps, end to end.',
    },
]

export default function AuthLayout({
    title, subtitle, children, footer,
}: {
    title: string
    subtitle: string
    children: React.ReactNode
    footer: React.ReactNode
}) {
    return (
        <div className="min-h-screen bg-gray-50 lg:grid lg:grid-cols-[1.08fr_1fr]">

            {/* ══ Brand panel ══════════════════════════════════════ */}
            <aside
                className="relative hidden lg:flex flex-col justify-between overflow-hidden p-12 xl:p-14"
                style={{ backgroundColor: BRAND_NAVY }}
            >
                {/* Ambient colour on two layers at different speeds, so it
                    never settles into a static-looking gradient. */}
                <div
                    className="absolute -top-40 -right-32 w-[34rem] h-[34rem] rounded-full blur-3xl opacity-[0.34] aurora"
                    style={{ background: 'radial-gradient(circle, #2f4370, transparent 66%)' }}
                    aria-hidden
                />
                <div
                    className="absolute -bottom-48 -left-40 w-[38rem] h-[38rem] rounded-full blur-3xl opacity-[0.22] aurora-alt"
                    style={{ background: `radial-gradient(circle, ${BRAND_GOLD}, transparent 68%)` }}
                    aria-hidden
                />
                {/* The same fine grid that sits behind the logo artwork */}
                <div
                    className="absolute inset-0 opacity-[0.055]"
                    style={{
                        backgroundImage:
                            'linear-gradient(to right, #fff 1px, transparent 1px), linear-gradient(to bottom, #fff 1px, transparent 1px)',
                        backgroundSize: '54px 54px',
                    }}
                    aria-hidden
                />
                {/* Vignette keeps the copy readable wherever the aurora drifts */}
                <div
                    className="absolute inset-0"
                    style={{ background: `linear-gradient(180deg, transparent 28%, ${BRAND_NAVY}cc 100%)` }}
                    aria-hidden
                />

                <div className="relative z-10">
                    <Link href="/" className="inline-flex items-center gap-3.5 group">
                        <Image
                            src="/logo-mark.png"
                            alt=""
                            width={50}
                            height={50}
                            priority
                            className="w-[50px] h-[50px] float-soft transition-transform duration-500 group-hover:scale-105"
                        />
                        <span>
                            <span className="block text-[19px] font-extrabold text-white leading-none tracking-[0.02em]">
                                TRUSTARA
                            </span>
                            <span
                                className="block text-[10px] font-bold uppercase tracking-[0.34em] mt-1.5"
                                style={{ color: BRAND_GOLD }}
                            >
                                AI
                            </span>
                        </span>
                    </Link>
                </div>

                <div className="relative z-10 max-w-lg">
                    <h2 className="text-[2.1rem] xl:text-[2.5rem] font-extrabold text-white leading-[1.1] tracking-tight text-balance">
                        Ship models your
                        <span
                            className="block bg-clip-text text-transparent"
                            style={{
                                backgroundImage: `linear-gradient(100deg, ${BRAND_GOLD}, #f7e7a8 45%, ${BRAND_GOLD})`,
                            }}
                        >
                            regulator can audit.
                        </span>
                    </h2>
                    <p className="mt-4 text-[15px] text-white/60 leading-relaxed max-w-md text-pretty">
                        Data quality, explainability, fairness and governance in one
                        on-premise platform — so a model is never trusted on faith alone.
                    </p>

                    <ul className="mt-9 space-y-3.5 reveal">
                        {PILLARS.map(({ icon: Icon, title: t, body }) => (
                            <li key={t} className="flex gap-3.5 group">
                                <span className="shrink-0 w-9 h-9 rounded-xl bg-white/[0.07] border border-white/[0.13] backdrop-blur-md flex items-center justify-center transition-colors duration-300 group-hover:bg-white/[0.13]">
                                    <Icon size={16} className="text-white/80" strokeWidth={2.1} />
                                </span>
                                <span className="min-w-0">
                                    <span className="block text-[13.5px] font-bold text-white/95 leading-tight">
                                        {t}
                                    </span>
                                    <span className="block text-[12.5px] text-white/50 leading-snug mt-0.5">
                                        {body}
                                    </span>
                                </span>
                            </li>
                        ))}
                    </ul>
                </div>

                <div className="relative z-10 flex items-center gap-2.5 pt-6 border-t border-white/10">
                    <ServerCog size={15} className="text-white/40 shrink-0" strokeWidth={2} />
                    <span className="text-[12px] text-white/45 leading-snug">
                        Runs entirely on your infrastructure. No data leaves your network.
                    </span>
                </div>
            </aside>

            {/* ══ Form panel ═══════════════════════════════════════ */}
            <main className="relative flex flex-col justify-center min-h-screen px-6 py-14 sm:px-10 lg:px-14 xl:px-20">
                {/* Compact brand for small screens */}
                <div className="lg:hidden mb-9 flex items-center gap-3">
                    <Image
                        src="/logo-tile-128.png"
                        alt=""
                        width={44}
                        height={44}
                        priority
                        className="w-11 h-11 rounded-xl shadow-md"
                    />
                    <span>
                        <span className="block text-[17px] font-extrabold text-gray-900 leading-none tracking-[0.02em]">
                            TRUSTARA
                        </span>
                        <span className="block text-[10px] font-bold uppercase tracking-[0.3em] text-brand-600 mt-1">
                            AI
                        </span>
                    </span>
                </div>

                <div className="w-full max-w-[26rem] mx-auto">
                    <div className="slide-up">
                        <h1 className="text-[27px] sm:text-[32px] font-extrabold text-gray-900 tracking-[-0.028em] leading-tight">
                            {title}
                        </h1>
                        <p className="mt-2.5 text-[14.5px] text-gray-500 leading-relaxed">
                            {subtitle}
                        </p>
                    </div>

                    <div className="mt-8">{children}</div>

                    <div className="mt-8 pt-6 border-t border-gray-200 text-center text-[13.5px] text-gray-500">
                        {footer}
                    </div>

                    <p className="mt-6 flex items-center justify-center gap-1.5 text-[11.5px] text-gray-400">
                        <Lock size={11} strokeWidth={2.4} />
                        Credentials are hashed with bcrypt and never leave your server
                    </p>
                </div>
            </main>
        </div>
    )
}
