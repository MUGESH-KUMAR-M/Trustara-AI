'use client'

import { useState, useEffect } from 'react'
import { useRouter } from 'next/navigation'
import { Plus, Folder, Calendar, ArrowRight, Loader2 } from 'lucide-react'
import { projectAPI } from '@/lib/api'

export default function ProjectsPage() {
    const router = useRouter()
    const [projects, setProjects] = useState<any[]>([])
    const [loading, setLoading] = useState(true)
    const [creating, setCreating] = useState(false)
    const [newProjectName, setNewProjectName] = useState('')

    useEffect(() => {
        fetchProjects()
    }, [])

    async function fetchProjects() {
        try {
            const data = await projectAPI.list()
            setProjects(data)
        } catch (error) {
            console.error('Failed to fetch projects', error)
        } finally {
            setLoading(false)
        }
    }

    async function handleCreateProject(e: React.FormEvent) {
        e.preventDefault()
        if (!newProjectName.trim()) return

        setCreating(true)
        try {
            const newProject = await projectAPI.create(newProjectName)
            setProjects([newProject, ...projects])
            setNewProjectName('')
        } catch (error) {
            console.error('Failed to create project', error)
        } finally {
            setCreating(false)
        }
    }

    function selectProject(projectId: string) {
        localStorage.setItem('active_project_id', projectId)
        router.push('/')
    }

    return (
        <div className="max-w-5xl mx-auto py-10 px-4">
            <div className="flex items-center justify-between mb-10">
                <div>
                    <h1 className="text-3xl font-black text-black italic">My Projects</h1>
                    <p className="text-gray-500 text-lg">Select a project to start analyzing your data</p>
                </div>

                <form onSubmit={handleCreateProject} className="flex gap-2">
                    <input
                        type="text"
                        value={newProjectName}
                        onChange={(e) => setNewProjectName(e.target.value)}
                        placeholder="Project Name"
                        className="px-4 py-2 border border-gray-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-black/5"
                    />
                    <button
                        type="submit"
                        disabled={creating || !newProjectName.trim()}
                        className="bg-black text-white px-6 py-2 rounded-xl font-medium hover:bg-gray-800 transition-colors flex items-center gap-2 disabled:opacity-50"
                    >
                        {creating ? <Loader2 size={18} className="animate-spin" /> : <Plus size={18} />}
                        New Project
                    </button>
                </form>
            </div>

            {loading ? (
                <div className="flex justify-center py-20">
                    <Loader2 className="w-10 h-10 animate-spin text-black" />
                </div>
            ) : projects.length === 0 ? (
                <div className="text-center py-20 bg-white border border-dashed border-gray-300 rounded-3xl">
                    <Folder className="w-16 h-16 text-gray-300 mx-auto mb-4" />
                    <h3 className="text-xl font-semibold text-gray-900 mb-2">No projects yet</h3>
                    <p className="text-gray-500">Create your first project to get started</p>
                </div>
            ) : (
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
                    {projects.map((project) => (
                        <div
                            key={project.project_id}
                            onClick={() => selectProject(project.project_id)}
                            className="bg-white border border-gray-100 p-8 rounded-3xl shadow-sm hover:shadow-xl hover:border-black/10 transition-all cursor-pointer group flex flex-col h-full"
                        >
                            <div className="w-12 h-12 bg-gray-50 rounded-2xl flex items-center justify-center mb-6 group-hover:bg-black group-hover:text-white transition-colors">
                                <Folder size={24} />
                            </div>
                            <h3 className="text-xl font-bold text-black mb-2">{project.name}</h3>
                            <p className="text-gray-500 text-sm mb-6 flex-1 line-clamp-2">
                                {project.description || 'No description provided'}
                            </p>
                            <div className="flex items-center justify-between mt-auto pt-6 border-t border-gray-50 text-xs text-gray-400">
                                <div className="flex items-center gap-1">
                                    <Calendar size={12} />
                                    <span>Joined 2024</span>
                                </div>
                                <div className="flex items-center gap-1 font-bold text-black group-hover:translate-x-1 transition-transform">
                                    Open <ArrowRight size={12} />
                                </div>
                            </div>
                        </div>
                    ))}
                </div>
            )}
        </div>
    )
}
