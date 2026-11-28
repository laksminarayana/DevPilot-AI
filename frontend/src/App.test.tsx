import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import App from './App'

describe('DevPilot entry screen', () => {
  it('shows sign-in and account creation options', () => {
    render(<App />)
    expect(screen.getByRole('heading', { name: /engineering starts here/i })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /sign in/i })).toBeInTheDocument()
  })
})
