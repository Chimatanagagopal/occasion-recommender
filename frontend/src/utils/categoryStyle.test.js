import { describe, expect, it } from 'vitest'
import { CATEGORY_STYLES, getCategoryStyle } from './categoryStyle.js'

const expectedEmojis = {
  'Fresh Flowers': '💐',
  Chocolates: '🍫',
  'Festive Hampers': '🎁',
  Jewellery: '💍',
  Watches: '⌚',
  Apparel: '👕',
  'Fragrance & Candles': '🕯️',
  'Eco Home & Decor': '🌿',
  'Organic Wellness': '🍵',
  'Soft Toys': '🧸',
  'Musical Toys': '🎵',
  'Arts & Craft Kits': '🎨',
  'Romantic Gifts': '❤️',
  'Personalized Gifts': '✨',
  'Long-Distance Love Gifts': '💌',
  'Gift Cards': '💳',
  'Milestone Gifts': '🏆',
  'Curated Gifts': '🎁',
  'Upcycled Gifts': '♻️',
  'Gift Accessories': '🎀',
}

describe('category styles', () => {
  it('maps every supported category to its emoji and a unique pastel gradient', () => {
    expect(Object.keys(CATEGORY_STYLES)).toEqual(Object.keys(expectedEmojis))
    for (const [category, emoji] of Object.entries(expectedEmojis)) {
      expect(getCategoryStyle(category)).toEqual({
        emoji,
        gradient: expect.stringMatching(/^bg-gradient-to-br /),
      })
    }
    expect(
      new Set(Object.values(CATEGORY_STYLES).map(({ gradient }) => gradient))
        .size,
    ).toBe(Object.keys(expectedEmojis).length)
  })

  it('chooses a stable gift-themed gradient for unknown categories', () => {
    const first = getCategoryStyle('Mystery Keepsakes')
    expect(getCategoryStyle('Mystery Keepsakes')).toEqual(first)
    expect(first.emoji).toBe('🎁')
    expect(first.gradient).toMatch(/^bg-gradient-to-br /)
  })
})
