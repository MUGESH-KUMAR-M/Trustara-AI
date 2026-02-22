'use client'

import Link from 'next/link'
import {
  ArrowRight,
  Shield,
  BarChart3,
  Brain,
  FileCheck,
  TrendingUp,
  Sparkles,
  Zap,
  Lock,
  Layers,
  Database,
  Activity,
  Cpu,
  Globe
} from 'lucide-react'

export default function HomePage() {
  return (
    <div className="space-y-32 pb-24 overflow-x-hidden">
      {/* Hero Section - The Innovation Hub */}
      <section className="relative pt-24 text-center px-4 max-w-6xl mx-auto">
        <div className="absolute top-0 left-1/2 -translate-x-1/2 w-[800px] h-[400px] bg-gradient-to-b from-gray-100/50 to-transparent rounded-full blur-3xl -z-10 opacity-60"></div>

        <div className="inline-flex items-center gap-2 mb-8 px-4 py-1.5 bg-black/[0.03] border border-black/5 rounded-full text-[12px] font-bold uppercase tracking-[0.2em] text-black">
          <Sparkles className="w-3.5 h-3.5 text-black" />
          The Future of Trustworthy AI
        </div>

        <h1 className="text-7xl font-black mb-8 leading-[1.1] tracking-tight text-black">
          Innovation in <span className="bg-clip-text text-transparent bg-gradient-to-r from-black via-gray-700 to-black animate-gradient">Responsible AI</span>
        </h1>

        <p className="text-xl text-gray-500 mb-12 max-w-3xl mx-auto leading-relaxed">
          The Trustara AI Platform is an end-to-end ecosystem engineered for total transparency,
          rigorous data auditing, and explainable neural architectures.
          Move from black-box uncertainty to enterprise-grade trust.
        </p>

        <div className="flex flex-col sm:flex-row gap-4 justify-center">
          <Link
            href="/upload"
            className="group relative px-10 py-5 bg-black text-white rounded-xl font-black text-lg transition-all hover:scale-[1.02] active:scale-[0.98] overflow-hidden"
          >
            <span className="relative z-10 flex items-center gap-3">
              Start Building <ArrowRight className="w-5 h-5 group-hover:translate-x-1 transition-transform" />
            </span>
            <div className="absolute inset-0 bg-gradient-to-r from-white/0 via-white/10 to-white/0 -translate-x-full group-hover:translate-x-full transition-transform duration-1000"></div>
          </Link>

          <button
            onClick={() => {
              document.getElementById('innovation')?.scrollIntoView({ behavior: 'smooth' })
            }}
            className="px-10 py-5 bg-white border border-gray-200 text-black rounded-xl font-black text-lg transition-all hover:bg-gray-50 hover:border-black/20"
          >
            Explore Innovation
          </button>
        </div>

        {/* Dynamic Stats Grid */}
        <div className="mt-24 grid grid-cols-2 lg:grid-cols-4 gap-px bg-gray-200 border-y border-gray-200 overflow-hidden rounded-2xl shadow-sm">
          <StatBox label="Audit Latency" value="< 10ms" icon={<Zap className="w-4 h-4" />} />
          <StatBox label="Trust Accuracy" value="99.9%" icon={<Shield className="w-4 h-4" />} />
          <StatBox label="Data Integrity" value="Immutable" icon={<Lock className="w-4 h-4" />} />
          <StatBox label="Model Cards" value="Auto-Gen" icon={<FileCheck className="w-4 h-4" />} />
        </div>
      </section>

      {/* Innovation Hub - Technical Highlights */}
      <section id="innovation" className="px-6 max-w-7xl mx-auto">
        <div className="mb-20">
          <h2 className="text-sm font-black text-black uppercase tracking-[0.3em] mb-4">Innovation Hub</h2>
          <h1 className="text-5xl font-black text-black">Redefining AI Reliability.</h1>
        </div>

        <div className="grid lg:grid-cols-3 gap-8">
          <InnovationCard
            icon={<Cpu className="w-8 h-8" />}
            title="Explainable Engine"
            description="Our proprietary SHAP kernel provides real-time feature attribution, giving every prediction a clear, human-readable rationale."
            tags={["XAI", "Transparency"]}
          />
          <InnovationCard
            icon={<Layers className="w-8 h-8" />}
            title="Data Health Ops"
            description="Autonomous data quality monitoring that detects drift, bias, and outliers before they compromise your model's integrity."
            tags={["Data Drift", "Bias Detection"]}
          />
          <InnovationCard
            icon={<Globe className="w-8 h-8" />}
            title="Governance API"
            description="A unified layer for compliance auditing, versioned data lineage, and automated model card generation for seamless reporting."
            tags={["Compliance", "Auditability"]}
          />
        </div>
      </section>

      {/* How It Works - The Modern Workflow */}
      <section className="bg-black text-white py-32 overflow-hidden relative">
        <div className="absolute top-0 left-0 w-full h-full bg-[radial-gradient(circle_at_30%_50%,rgba(255,255,255,0.05),transparent)] pointer-events-none"></div>
        <div className="px-6 max-w-6xl mx-auto relative z-10">
          <div className="text-center mb-24">
            <h2 className="text-4xl font-black mb-6">Autonomous Trust Workflow</h2>
            <p className="text-gray-400 text-xl max-w-2xl mx-auto">
              Our streamlined pipeline transforms raw data into mission-critical intelligence using a rigorous, verifiable process.
            </p>
          </div>

          <div className="relative">
            {/* Background Line */}
            <div className="absolute top-1/2 left-0 w-full h-px bg-gray-800 hidden lg:block"></div>

            <div className="grid lg:grid-cols-5 gap-12 lg:gap-8">
              <Workstep
                number="01"
                title="Ingestion"
                desc="Smart data ingestion with automatic schema profiling."
                icon={<Database />}
              />
              <Workstep
                number="02"
                title="Validation"
                desc="15+ health checks for zero-trust data quality."
                icon={<Activity />}
              />
              <Workstep
                number="03"
                title="Exploration"
                desc="AI-driven EDA with natural language reasoning."
                icon={<Sparkles />}
              />
              <Workstep
                number="04"
                title="Synthesize"
                desc="Training explainable models with verified integrity."
                icon={<Brain />}
              />
              <Workstep
                number="05"
                title="Audit"
                desc="Immutable logs and automated compliance reports."
                icon={<FileCheck />}
              />
            </div>
          </div>
        </div>
      </section>

      {/* Real-World Innovation */}
      <section className="px-6 max-w-7xl mx-auto">
        <div className="flex flex-col md:flex-row md:items-end justify-between mb-20 gap-8">
          <div className="max-w-xl">
            <h2 className="text-sm font-black text-black uppercase tracking-[0.3em] mb-4">Case Studies</h2>
            <h1 className="text-5xl font-black text-black leading-tight">Innovation at Work.</h1>
          </div>
          <p className="text-gray-500 text-lg max-w-md">
            Discover how global organizations are using the Trustara AI Platform to scale responsible AI.
          </p>
        </div>

        <div className="grid md:grid-cols-3 gap-10">
          <CaseStudy
            category="FinTech"
            title="Lending Trust"
            metric="89%"
            result="Reduction in Unjust Bias"
          />
          <CaseStudy
            category="HealthTech"
            title="Neural Diagnositcs"
            metric="100%"
            result="Full Decision Auditability"
          />
          <CaseStudy
            category="Supply Chain"
            title="Predictive Ops"
            metric="92%"
            result="Trust Index Increase"
          />
        </div>
      </section>

      {/* Modern CTA */}
      <section className="px-6">
        <div className="max-w-6xl mx-auto bg-black rounded-[40px] p-24 text-center relative overflow-hidden group">
          <div className="absolute inset-0 bg-gradient-to-tr from-gray-900 to-black group-hover:scale-105 transition-transform duration-1000"></div>
          <div className="relative z-10">
            <h2 className="text-6xl font-black text-white mb-8 tracking-tighter italic">Ready to innovate?</h2>
            <p className="text-gray-400 text-xl mb-12 max-w-2xl mx-auto">
              Deployment takes minutes. Building trust lasts a lifetime. Start your free transformation today.
            </p>
            <Link
              href="/upload"
              className="inline-flex items-center gap-4 px-12 py-6 bg-white text-black font-black text-xl rounded-2xl hover:bg-gray-100 transition-all shadow-xl hover:shadow-white/10"
            >
              Get Started Now <ArrowRight size={24} />
            </Link>
          </div>
        </div>
      </section>
    </div>
  )
}

