'use client'

import Link from 'next/link'
import { usePathname } from 'next/navigation'
import {
  Home,
  Upload,
  Heart,
  Search,
  Brain,
  MessageSquare,
  FileCheck,
  Shield,
  ChevronLeft,
  ChevronRight,
  LogOut,
  Scale,
  Clock
} from 'lucide-react'
import { auth } from '@/lib/auth'
import { useRouter } from 'next/navigation'

const navigation = [
  { name: 'Home', href: '/', icon: Home },
  { name: 'Upload Data', href: '/upload', icon: Upload },
  { name: 'Data Health', href: '/health', icon: Heart },
  { name: 'Explore Data', href: '/explore', icon: Search },
  { name: 'Fairness', href: '/fairness', icon: Scale },
  { name: 'Build Model', href: '/models', icon: Brain },
  { name: 'Temporal XAI', href: '/temporal', icon: Clock },
  { name: 'Explain Predictions', href: '/explain', icon: MessageSquare },
  { name: 'Trust Monitoring', href: '/trust', icon: Shield },
  { name: 'Audit Trail', href: '/audit', icon: FileCheck },
]

interface SidebarProps {
  isOpen: boolean
  setIsOpen: (value: boolean) => void
}

export default function Sidebar({ isOpen, setIsOpen }: SidebarProps) {
  const pathname = usePathname()
  const router = useRouter()

  const handleLogout = () => {
    auth.logout()
    router.push('/login')
  }

  return (
    <div
      className={`
        fixed left-0 top-0 h-screen bg-white border-r border-gray-200 flex flex-col z-40
        transition-all duration-300 ease-in-out shadow-lg
        ${isOpen ? 'w-64' : 'w-20'}
        hidden lg:flex
      `}
    >
      {/* Toggle Button */}
      <button
        onClick={() => setIsOpen(!isOpen)}
        className="absolute -right-3 top-10 bg-white border border-gray-200 rounded-full p-1 shadow-md hover:bg-gray-50 z-50 text-gray-500"
      >
        {isOpen ? <ChevronLeft size={16} /> : <ChevronRight size={16} />}
      </button>

      {/* Logo & Branding */}
      <div className={`p-6 border-b border-gray-200 flex items-center ${!isOpen && 'justify-center'}`}>
        <Link href="/" className="block group">
          <div className="flex items-center gap-3">
            <div className="p-2 bg-black rounded-lg group-hover:bg-gray-800 transition-colors shrink-0">
              <Shield className="w-6 h-6 text-white" />
            </div>
            {isOpen && (
              <div className="fade-in">
                <h1 className="text-xl font-bold text-black whitespace-nowrap">Trustara AI</h1>
                <p className="text-xs text-gray-600">Platform</p>
              </div>
            )}
          </div>
        </Link>
      </div>

      {/* Navigation Links */}
      <nav className="flex-1 p-3 space-y-1 overflow-y-auto overflow-x-hidden">
        {navigation.map((item) => {
          const isActive = pathname === item.href
          const Icon = item.icon

          return (
            <Link
              key={item.name}
              href={item.href}
              className={`
                flex items-center gap-3 px-3 py-3 rounded-lg transition-all duration-200 font-medium
                ${isActive
                  ? 'bg-black text-white shadow-md'
                  : 'text-gray-700 hover:bg-gray-100 hover:text-black'
                }
                ${!isOpen && 'justify-center'}
              `}
              title={!isOpen ? item.name : ''}
            >
              <Icon className="w-5 h-5 flex-shrink-0" />
              {isOpen && <span className="whitespace-nowrap fade-in">{item.name}</span>}
            </Link>
          )
        })}
      </nav>
    </div>
  )
}