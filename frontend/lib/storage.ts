/** localStorage read that is safe during server rendering (returns null there). */
export function readLocal(key: string): string | null {
  return typeof window === 'undefined' ? null : localStorage.getItem(key)
}
