import { describe, expect, it } from 'vitest'
import { MatchBadge } from './MatchBadge.jsx'

function textContent(node) {
  if (typeof node === 'string' || typeof node === 'number') {
    return String(node)
  }
  if (Array.isArray(node)) {
    return node.map(textContent).join('')
  }
  return textContent(node?.props?.children)
}

describe('MatchBadge', () => {
  it('communicates strength with its icon and label only', () => {
    const badge = MatchBadge({ strength: 'strong' })
    expect(badge.props['aria-label']).toBe('Strong match')
    expect(textContent(badge)).toBe('✓Strong match')
    expect(textContent(badge)).not.toMatch(/%|\d/)
  })
})
