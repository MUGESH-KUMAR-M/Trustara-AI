'use client'

import { useState, useEffect } from 'react'
import Sidebar from './Sidebar'
import { Menu, Plus, LogOut, ChevronDown, User as UserIcon, Folder } from 'lucide-react'
import { usePathname, useRouter } from 'next/navigation'
import { auth } from '@/lib/auth'
import { authAPI, projectAPI } from '@/lib/api'

export default function LayoutShell({ children }: { children: React.ReactNode }) {
    const [isSidebarOpen, setIsSidebarOpen] = useState(true)
    const [projects, setProjects] = useState<any[]>([])
    const [activeProject, setActiveProject] = useState<any>(null)
    const [user, setUser] = useState<any>(null)
    const [showProjectDropdown, setShowProjectDropdown] = useState(false)
    const [showUserDropdown, setShowUserDropdown] = useState(false)
    const pathname = usePathname()
    const router = useRouter()

    useEffect(() => {
        if (pathname !== '/login' && pathname !== '/register') {
            fetchProjects()
            fetchUser()
        }
    }, [pathname])

    async function fetchUser() {
        try {
            const userData = await authAPI.getCurrentUser()
            setUser(userData)
        } catch (error) {
            console.error('Failed to fetch user', error)
        }
    }

    async function fetchProjects() {
        try {
            let data = await projectAPI.list()

            // INNOVATION: Auto-create project for new users to prevent API locks
            if (!data || data.length === 0) {
                console.log("No projects found. Auto-creating default project...")
                await projectAPI.create("Default Project", "Auto-created workspace")
                data = await projectAPI.list()
            }

            setProjects(data)

            // Ensure active project is set
            let activeId = localStorage.getItem('active_project_id')

            // If no active ID but we have projects, set the first one
            if (!activeId && data.length > 0) {
                activeId = data[0].project_id
                if (activeId) {
                    localStorage.setItem('active_project_id', activeId)
                }
            }

            if (activeId) {
                const active = data.find((p: any) => p.project_id === activeId)
                setActiveProject(active)
            }
        } catch (error) {
            console.error('Failed to fetch projects', error)
        }
    }

    // Hide sidebar on auth pages
    if (pathname === '/login' || pathname === '/register') {
        return <>{children}</>
    }

    const handleLogout = () => {
        auth.logout()
        router.push('/login')
    }

    const handleSelectProject = (project: any) => {
        localStorage.setItem('active_project_id', project.project_id)
        setActiveProject(project)
        setShowProjectDropdown(false)
        router.refresh()
    }

    return (
        <div className="flex min-h-screen bg-gray-50">
            {/* Top Navbar */}
            <header className={`
                fixed top-0 right-0 left-0 h-16 bg-white border-b border-gray-200 z-30 transition-all duration-300
                ${isSidebarOpen ? 'lg:pl-64' : 'lg:pl-20'}
            `}>
                <div className="h-full px-6 flex items-center justify-between">
                    <div className="flex items-center gap-4">
                        <button
                            className="lg:hidden p-2 text-gray-600 hover:bg-gray-100 rounded-lg"
                            onClick={() => setIsSidebarOpen(!isSidebarOpen)}
                        >
                            <Menu size={20} />
                        </button>

                        {/* Project Selector */}
                        <div className="relative">
                            <div
                                onClick={() => setShowProjectDropdown(!showProjectDropdown)}
                                className="flex items-center gap-2 px-3 py-1.5 bg-gray-50 border border-gray-200 rounded-lg cursor-pointer hover:bg-gray-100 transition-colors"
                            >
                                <Folder size={16} className="text-gray-500" />
                                <span className="text-sm font-semibold text-gray-700">
                                    {activeProject?.name || 'Select Project'}
                                </span>
                                <ChevronDown size={14} className="text-gray-400" />
                            </div>

                            {showProjectDropdown && (
                                <div className="absolute top-full left-0 mt-2 w-64 bg-white border border-gray-200 rounded-xl shadow-2xl z-50 py-2 animate-in fade-in zoom-in-95">
                                    <div className="px-3 py-2 text-xs font-bold text-gray-400 uppercase tracking-wider">Your Projects</div>
                                    <div className="max-h-60 overflow-y-auto">
                                        {projects.map((p) => (
                                            <div
                                                key={p.project_id}
                                                onClick={() => handleSelectProject(p)}
                                                className={`px-3 py-2 text-sm cursor-pointer hover:bg-gray-50 flex items-center gap-2 ${activeProject?.project_id === p.project_id ? 'bg-black/5 font-bold text-black' : 'text-gray-600'}`}
                                            >
                                                <div className={`w-1.5 h-1.5 rounded-full ${activeProject?.project_id === p.project_id ? 'bg-black' : 'bg-transparent'}`}></div>
                                                {p.name}
                                            </div>
                                        ))}
                                    </div>
                                    <div className="border-t border-gray-100 mt-2 pt-2">
                                        <button
                                            onClick={() => {
                                                setShowProjectDropdown(false)
                                                router.push('/projects')
                                            }}
                                            className="w-full text-left px-3 py-2 text-sm text-black font-semibold hover:bg-gray-50 flex items-center gap-2"
                                        >
                                            <Plus size={16} />
                                            Manage Projects
                                        </button>
                                    </div>
                                </div>
                            )}
                        </div>

                        <button
                            onClick={() => router.push('/projects')}
                            className="p-1.5 text-gray-500 hover:text-black hover:bg-gray-100 rounded-lg transition-all"
                            title="New Project"
                        >
                            <Plus size={20} />
                        </button>
                    </div>

                    <div className="flex items-center gap-3">
                        {/* User Profile Dropdown */}
                        <div className="relative">
                            <div
                                onClick={() => setShowUserDropdown(!showUserDropdown)}
                                className="flex items-center gap-2 px-3 py-1.5 rounded-full hover:bg-gray-100 transition-colors cursor-pointer border border-transparent hover:border-gray-200"
                            >
                                <div className="w-7 h-7 bg-black rounded-full flex items-center justify-center">
                                    <UserIcon size={14} className="text-white" />
                                </div>
                                <span className="text-xs font-bold text-gray-900 hidden sm:block">
                                    {user?.full_name || 'Loading...'}
                                </span>
                                <ChevronDown size={14} className={`text-gray-400 transition-transform ${showUserDropdown ? 'rotate-180' : ''}`} />
                            </div>

                            {showUserDropdown && (
                                <div className="absolute top-full right-0 mt-2 w-64 bg-white border border-gray-200 rounded-xl shadow-2xl z-50 py-4 animate-in fade-in slide-in-from-top-2">
                                    <div className="px-5 mb-4 border-b border-gray-100 pb-4">
                                        <div className="text-sm font-black text-black">{user?.full_name}</div>
                                        <div className="text-xs text-gray-500 font-mono mt-0.5">{user?.email}</div>
                                    </div>

                                    <div className="px-2 space-y-1">
                                        <div className="px-3 py-2 text-[10px] font-bold text-gray-400 uppercase tracking-widest">Account Details</div>
                                        <div className="px-3 py-2 bg-gray-50 rounded-lg border border-gray-100">
                                            <div className="text-[10px] text-gray-400 uppercase">User ID</div>
                                            <div className="text-xs font-mono font-bold text-black">#{user?.id}</div>
                                        </div>
                                    </div>

                                    <div className="border-t border-gray-100 mt-4 pt-2 px-2">

                                    </div>
                                </div>
                            )}
                        </div>

                        <div className="h-4 w-px bg-gray-200 mx-1"></div>
                        <button
                            onClick={handleLogout}
                            className="p-2 text-red-500 hover:bg-red-50 rounded-lg transition-colors"
                        >
                            <LogOut size={16} />
                        </button>
                    </div>
                </div>
            </header>

            {/* Sidebar */}
            <Sidebar isOpen={isSidebarOpen} setIsOpen={setIsSidebarOpen} />

            {/* Main Content */}
            <main
                className={`
          flex-1 min-w-0 overflow-x-hidden transition-all duration-300 ease-in-out
          ${isSidebarOpen ? 'lg:ml-64' : 'lg:ml-20'}
          pt-16 px-6 pb-8 lg:px-8
        `}
            >
                <div className="w-full max-w-7xl mx-auto">
                    {children}
                </div>
            </main>
        </div>
    )
}
