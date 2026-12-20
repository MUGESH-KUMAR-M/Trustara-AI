/**
 * Shared chart theming for Recharts (the only chart library; see CLAUDE.md).
 */

/**
 * Categorical series colours.
 *
 * Ordered so that adjacent entries stay distinguishable, and chosen to remain
 * separable for the common forms of colour-vision deficiency — hue alone is
 * never the only difference, lightness varies too.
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

export const CHART_INK = '#394159'
export const CHART_MUTED = '#69718a'
export const CHART_GRID = '#dfe3ec'

export const AXIS_TICK = { fill: CHART_MUTED, fontSize: 11 }

export const TOOLTIP_STYLE = {
    contentStyle: {
        backgroundColor: '#ffffff',
        border: `1px solid ${CHART_GRID}`,
        borderRadius: '8px',
        fontSize: '12px',
        boxShadow: '0 4px 12px -2px rgb(19 26 46 / 0.09)',
    },
    itemStyle: { color: '#161d33', fontSize: '12px' },
    labelStyle: { color: CHART_INK, fontWeight: 600 },
} as const
