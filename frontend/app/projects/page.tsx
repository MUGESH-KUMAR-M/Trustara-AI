'use client'

import { useEffect, useState } from 'react'
import { useRouter } from 'next/navigation'
import { ArrowRight, Check, Folder, FolderPlus, Plus } from 'lucide-react'
import { projectsV1 } from '@/lib/api'
import type { V1Project } from '@/lib/types'
import {
    Alert, Button, Card, EmptyState, Modal, PageHeader, SkeletonCard,
} from '@/components/ui'
import { cn, relativeTime } from '@/lib/utils'
import { errorMessage } from '@/lib/errors'
import { readLocal } from '@/lib/storage'

/** A /v1 project, plus the legacy id the analysis pages still use (bridge period). */
type Project = {
    project_id: string
    legacy_id: string | null
    name: string
    description?: string | null
    created_at?: string | null
}

const fromV1 = (p: V1Project): Project => ({
    project_id: p.id, legacy_id: p.legacy_project_id, name: p.name, description: p.description, created_at: p.created_at,
})

function activate(p: Project) {
    localStorage.setItem('active_core_project_id', p.project_id)
    if (p.legacy_id) localStorage.setItem('active_project_id', p.legacy_id)
}

export default function ProjectsPage() {
    const router = useRouter()
    const [projects, setProjects] = useState<Project[]>([])
    const [loading, setLoading] = useState(true)
    const [creating, setCreating] = useState(false)
    const [showCreate, setShowCreate] = useState(false)
    const [name, setName] = useState('')
    const [description, setDescription] = useState('')
    const [error, setError] = useState('')
    const [activeId, setActiveId] = useState<string | null>(() => readLocal('active_core_project_id'))

    useEffect(() => {
        projectsV1.list()                    // `loading` starts true
            .then((list) => setProjects(list.map(fromV1)))
            .catch(() => setError('Could not load your projects. Please refresh.'))
            .finally(() => setLoading(false))
    }, [])

    async function handleCreate(e: React.FormEvent) {
        e.preventDefault()
        const trimmed = name.trim()
        if (!trimmed) return

        setCreating(true)
        setError('')
        try {
            const created = fromV1(await projectsV1.create(trimmed, description.trim() || undefined))
            setProjects((prev) => [created, ...prev])
            // A new project becomes the active one — that is what people expect
            activate(created)
            setActiveId(created.project_id)
            setName('')
            setDescription('')
            setShowCreate(false)
        } catch (err) {
            setError(errorMessage(err, 'Could not create the project.'))
        } finally {
            setCreating(false)
        }
    }

    function openProject(project: Project) {
        activate(project)
        router.push('/')
    }

    return (
        <div>
            <PageHeader
                icon={Folder}
                eyebrow="Workspaces"
                title="Projects"
                description="Each project keeps its own datasets, models, trust history and audit trail. Pick one to work in."
                actions={
                    <Button icon={Plus} onClick={() => setShowCreate(true)}>
                        New project
                    </Button>
                }
            />

            {error && <Alert tone="error" className="mb-5">{error}</Alert>}

            {loading ? (
                <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
                    <SkeletonCard /><SkeletonCard /><SkeletonCard />
                </div>
            ) : projects.length === 0 ? (
                <Card>
                    <EmptyState
                        icon={FolderPlus}
                        title="No projects yet"
                        description="Create your first project, then upload a dataset to start the trust pipeline."
                        action={
                            <Button icon={Plus} onClick={() => setShowCreate(true)}>
                                Create a project
                            </Button>
                        }
                    />
                </Card>
            ) : (
                <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4 stagger">
                    {projects.map((p) => {
                        const isActive = p.project_id === activeId
                        return (
                            <Card
                                key={p.project_id}
                                onClick={() => openProject(p)}
                                role="button"
                                tabIndex={0}
                                onKeyDown={(e) => {
                                    if (e.key === 'Enter' || e.key === ' ') {
                                        e.preventDefault()
                                        openProject(p)
                                    }
                                }}
                                className={cn(
                                    'group cursor-pointer flex flex-col h-full',
                                    isActive && 'border-brand-300 ring-1 ring-brand-200',
                                )}
                            >
                                <div className="flex items-start justify-between gap-3 mb-4">
                                    <span className={cn(
                                        'w-11 h-11 rounded-xl border flex items-center justify-center transition-colors duration-300',
                                        isActive
                                            ? 'bg-brand-50 border-brand-200'
                                            : 'bg-gray-100 border-gray-200 group-hover:bg-brand-50 group-hover:border-brand-200',
                                    )}>
                                        <Folder
                                            size={19}
                                            strokeWidth={2.1}
                                            className={cn(
                                                'transition-colors duration-300',
                                                isActive ? 'text-brand-600' : 'text-gray-400 group-hover:text-brand-600',
                                            )}
                                        />
                                    </span>
                                    {isActive && (
                                        <span className="badge badge-info">
                                            <Check size={11} strokeWidth={3} /> Active
                                        </span>
                                    )}
                                </div>

                                <h3 className="text-[15px] font-bold text-gray-900 leading-snug">
                                    {p.name}
                                </h3>
                                <p className="text-[13px] text-gray-500 mt-1.5 leading-relaxed flex-1 line-clamp-2">
                                    {p.description || 'No description'}
                                </p>

                                <div className="flex items-center justify-between gap-2 mt-5 pt-4 border-t border-gray-200">
                                    <span className="text-[11.5px] text-gray-400">
                                        Created {relativeTime(p.created_at)}
                                    </span>
                                    <span className="flex items-center gap-1 text-[12.5px] font-semibold text-brand-600">
                                        Open
                                        <ArrowRight
                                            size={13}
                                            strokeWidth={2.6}
                                            className="group-hover:translate-x-0.5 transition-transform"
                                        />
                                    </span>
                                </div>
                            </Card>
                        )
                    })}
                </div>
            )}

            <Modal
                open={showCreate}
                onClose={() => setShowCreate(false)}
                title="New project"
                description="A project is an isolated workspace. Nothing is shared between projects."
                size="sm"
                footer={
                    <>
                        <Button variant="secondary" onClick={() => setShowCreate(false)}>
                            Cancel
                        </Button>
                        <Button
                            onClick={handleCreate}
                            loading={creating}
                            disabled={!name.trim()}
                            icon={Plus}
                        >
                            Create project
                        </Button>
                    </>
                }
            >
                <form onSubmit={handleCreate} className="space-y-4">
                    <div>
                        <label className="label-custom" htmlFor="project-name">
                            Project name<span className="text-red-500 ml-0.5">*</span>
                        </label>
                        <input
                            id="project-name"
                            className="input-custom"
                            value={name}
                            onChange={(e) => setName(e.target.value)}
                            placeholder="Q3 credit-risk model"
                            autoFocus
                            required
                        />
                    </div>
                    <div>
                        <label className="label-custom" htmlFor="project-desc">
                            Description
                        </label>
                        <input
                            id="project-desc"
                            className="input-custom"
                            value={description}
                            onChange={(e) => setDescription(e.target.value)}
                            placeholder="What this workspace is for (optional)"
                        />
                    </div>
                </form>
            </Modal>
        </div>
    )
}
