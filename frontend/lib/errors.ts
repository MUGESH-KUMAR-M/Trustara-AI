import { isAxiosError } from 'axios'

interface ValidationIssue {
  loc?: (string | number)[]
  msg?: string
}

/**
 * A readable message for any thrown value.
 *
 * FastAPI returns `detail` as a string for HTTP errors but as an array of
 * validation issues for 422s; rendering the array directly would crash React.
 */
export function errorMessage(err: unknown, fallback: string): string {
  if (isAxiosError(err)) {
    // /v1 problem+json: field errors in `errors`, a sentence in `detail`
    const problemErrors: unknown = err.response?.data?.errors
    if (Array.isArray(problemErrors) && problemErrors.length > 0) {
      return (problemErrors as { field?: string; message?: string }[])
        .map((e) => (e.field ? `${e.field}: ${e.message ?? 'invalid value'}` : (e.message ?? 'Invalid value')))
        .join('; ')
    }
    const detail: unknown = err.response?.data?.detail
    if (typeof detail === 'string' && detail.trim()) return detail
    if (Array.isArray(detail) && detail.length > 0) {
      return (detail as ValidationIssue[])
        .map((d) => {
          const field = (d.loc ?? []).filter((p) => p !== 'body' && p !== 'query').join('.')
          return field ? `${field}: ${d.msg ?? 'invalid value'}` : (d.msg ?? 'Invalid value')
        })
        .join('; ')
    }
    if (!err.response) return 'Cannot reach the server. Check your connection and try again.'
    return fallback
  }
  if (err instanceof Error && err.message) return err.message
  return fallback
}

/** Stable /v1 error code (e.g. "auth.mfa_required"), if the response had one. */
export function errorCode(err: unknown): string | undefined {
  if (!isAxiosError(err)) return undefined
  const code: unknown = err.response?.data?.code
  return typeof code === 'string' ? code : undefined
}

/** HTTP status of a failed request, if there was a response. */
export function errorStatus(err: unknown): number | undefined {
  return isAxiosError(err) ? err.response?.status : undefined
}
