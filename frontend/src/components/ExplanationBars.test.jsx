import { describe, expect, it } from 'vitest'
import { ExplanationBars } from './ExplanationBars.jsx'

function collect(node, predicate, matches = []) {
  if (Array.isArray(node)) {
    node.forEach((child) => collect(child, predicate, matches))
  } else if (node && typeof node === 'object') {
    if (predicate(node)) {
      matches.push(node)
    }
    collect(node.props?.children, predicate, matches)
  }
  return matches
}

function textContent(node) {
  if (node === null || node === undefined || typeof node === 'boolean') {
    return ''
  }
  if (typeof node === 'string' || typeof node === 'number') {
    return String(node)
  }
  if (Array.isArray(node)) {
    return node.map(textContent).join('')
  }
  return textContent(node?.props?.children)
}

describe('ExplanationBars', () => {
  it('shows text levels without exposing numeric match percentages', () => {
    const bars = ExplanationBars({
      explanation: {
        lexical: 0.8,
        dense: 0.5,
        category_fit: 0.2,
        title_match: 0,
        strength: 'strong',
      },
    })
    const labelledBars = collect(
      bars,
      (node) => node.props?.role === 'img',
    ).map((node) => node.props['aria-label'])

    expect(labelledBars).toEqual([
      'Keyword match: High',
      'Meaning match: Medium',
      'Category fit: Low',
      'Named for occasion: None',
    ])
    expect(textContent(bars)).not.toMatch(/%|\b\d+\b/)
  })
})
