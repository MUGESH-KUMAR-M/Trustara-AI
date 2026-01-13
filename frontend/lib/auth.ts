import { redirect } from 'next/navigation'

export const AUTH_TOKEN_KEY = 'trustai_auth_token'

export const auth = {
    setToken: (token: string) => {
        if (typeof window !== 'undefined') {
            localStorage.setItem(AUTH_TOKEN_KEY, token)
        }
    },

    getToken: () => {
        if (typeof window !== 'undefined') {
            return localStorage.getItem(AUTH_TOKEN_KEY)
        }
        return null
    },

    removeToken: () => {
        if (typeof window !== 'undefined') {
            localStorage.removeItem(AUTH_TOKEN_KEY)
        }
    },

    isAuthenticated: () => {
        if (typeof window !== 'undefined') {
            return !!localStorage.getItem(AUTH_TOKEN_KEY)
        }
        return false
    },

    logout: () => {
        auth.removeToken()
        window.location.href = '/login'
    }
}
