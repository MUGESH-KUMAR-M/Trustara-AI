/**
 * Browser session state (M2-11).
 *
 * The session itself lives in an HttpOnly cookie the page cannot read. The
 * page keeps only the CSRF token (in memory; re-fetched from /v1/me after a
 * reload) and the active organization id (localStorage; not a credential).
 */

const ACTIVE_ORG_KEY = 'active_org_id'

let csrfToken: string | null = null

export const session = {
  getCsrf: (): string | null => csrfToken,
  setCsrf: (token: string | null) => {
    csrfToken = token
  },
  getOrg: (): string | null =>
    typeof window === 'undefined' ? null : localStorage.getItem(ACTIVE_ORG_KEY),
  setOrg: (orgId: string | null) => {
    if (typeof window === 'undefined') return
    if (orgId) localStorage.setItem(ACTIVE_ORG_KEY, orgId)
    else localStorage.removeItem(ACTIVE_ORG_KEY)
  },
  clear: () => {
    csrfToken = null
  },
}
