import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import Listbox from '@/components/ui/Listbox'

afterEach(cleanup)

const options = [
  { value: 'a', label: 'Alpha', description: 'first' },
  { value: 'b', label: 'Beta', disabled: true },
  { value: 'c', label: 'Gamma' },
]

describe('Listbox', () => {
  it('opens, skips disabled options with the keyboard and selects', () => {
    const onChange = vi.fn()
    render(<Listbox label="Pick" value="a" options={options} onChange={onChange} />)
    fireEvent.keyDown(screen.getByRole('button', { name: /pick: alpha/i }), { key: 'ArrowDown' })
    const list = screen.getByRole('listbox')
    fireEvent.keyDown(list, { key: 'ArrowDown' })        // skips disabled Beta
    fireEvent.keyDown(list, { key: 'Enter' })
    expect(onChange).toHaveBeenCalledWith('c')
    expect(screen.queryByRole('listbox')).toBeNull()
  })

  it('ignores clicks on disabled options and closes on Escape', () => {
    const onChange = vi.fn()
    render(<Listbox label="Pick" value="a" options={options} onChange={onChange} />)
    fireEvent.click(screen.getByRole('button'))
    fireEvent.click(screen.getByRole('option', { name: /beta/i }))
    expect(onChange).not.toHaveBeenCalled()
    fireEvent.keyDown(screen.getByRole('listbox'), { key: 'Escape' })
    expect(screen.queryByRole('listbox')).toBeNull()
  })
})
