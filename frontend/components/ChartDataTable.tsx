/**
 * The accessible companion to a chart: the same numbers as a table, behind a
 * native disclosure so it costs no space until opened (CLAUDE.md: every chart
 * is paired with a data table).
 */
export default function ChartDataTable({
    caption,
    columns,
    rows,
}: {
    caption: string
    columns: string[]
    rows: (string | number)[][]
}) {
    return (
        <details className="mt-3 group">
            <summary className="cursor-pointer select-none text-[12px] font-semibold text-gray-500 hover:text-gray-700">
                View as table
            </summary>
            <div className="mt-2 max-h-64 overflow-auto rounded-lg border border-gray-200">
                <table className="w-full text-[12px]">
                    <caption className="sr-only">{caption}</caption>
                    <thead className="bg-gray-100/70 sticky top-0">
                        <tr>
                            {columns.map((c) => (
                                <th key={c} scope="col" className="px-3 py-1.5 text-start font-semibold text-gray-600">{c}</th>
                            ))}
                        </tr>
                    </thead>
                    <tbody>
                        {rows.map((r, i) => (
                            <tr key={i} className="border-t border-gray-100">
                                {r.map((cell, j) => (
                                    <td key={j} className={j === 0 ? 'px-3 py-1.5 text-gray-700' : 'px-3 py-1.5 text-end font-mono tabular text-gray-600'}>
                                        {typeof cell === 'number' ? cell.toFixed(4) : cell}
                                    </td>
                                ))}
                            </tr>
                        ))}
                    </tbody>
                </table>
            </div>
        </details>
    )
}
