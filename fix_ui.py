import os

with open('frontend/app/upload/page.tsx', 'r', encoding='utf-8') as f:
    text = f.read()

adult_block = """              <button 
                onClick={() => handleLoadBenchmark('adult')}
                disabled={!!loadingBenchmark || uploading}
                className="p-3 flex items-center justify-between text-left border border-gray-200 rounded-lg hover:border-black transition-colors group disabled:opacity-50"
              >
                <div>
                    <div className="font-bold text-black text-sm group-hover:underline">Adult Income</div>
                    <div className="text-[10px] text-gray-500 font-mono">Finance • Classify</div>
                </div>
                {loadingBenchmark === 'adult' && <Loader2 className="w-4 h-4 animate-spin text-black" />}
              </button>"""

german_fram_block = """              <button 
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
              </button>"""

text = text.replace(adult_block, adult_block + '\n' + german_fram_block)

with open('frontend/app/upload/page.tsx', 'w', encoding='utf-8') as f:
    f.write(text)

with open('frontend/app/trust/page.tsx', 'r', encoding='utf-8') as f:
    text2 = f.read()

# Make trust page monochrome
text2 = text2.replace(
'''function gradeColor(grade: string) {
  const g = grade?.toLowerCase() ?? ''
  if (g === 'excellent') return 'text-green-600 bg-green-50 border-green-200'
  if (g === 'good')      return 'text-blue-600 bg-blue-50 border-blue-100'
  if (g === 'fair')      return 'text-yellow-600 bg-yellow-50 border-yellow-200'
  return 'text-red-600 bg-red-50 border-red-200'
}''',
'''function gradeColor(grade: string) {
  return 'text-black bg-white border-black'
}'''
)

text2 = text2.replace(
'''function scoreColor(s: number) {
  if (s >= 80) return 'bg-green-500'
  if (s >= 60) return 'bg-blue-500'
  if (s >= 40) return 'bg-yellow-500'
  return 'bg-red-500'
}''',
'''function scoreColor(s: number) {
  return 'bg-black'
}'''
)

text2 = text2.replace(
'''  const ringColor = score >= 80 ? '#22c55e' : score >= 60 ? '#3b82f6' : score >= 40 ? '#eab308' : '#ef4444' ''',
'''  const ringColor = '#000000' '''
)

text2 = text2.replace('bg-gradient-to-r from-blue-50 to-indigo-50 border-blue-100', 'bg-white border-black')
text2 = text2.replace('text-blue-600', 'text-black')
text2 = text2.replace('bg-blue-600', 'bg-black')
text2 = text2.replace('border-blue-100', 'border-gray-200')
text2 = text2.replace('bg-blue-50', 'bg-gray-50')
text2 = text2.replace('text-blue-500', 'text-black')
text2 = text2.replace('text-blue-700', 'text-black')
text2 = text2.replace('bg-orange-50', 'bg-gray-50')
text2 = text2.replace('text-orange-500', 'text-black')
text2 = text2.replace('text-orange-700', 'text-black')
text2 = text2.replace('border-orange-100', 'border-gray-200')
text2 = text2.replace('bg-yellow-50', 'bg-gray-50')
text2 = text2.replace('text-yellow-600', 'text-black')
text2 = text2.replace('text-yellow-700', 'text-black')
text2 = text2.replace('text-yellow-500', 'text-black')
text2 = text2.replace('border-yellow-100', 'border-gray-200')
text2 = text2.replace('bg-green-500', 'bg-black')
text2 = text2.replace('text-green-600', 'text-black')
text2 = text2.replace('text-red-600', 'text-black')
text2 = text2.replace('text-red-500', 'text-black')
text2 = text2.replace('bg-red-500', 'bg-black')
text2 = text2.replace('text-yellow-400 fill-yellow-400', 'text-black fill-black')
text2 = text2.replace('text-purple-600', 'text-black')
text2 = text2.replace('bg-purple-600', 'bg-black')
text2 = text2.replace('hover:bg-purple-700', 'hover:bg-gray-800')
text2 = text2.replace('shadow-purple-100', 'shadow-gray-200')

with open('frontend/app/trust/page.tsx', 'w', encoding='utf-8') as f:
    f.write(text2)

print("Done")
