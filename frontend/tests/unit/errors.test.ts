import { AxiosError, AxiosHeaders } from 'axios'
import { describe, expect, it } from 'vitest'
import { errorMessage, errorStatus } from '@/lib/errors'

function axiosError(status: number | null, data?: unknown): AxiosError {
  const err = new AxiosError('Request failed')
  if (status !== null) {
    err.response = { status, data, statusText: '', headers: {}, config: { headers: new AxiosHeaders() } }
  }
  return err
}

describe('errorMessage', () => {
  it('uses a string detail from the API', () => {
    expect(errorMessage(axiosError(404, { detail: 'File not found' }), 'fallback')).toBe('File not found')
  })

  it('turns a FastAPI 422 issue list into readable text instead of an object', () => {
    const err = axiosError(422, {
      detail: [
        { loc: ['body', 'email'], msg: 'value is not a valid email address' },
        { loc: ['query', 'name'], msg: 'Field required' },
      ],
    })
    expect(errorMessage(err, 'fallback')).toBe('email: value is not a valid email address; name: Field required')
  })

  it('explains a network failure', () => {
    expect(errorMessage(axiosError(null), 'fallback')).toMatch(/Cannot reach the server/)
  })

  it('falls back for responses without a detail', () => {
    expect(errorMessage(axiosError(500, {}), 'Upload failed.')).toBe('Upload failed.')
  })

  it('handles plain errors and non-errors', () => {
    expect(errorMessage(new Error('boom'), 'fallback')).toBe('boom')
    expect(errorMessage('weird', 'fallback')).toBe('fallback')
  })

  it('reads the status', () => {
    expect(errorStatus(axiosError(429, {}))).toBe(429)
    expect(errorStatus(new Error('x'))).toBeUndefined()
  })
})
