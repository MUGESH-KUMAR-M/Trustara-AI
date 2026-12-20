import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import PasswordField from '@/components/PasswordField'

afterEach(cleanup)

describe('PasswordField', () => {
  it('hides the password until the toggle is pressed', () => {
    const { container } = render(<PasswordField name="password" autoComplete="current-password" />)
    const input = container.querySelector('input[name="password"]') as HTMLInputElement
    expect(input.type).toBe('password')

    fireEvent.click(screen.getByRole('button'))
    expect(input.type).toBe('text')
  })
})
