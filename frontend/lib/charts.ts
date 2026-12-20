/**
 * Shared chart theming.
 *
 * Plotly renders into its own canvas and knows nothing about our CSS tokens,
 * so axis text and gridlines have to be handed to it explicitly or it falls
 * back to its own blue-grey defaults, which clash with the navy palette.
 */

/**
 * Categorical series colours.
 *
 * Ordered so that adjacent entries stay distinguishable, and chosen to remain
 * separable for the common forms of colour-vision deficiency — hue alone is
 * never the only difference, lightness varies too. The old palette here was
 * ten shades of grey, which made a multi-series line chart unreadable.
 */
export const SERIES_COLORS = [
    '#2f4370', // brand navy
    '#c99a33', // brand gold
    '#1d9b5e', // green
    '#c62240', // red
    '#5b6f9e', // light navy
    '#e8c25f', // light gold
    '#6f5bb0', // purple
    '#e08207', // amber
    '#147c4b', // deep green
    '#69718a', // slate
] as const

export const seriesColor = (i: number) => SERIES_COLORS[i % SERIES_COLORS.length]

/** Layout fragment to merge into any Plotly `layout`. */
export function plotTheme() {
    const ink = '#394159'
    const muted = '#69718a'
    const grid = '#dfe3ec'

    return {
        paper_bgcolor: 'rgba(0,0,0,0)',
        plot_bgcolor: 'rgba(0,0,0,0)',
        font: { family: 'inherit', color: ink, size: 12 },
        colorway: [...SERIES_COLORS],
        xaxis: { gridcolor: grid, zerolinecolor: grid, linecolor: grid, tickfont: { color: muted } },
        yaxis: { gridcolor: grid, zerolinecolor: grid, linecolor: grid, tickfont: { color: muted } },
        legend: { font: { color: ink } },
        hoverlabel: {
            bgcolor: '#ffffff',
            bordercolor: grid,
            font: { color: ink },
        },
    }
}

/** Merge the theme into a layout without losing per-chart axis settings. */
export function mergeLayout(layout: Record<string, any> = {}) {
    const theme = plotTheme()
    return {
        ...theme,
        ...layout,
        font: { ...theme.font, ...(layout.font ?? {}) },
        xaxis: { ...theme.xaxis, ...(layout.xaxis ?? {}) },
        yaxis: { ...theme.yaxis, ...(layout.yaxis ?? {}) },
        legend: { ...theme.legend, ...(layout.legend ?? {}) },
    }
}

export const PLOT_CONFIG = {
    displayModeBar: false,
    responsive: true,
} as const
