import { AlertCircle, CheckCircle2, Info, Activity } from 'lucide-react'

interface DataHealthCardProps {
  healthReport: {
    overall_score: number
    schema: {
      total_rows: number
      total_columns: number
    }
    missing_values: {
      total_missing: number
      columns_with_missing: number
      missing_percentage: string
    }
    duplicates: {
      count: number
      percentage: string
    }
    outliers?: {
      columns_with_outliers: number
      details: Record<string, any>
    }
    distributions?: Record<string, {
      skewness: string
      kurtosis: string
      is_normal: boolean
      recommendation: string
    }>
    critical_issues?: string[]
  }
}

export default function DataHealthCard({ healthReport }: DataHealthCardProps) {
  const score = healthReport?.overall_score ?? 0

  const getScoreColor = (score: number) => {
    if (score >= 80) return 'text-green-500'
    if (score >= 60) return 'text-yellow-500'
    return 'text-red-500'
  }

  return (
    <div className="space-y-6">
      {/* Primary Score Deck */}
      <div className="grid lg:grid-cols-3 gap-6">
        <div className="card-custom p-8 flex flex-col items-center justify-center bg-black text-white lg:col-span-1">
          <div className="text-[10px] font-black uppercase tracking-[0.3em] mb-8 text-white/40">Reliability Score</div>
          <div className={`text-8xl font-black tracking-tighter mb-4 ${getScoreColor(score)}`}>
            {score}
          </div>
          <div className="flex items-center gap-2 px-4 py-1.5 bg-white/10 rounded-full text-xs font-bold">
            {score >= 80 ? <CheckCircle2 size={14} className="text-green-400" /> : <AlertCircle size={14} className="text-yellow-400" />}
            {score >= 80 ? 'Production Ready' : 'Optimization Required'}
          </div>
        </div>

        <div className="lg:col-span-2 grid grid-cols-2 gap-4">
          <MetricBlock label="Engine Volume" value={healthReport?.schema?.total_rows?.toLocaleString() ?? 0} sub="Total rows processed" />
          <MetricBlock label="Data Width" value={healthReport?.schema?.total_columns ?? 0} sub="Active feature columns" />
          <MetricBlock label="Missing Nodes" value={healthReport?.missing_values?.total_missing ?? 0} sub={`${healthReport?.missing_values?.missing_percentage ?? '0%'} sparsity`} highlight={(healthReport?.missing_values?.total_missing ?? 0) > 0} />
          <MetricBlock label="Redundancy" value={healthReport?.duplicates?.count ?? 0} sub={`${healthReport?.duplicates?.percentage ?? '0%'} duplication`} highlight={(healthReport?.duplicates?.count ?? 0) > 0} />
        </div>
      </div>

      {/* Distribution Intelligence */}
      {healthReport.distributions && (
        <div className="card-custom overflow-hidden">
          <div className="px-8 py-6 border-b border-gray-100 flex items-center justify-between">
            <div className="flex items-center gap-3">
              <Activity className="text-blue-500" size={20} />
              <h3 className="text-sm font-black uppercase tracking-widest">Distribution Analysis</h3>
            </div>
          </div>
          <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-px bg-gray-100">
            {Object.entries(healthReport?.distributions ?? {}).map(([col, data]) => (
              <div key={col} className="bg-white p-6 hover:bg-gray-50/50 transition-colors">
                <div className="text-xs font-bold text-gray-400 mb-2 truncate">{col}</div>
                <div className="flex items-end justify-between mb-4">
                  <div className="text-xl font-black tracking-tight">{data.skewness}</div>
                  <div className={`text-[10px] font-bold px-2 py-0.5 rounded-full ${data.is_normal ? 'bg-green-50 text-green-600' : 'bg-orange-50 text-orange-600'}`}>
                    {data.is_normal ? 'Gaussian' : 'Non-Gaussian'}
                  </div>
                </div>
                <div className="text-[10px] text-gray-500 leading-relaxed italic border-t border-gray-50 pt-3 mt-3">
                  <span className="font-bold text-gray-700">Rec:</span> {data.recommendation}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Critical Anomalies */}
      {healthReport.critical_issues && healthReport.critical_issues.length > 0 && (
        <div className="bg-red-500 p-8 rounded-[32px] text-white overflow-hidden relative group">
          <div className="absolute -right-16 -top-16 bg-white/10 w-64 h-64 rounded-full blur-3xl group-hover:scale-150 transition-transform duration-1000"></div>
          <div className="relative z-10">
            <h3 className="text-lg font-black uppercase tracking-widest mb-6 flex items-center gap-3">
              <AlertCircle />
              Critical Integrity Threats
            </h3>
            <div className="grid md:grid-cols-2 gap-4">
              {healthReport.critical_issues.map((issue, i) => (
                <div key={i} className="flex gap-3 bg-black/10 backdrop-blur-md p-4 rounded-xl border border-white/10 text-sm font-bold">
                  <span className="text-white/40">0{i + 1}</span>
                  {issue}
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

function MetricBlock({ label, value, sub, highlight = false }: { label: string; value: string | number; sub: string; highlight?: boolean }) {
  return (
    <div className={`card-custom p-6 border-l-4 transition-all ${highlight ? 'border-l-orange-500' : 'border-l-black hover:border-l-blue-500'}`}>
      <div className="text-[10px] font-bold text-gray-400 uppercase tracking-widest mb-1">{label}</div>
      <div className="text-3xl font-black mb-1">{value}</div>
      <div className="text-[10px] font-bold text-gray-500 uppercase tracking-tighter">{sub}</div>
    </div>
  )
}