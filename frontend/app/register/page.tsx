'use client'

import { useState } from 'react'
import { useRouter } from 'next/navigation'
import Link from 'next/link'
import { UserPlus, Loader2, Mail, Lock, User } from 'lucide-react'
import { authAPI } from '@/lib/api'
import { auth } from '@/lib/auth'

export default function RegisterPage() {
    const router = useRouter()
    const [loading, setLoading] = useState(false)
    const [error, setError] = useState('')

    async function handleSubmit(e: React.FormEvent<HTMLFormElement>) {
        e.preventDefault()
        setLoading(true)
        setError('')

        const formData = new FormData(e.currentTarget)
        const data = Object.fromEntries(formData.entries())

        try {
            // 1. Register
            await authAPI.register(data)

            // 2. Auto-login after registration (optional, but good UX)
            // We reuse the login logic here
            const loginFormData = new FormData()
            loginFormData.append('username', data.email as string)
            loginFormData.append('password', data.password as string)

            const loginData = await authAPI.login(loginFormData)
            auth.setToken(loginData.access_token)

            router.push('/')
        } catch (err: any) {
            setError(err.response?.data?.detail || 'Registration failed. Please try again.')
        } finally {
            setLoading(false)
        }
    }

    return (
        <div className="relative min-h-screen flex items-center justify-center p-4 overflow-hidden">
            {/* Video Background */}
            <video
                autoPlay
                loop
                muted
                playsInline
                className="absolute top-0 left-0 w-full h-full object-cover z-0"
            >
                <source src="/images/Background.mp4" type="video/mp4" />
            </video>

            {/* Overlay to ensure text readability */}
            <div className="absolute top-0 left-0 w-full h-full bg-black/40 z-10 backdrop-blur-[2px]"></div>

            {/* Content */}
            <div className="relative z-20 max-w-md w-full">
                <div className="text-center mb-8">
                    <h1 className="text-3xl font-bold text-white mb-2 drop-shadow-md">Create Account</h1>
                    <p className="text-gray-200 drop-shadow-sm">Join Trustara AI Platform today</p>
                </div>

                <div className="bg-white/10 backdrop-blur-2xl border border-white/20 shadow-[0_8px_32px_0_rgba(0,0,0,0.3)] rounded-3xl p-10">
                    {error && (
                        <div className="mb-6 p-4 bg-red-500/20 backdrop-blur-md border border-red-500/30 text-white text-sm rounded-lg flex items-center">
                            <span className="mr-2 text-lg">⚠️</span> {error}
                        </div>
                    )}

                    <form onSubmit={handleSubmit} className="space-y-6">
                        <div>
                            <label className="block text-sm font-medium text-white/90 mb-2 ml-1">
                                Full Name
                            </label>
                            <div className="relative group">
                                <User className="absolute left-4 top-1/2 -translate-y-1/2 h-5 w-5 text-white/40 group-focus-within:text-white transition-colors" />
                                <input
                                    name="full_name"
                                    type="text"
                                    required
                                    className="w-full pl-12 pr-4 py-4 bg-white/5 border border-white/10 rounded-2xl text-white placeholder-white/30 focus:outline-none focus:ring-2 focus:ring-white/20 focus:bg-white/10 transition-all outline-none"
                                    placeholder="Enter your name"
                                />
                            </div>
                        </div>

                        <div>
                            <label className="block text-sm font-medium text-white/90 mb-2 ml-1">
                                Email Address
                            </label>
                            <div className="relative group">
                                <Mail className="absolute left-4 top-1/2 -translate-y-1/2 h-5 w-5 text-white/40 group-focus-within:text-white transition-colors" />
                                <input
                                    name="email"
                                    type="email"
                                    required
                                    className="w-full pl-12 pr-4 py-4 bg-white/5 border border-white/10 rounded-2xl text-white placeholder-white/30 focus:outline-none focus:ring-2 focus:ring-white/20 focus:bg-white/10 transition-all outline-none"
                                    placeholder="Enter your email"
                                />
                            </div>
                        </div>

                        <div>
                            <label className="block text-sm font-medium text-white/90 mb-2 ml-1">
                                Password
                            </label>
                            <div className="relative group">
                                <Lock className="absolute left-4 top-1/2 -translate-y-1/2 h-5 w-5 text-white/40 group-focus-within:text-white transition-colors" />
                                <input
                                    name="password"
                                    type="password"
                                    required
                                    className="w-full pl-12 pr-4 py-4 bg-white/5 border border-white/10 rounded-2xl text-white placeholder-white/30 focus:outline-none focus:ring-2 focus:ring-white/20 focus:bg-white/10 transition-all outline-none"
                                    placeholder="••••••••"
                                />
                            </div>
                        </div>

                        <button
                            type="submit"
                            disabled={loading}
                            className="w-full bg-white text-black py-4 rounded-2xl font-bold hover:bg-opacity-90 transition-all flex items-center justify-center disabled:opacity-50 disabled:cursor-not-allowed shadow-xl active:scale-[0.98]"
                        >
                            {loading ? (
                                <Loader2 className="h-6 w-6 animate-spin" />
                            ) : (
                                <>
                                    <UserPlus className="h-5 w-5 mr-3" />
                                    Create My Account
                                </>
                            )}
                        </button>
                    </form>

                    <div className="mt-10 text-center text-sm text-white/60">
                        Already have an account?{' '}
                        <Link href="/login" className="text-white font-bold hover:text-gray-200 transition-colors">
                            Sign In
                        </Link>
                    </div>
                </div>
            </div>
        </div>
    )
}
