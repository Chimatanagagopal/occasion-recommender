import { describe, expect, it } from 'vitest'
import { explanationLevel } from './explanationLevel.js'

describe('explanationLevel', () => {
  it.each([
    [0.66, 'High'],
    [1, 'High'],
    [0.33, 'Medium'],
    [0.65, 'Medium'],
    [0.01, 'Low'],
    [0, 'None'],
    [-0.1, 'None'],
    [Number.NaN, 'None'],
  ])('maps %s to %s', (value, expected) => {
    expect(explanationLevel(value)).toBe(expected)
  })
})
