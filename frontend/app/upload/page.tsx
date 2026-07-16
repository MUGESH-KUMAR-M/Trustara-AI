'use client'

import { useState } from 'react'
import { Upload as UploadIcon, FileText, CheckCircle, AlertTriangle, X, Loader2 } from 'lucide-react'
import { dataAPI } from '@/lib/api'

export default function UploadPage() {
  const [file, setFile] = useState<File | null>(null)
  const [uploading, setUploading] = useState(false)
  const [loadingBenchmark, setLoadingBenchmark] = useState<string | null>(null)
  const [healthCheck, setHealthCheck] = useState<any>(null)
  const [uploadData, setUploadData] = useState<any>(null)
  const [error, setError] = useState('')

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      setFile(e.target.files[0])
      setError('')
      setHealthCheck(null)
      setUploadData(null)
    }
  }

  const handleUpload = async () => {
    if (!file) return

    setUploading(true)
    setError('')

    try {
      // 1. Upload
      const activeProjectId = localStorage.getItem('active_project_id') || 'default'
      const data = await dataAPI.uploadFile(file, activeProjectId)
      setUploadData(data)
      localStorage.setItem('currentFileId', data.file_id)

      // 2. Run Health Check
      const health = await dataAPI.checkHealth(data.file_id)
      setHealthCheck(health)

    } catch (err: any) {
      setError(err.response?.data?.detail || 'Upload failed. Please try again.')
    } finally {
      setUploading(false)
    }
  }

  const handleLoadBenchmark = async (datasetName: string) => {
    setLoadingBenchmark(datasetName)
    setError('')
    setFile(null)
    
    try {
      const activeProjectId = localStorage.getItem('active_project_id') || 'default'
      const data = await dataAPI.loadBenchmark(datasetName, activeProjectId)
      setUploadData(data)
      localStorage.setItem('currentFileId', data.file_id)
      
      const health = await dataAPI.checkHealth(data.file_id)
      setHealthCheck(health)
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to load benchmark dataset.')
    } finally {
      setLoadingBenchmark(null)
    }
  }

  return (
    <div className="space-y-6">
      <div className="mb-8">
        <h1 className="text-3xl font-black text-black italic">Upload Data</h1>
        <p className="text-gray-500">Upload your CSV or Excel file for analysis</p>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
        {/* Upload Card */}
        <div className="card-custom p-8 h-fit">
          <div className="border-2 border-dashed border-gray-300 rounded-2xl p-10 text-center hover:border-black transition-all group">
            <input
              type="file"
              id="file-upload"
              className="hidden"
              accept=".csv,.xlsx,.xls,.json,.parquet"
              onChange={handleFileChange}
            />

            <label htmlFor="file-upload" className="cursor-pointer block">
              {file ? (
                <div className="flex flex-col items-center">
                  <div className="w-16 h-16 bg-black/5 rounded-2xl flex items-center justify-center mb-4 group-hover:bg-black group-hover:text-white transition-colors">
                    <FileText className="h-8 w-8 text-inherit" />
                  </div>
                  <p className="text-lg font-bold text-black">{file.name}</p>
                  <p className="text-sm font-mono text-gray-400 mt-1">{(file.size / 1024).toFixed(2)} KB</p>
                  <button
                    onClick={(e) => {
                      e.preventDefault()
                      setFile(null)
                      setHealthCheck(null)
                      setUploadData(null)
                    }}
                    className="mt-6 text-red-500 hover:text-red-700 text-xs font-black uppercase tracking-widest"
                  >
                    Remove File
                  </button>
                </div>
              ) : (
                <div className="flex flex-col items-center">
                  <div className="w-16 h-16 bg-gray-50 rounded-2xl flex items-center justify-center mb-4 group-hover:bg-black group-hover:text-white transition-colors">
                    <UploadIcon className="h-8 w-8 text-gray-400 text-inherit" />
                  </div>
                  <p className="text-lg font-bold text-black">Upload Dataset</p>
                  <p className="text-sm text-gray-400 mt-2">CSV, Excel files supported</p>
                </div>
              )}
            </label>
          </div>

          {error && (
            <div className="mt-4 p-4 bg-red-50 border border-red-100 text-red-600 rounded-xl flex items-center text-sm font-medium">
              <X className="h-4 w-4 mr-2" />
              {error}
            </div>
          )}

          <div className="mt-8">
            <button
              onClick={handleUpload}
              disabled={!file || uploading}
              className="w-full bg-black text-white py-4 rounded-xl font-black text-lg hover:scale-[1.02] active:scale-[0.98] transition-all disabled:opacity-50 disabled:hover:scale-100"
            >
              {uploading ? 'Analyzing Architecture...' : 'Analyze Data'}
            </button>
          </div>
          
          <div className="mt-8 pt-8 border-t border-gray-100">
            <h3 className="text-sm font-black uppercase tracking-widest text-gray-400 mb-4">Or use a benchmark dataset</h3>
            <div className="grid grid-cols-2 gap-2">
              <button 
                onClick={() => handleLoadBenchmark('adult')}
                disabled={!!loadingBenchmark || uploading}
                className="p-3 flex items-center justify-between text-left border border-gray-200 rounded-lg hover:border-black transition-colors group disabled:opacity-50"
              >
                <div>
                    <div className="font-bold text-black text-sm group-hover:underline">Adult Income</div>
                    <div className="text-[10px] text-gray-500 font-mono">Finance • Classify</div>
                </div>
                {loadingBenchmark === 'adult' && <Loader2 className="w-4 h-4 animate-spin text-black" />}
              </button>
              <button 
                onClick={() => handleLoadBenchmark('german')}
                disabled={!!loadingBenchmark || uploading}
                className="p-3 flex items-center justify-between text-left border border-gray-200 rounded-lg hover:border-black transition-colors group disabled:opacity-50"
              >
                <div>
                    <div className="font-bold text-black text-sm group-hover:underline">German Credit</div>
                    <div className="text-[10px] text-gray-500 font-mono">Lending • Classify</div>
                </div>
                {loadingBenchmark === 'german' && <Loader2 className="w-4 h-4 animate-spin text-black" />}
              </button>
              <button 
                onClick={() => handleLoadBenchmark('framingham')}
                disabled={!!loadingBenchmark || uploading}
                className="p-3 flex items-center justify-between text-left border border-gray-200 rounded-lg hover:border-black transition-colors group disabled:opacity-50"
              >
                <div>
                    <div className="font-bold text-black text-sm group-hover:underline">Framingham Heart</div>
                    <div className="text-[10px] text-gray-500 font-mono">Healthcare • Classify</div>
                </div>
                {loadingBenchmark === 'framingham' && <Loader2 className="w-4 h-4 animate-spin text-black" />}
              </button>
              <button 
                onClick={() => handleLoadBenchmark('compas')}
                disabled={!!loadingBenchmark || uploading}
                className="p-3 flex items-center justify-between text-left border border-gray-200 rounded-lg hover:border-black transition-colors group disabled:opacity-50"
              >
                <div>
                    <div className="font-bold text-black text-sm group-hover:underline">COMPAS</div>
                    <div className="text-[10px] text-gray-500 font-mono">Justice • Classify</div>
                </div>
                {loadingBenchmark === 'compas' && <Loader2 className="w-4 h-4 animate-spin text-black" />}
              </button>
              <button 
                onClick={() => handleLoadBenchmark('california_housing')}
                disabled={!!loadingBenchmark || uploading}
                className="p-3 flex items-center justify-between text-left border border-gray-200 rounded-lg hover:border-black transition-colors group disabled:opacity-50"
              >
                <div>
                    <div className="font-bold text-black text-sm group-hover:underline">California Housing</div>
                    <div className="text-[10px] text-gray-500 font-mono">Real Estate • Regress</div>
                </div>
                {loadingBenchmark === 'california_housing' && <Loader2 className="w-4 h-4 animate-spin text-black" />}
              </button>
              <button 
                onClick={() => handleLoadBenchmark('ibm_hr')}
                disabled={!!loadingBenchmark || uploading}
                className="p-3 flex items-center justify-between text-left border border-gray-200 rounded-lg hover:border-black transition-colors group disabled:opacity-50"
              >
                <div>
                    <div className="font-bold text-black text-sm group-hover:underline">IBM HR Attrition</div>
                    <div className="text-[10px] text-gray-500 font-mono">HR • Classify</div>
                </div>
                {loadingBenchmark === 'ibm_hr' && <Loader2 className="w-4 h-4 animate-spin text-black" />}
              </button>
              <button 
                onClick={() => handleLoadBenchmark('student_performance')}
                disabled={!!loadingBenchmark || uploading}
                className="p-3 flex items-center justify-between text-left border border-gray-200 rounded-lg hover:border-black transition-colors group disabled:opacity-50"
              >
                <div>
                    <div className="font-bold text-black text-sm group-hover:underline">Student Perf.</div>
                    <div className="text-[10px] text-gray-500 font-mono">Education • Regress</div>
                </div>
                {loadingBenchmark === 'student_performance' && <Loader2 className="w-4 h-4 animate-spin text-black" />}
              </button>
              <button 
                onClick={() => handleLoadBenchmark('medical_cost')}
                disabled={!!loadingBenchmark || uploading}
                className="p-3 flex items-center justify-between text-left border border-gray-200 rounded-lg hover:border-black transition-colors group disabled:opacity-50"
              >
                <div>
                    <div className="font-bold text-black text-sm group-hover:underline">Medical Cost</div>
                    <div className="text-[10px] text-gray-500 font-mono">Insurance • Regress</div>
                </div>
                {loadingBenchmark === 'medical_cost' && <Loader2 className="w-4 h-4 animate-spin text-black" />}
              </button>
            </div>
            
            <h3 className="text-sm font-black uppercase tracking-widest text-gray-400 mt-6 mb-4">Supported Formats</h3>
            <div className="flex flex-wrap gap-2">
                <span className="px-3 py-1 bg-gray-100 text-gray-600 rounded-md text-xs font-mono font-bold">CSV</span>
                <span className="px-3 py-1 bg-gray-100 text-gray-600 rounded-md text-xs font-mono font-bold">Excel</span>
                <span className="px-3 py-1 bg-gray-100 text-gray-600 rounded-md text-xs font-mono font-bold">JSON</span>
                <span className="px-3 py-1 bg-gray-100 text-gray-600 rounded-md text-xs font-mono font-bold">Parquet</span>
                <span className="px-3 py-1 bg-gray-100 text-gray-600 rounded-md text-xs font-mono font-bold">SQL</span>
                <span className="px-3 py-1 bg-gray-100 text-gray-600 rounded-md text-xs font-mono font-bold">URL</span>
            </div>
          </div>
        </div>

        {/* Health Check Results Brief */}
        {healthCheck && (
          <div className="card-custom p-8 animate-slide-up h-fit bg-black text-white">
            <div className="flex items-center justify-between mb-8">
              <h2 className="text-xl font-black uppercase tracking-widest">Health Synopsis</h2>
              <div className="w-16 h-16 rounded-full border-4 border-white/20 flex items-center justify-center text-xl font-black">
                {healthCheck.overall_score}
              </div>
            </div>

            <div className="grid grid-cols-2 gap-4 mb-8">
              <div className="bg-white/10 p-4 rounded-xl">
                <div className="text-[10px] font-bold uppercase text-white/40 mb-1">Total Rows</div>
                <div className="text-2xl font-black">{healthCheck.schema.total_rows.toLocaleString()}</div>
              </div>
              <div className="bg-white/10 p-4 rounded-xl">
                <div className="text-[10px] font-bold uppercase text-white/40 mb-1">Duplicates</div>
                <div className="text-2xl font-black">{healthCheck.duplicates.count}</div>
              </div>
            </div>

            {healthCheck.recommendations.length > 0 && (
              <div className="space-y-3">
                <h3 className="text-[10px] font-black uppercase tracking-widest text-white/40">Critical Recommendations</h3>
                <div className="space-y-2">
                  {healthReportRecommendations(healthCheck.recommendations).map((rec: string, i: number) => (
                    <div key={i} className="flex items-start gap-3 bg-red-500/20 border border-red-500/30 p-3 rounded-lg text-xs leading-relaxed">
                      <AlertTriangle className="h-3.5 w-3.5 flex-shrink-0 mt-0.5 text-red-400" />
                      <span>{rec}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Data Preview Table */}
      {uploadData && uploadData.preview && (
        <div className="card-custom overflow-hidden animate-slide-up">
          <div className="p-6 border-b border-gray-100 flex items-center justify-between">
            <h2 className="text-lg font-black uppercase tracking-widest">Data Preview</h2>
            <div className="text-xs font-bold text-gray-400 px-3 py-1 bg-gray-50 rounded-full">
              Showing first {uploadData.preview.length} rows
            </div>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="bg-gray-50/50">
                  {uploadData.column_names.map((col: string) => (
                    <th key={col} className="px-6 py-4 text-[10px] font-black uppercase tracking-widest text-gray-400 border-b border-gray-100">
                      <div className="flex flex-col">
                        <span>{col}</span>
                        <span className="text-[8px] font-bold text-gray-500 mt-1">{uploadData.dtypes[col]}</span>
                      </div>
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-50">
                {uploadData.preview.map((row: any, i: number) => (
                  <tr key={i} className="hover:bg-gray-50/50 transition-colors">
                    {uploadData.column_names.map((col: string) => (
                      <td key={col} className="px-6 py-4 text-sm text-gray-600 font-medium">
                        {row[col] === null || row[col] === undefined ? <span className="text-gray-400 italic">null</span> : typeof row[col] === 'number' ? row[col].toFixed(4) : row[col].toString()}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}


      {healthCheck && (
        <button
          onClick={() => window.location.href = '/health'}
          className="btn-primary w-full py-4 text-lg mt-8 animate-in fade-in slide-in-from-bottom-4"
        >
          Next: Check Data Health →
        </button>
      )}
    </div>
  )
}

// Helper to clean up formatting from API recommendations list
function healthReportRecommendations(recs: string[]) {
  return recs.filter(r => r.length > 5 && !r.includes('📋'))
}

function StatBox({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="bg-gray-50 p-4 rounded-lg">
      <p className="text-sm text-gray-500">{label}</p>
      <p className="text-2xl font-bold text-black">{value}</p>
    </div>
  )
}