function StatBox({ label, value, icon }: { label: string; value: string; icon: React.ReactNode }) {
  return (
    <div className="bg-white p-8 flex flex-col items-center justify-center gap-2 group hover:bg-gray-50 transition-colors">
      <div className="flex items-center gap-2 text-gray-400">
        {icon}
        <span className="text-[10px] font-black uppercase tracking-widest">{label}</span>
      </div>
      <div className="text-3xl font-black text-black tracking-tighter">{value}</div>
    </div>
  )
}

function InnovationCard({ icon, title, description, tags }: { icon: any, title: string, description: string, tags: string[] }) {
  return (
    <div className="group p-10 bg-white border border-gray-100 rounded-[32px] hover:border-black transition-all duration-500 shadow-sm hover:shadow-2xl">
      <div className="w-16 h-16 bg-gray-50 rounded-2xl mb-8 flex items-center justify-center text-black group-hover:bg-black group-hover:text-white transition-colors duration-500">
        {icon}
      </div>
      <h3 className="text-2xl font-black mb-4 text-black">{title}</h3>
      <p className="text-gray-500 leading-relaxed mb-8">{description}</p>
      <div className="flex flex-wrap gap-2">
        {tags.map(tag => (
          <span key={tag} className="px-3 py-1 bg-gray-50 rounded-full text-[10px] font-bold text-gray-500 uppercase tracking-widest group-hover:bg-gray-100 group-hover:text-black">
            {tag}
          </span>
        ))}
      </div>
    </div>
  )
}

function Workstep({ number, title, desc, icon }: { number: string, title: string, desc: string, icon: any }) {
  return (
    <div className="relative group text-center lg:text-left">
      <div className="w-14 h-14 bg-gray-900 rounded-2xl mb-6 flex items-center justify-center text-gray-400 group-hover:text-white group-hover:bg-gray-800 transition-all mx-auto lg:mx-0 border border-gray-800">
        {icon}
      </div>
      <div className="text-[12px] font-black text-gray-600 mb-2">{number}</div>
      <h3 className="text-xl font-black mb-3 text-white">{title}</h3>
      <p className="text-gray-500 text-sm leading-relaxed">{desc}</p>
    </div>
  )
}

function CaseStudy({ category, title, metric, result }: { category: string, title: string, metric: string, result: string }) {
  return (
    <div className="p-8 border-b-2 border-gray-100 hover:border-black transition-colors group cursor-default">
      <div className="text-[10px] font-bold text-gray-400 uppercase tracking-widest mb-4 group-hover:text-black transition-colors">{category}</div>
      <h3 className="text-2xl font-black text-black mb-8">{title}</h3>
      <div className="flex items-end gap-3 text-black">
        <span className="text-4xl font-black italic tracking-tighter leading-none">{metric}</span>
        <span className="text-sm font-bold text-gray-500 mb-1">{result}</span>
      </div>
    </div>
  )
}