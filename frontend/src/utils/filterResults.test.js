import { describe, expect, it } from 'vitest'
import { filterResults, sortResults } from './filterResults.js'

const results = [
  {
    product: {
      product_id: 'a',
      vendor_category_desc: 'Jewellery',
      final_price: 1500,
      stock: 3,
    },
    score: 0.8,
    explanation: { strength: 'strong' },
  },
  {
    product: {
      product_id: 'b',
      vendor_category_desc: 'Candles',
      final_price: 500,
      stock: 0,
    },
    score: 0.5,
    explanation: { strength: 'good' },
  },
  {
    product: {
      product_id: 'c',
      vendor_category_desc: 'Jewellery',
      final_price: 900,
    },
    score: 0.3,
    explanation: { strength: 'weak' },
  },
]

const defaultFilters = {
  quality: 'all',
  categories: [],
  minPrice: '',
  maxPrice: '',
  inStockOnly: false,
  savedOnly: false,
}

describe('filterResults', () => {
  it('filters by selected categories', () => {
    expect(
      filterResults(results, { ...defaultFilters, categories: ['Jewellery'] }),
    ).toEqual([results[0], results[2]])
  })

  it('filters inclusively by minimum and maximum price', () => {
    expect(
      filterResults(results, {
        ...defaultFilters,
        minPrice: '800',
        maxPrice: '1500',
      }),
    ).toEqual([results[0], results[2]])
  })

  it('treats unknown stock as in stock and excludes zero stock', () => {
    const emptyStock = {
      ...results[2],
      product: { ...results[2].product, product_id: 'empty-stock', stock: '' },
    }
    expect(
      filterResults([...results, emptyStock], {
        ...defaultFilters,
        inStockOnly: true,
      }),
    ).toEqual([results[0], results[2], emptyStock])
  })

  it('filters by good-and-above and strong-only match quality', () => {
    expect(
      filterResults(results, { ...defaultFilters, quality: 'good' }),
    ).toEqual([results[0], results[1]])
    expect(
      filterResults(results, { ...defaultFilters, quality: 'strong' }),
    ).toEqual([results[0]])
  })

  it('filters to saved product identifiers', () => {
    expect(
      filterResults(
        results,
        { ...defaultFilters, savedOnly: true },
        new Set(['b']),
      ),
    ).toEqual([results[1]])
  })

  it('combines category, price, stock, quality, and saved filters', () => {
    expect(
      filterResults(
        results,
        {
          ...defaultFilters,
          categories: ['Jewellery'],
          minPrice: '1000',
          inStockOnly: true,
          quality: 'good',
          savedOnly: true,
        },
        new Set(['a', 'c']),
      ),
    ).toEqual([results[0]])
  })
})

describe('sortResults', () => {
  it('preserves API order for best match', () => {
    expect(sortResults(results)).toEqual(results)
  })

  it('sorts from low to high by price', () => {
    expect(sortResults(results, 'price-low')).toEqual([
      results[1],
      results[2],
      results[0],
    ])
  })

  it('sorts from high to low by price', () => {
    expect(sortResults(results, 'price-high')).toEqual([
      results[0],
      results[2],
      results[1],
    ])
  })
})
