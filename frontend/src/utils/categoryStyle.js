export const CATEGORY_STYLES = {
  'Fresh Flowers': {
    emoji: '💐',
    gradient: 'bg-gradient-to-br from-rose-100 via-pink-50 to-amber-100',
  },
  Chocolates: {
    emoji: '🍫',
    gradient: 'bg-gradient-to-br from-amber-100 via-orange-50 to-rose-100',
  },
  'Festive Hampers': {
    emoji: '🎁',
    gradient: 'bg-gradient-to-br from-emerald-100 via-lime-50 to-amber-100',
  },
  Jewellery: {
    emoji: '💍',
    gradient: 'bg-gradient-to-br from-fuchsia-100 via-pink-50 to-violet-100',
  },
  Watches: {
    emoji: '⌚',
    gradient: 'bg-gradient-to-br from-slate-200 via-sky-50 to-blue-100',
  },
  Apparel: {
    emoji: '👕',
    gradient: 'bg-gradient-to-br from-sky-100 via-cyan-50 to-rose-100',
  },
  'Fragrance & Candles': {
    emoji: '🕯️',
    gradient: 'bg-gradient-to-br from-orange-100 via-rose-50 to-violet-100',
  },
  'Eco Home & Decor': {
    emoji: '🌿',
    gradient: 'bg-gradient-to-br from-lime-100 via-emerald-50 to-teal-100',
  },
  'Organic Wellness': {
    emoji: '🍵',
    gradient: 'bg-gradient-to-br from-teal-100 via-green-50 to-amber-100',
  },
  'Soft Toys': {
    emoji: '🧸',
    gradient: 'bg-gradient-to-br from-pink-100 via-rose-50 to-blue-100',
  },
  'Musical Toys': {
    emoji: '🎵',
    gradient: 'bg-gradient-to-br from-indigo-100 via-purple-50 to-pink-100',
  },
  'Arts & Craft Kits': {
    emoji: '🎨',
    gradient: 'bg-gradient-to-br from-yellow-100 via-orange-50 to-red-100',
  },
  'Romantic Gifts': {
    emoji: '❤️',
    gradient: 'bg-gradient-to-br from-rose-100 via-red-50 to-pink-100',
  },
  'Personalized Gifts': {
    emoji: '✨',
    gradient: 'bg-gradient-to-br from-violet-100 via-purple-50 to-indigo-100',
  },
  'Long-Distance Love Gifts': {
    emoji: '💌',
    gradient: 'bg-gradient-to-br from-blue-100 via-sky-50 to-fuchsia-100',
  },
  'Gift Cards': {
    emoji: '💳',
    gradient: 'bg-gradient-to-br from-cyan-100 via-blue-50 to-indigo-100',
  },
  'Milestone Gifts': {
    emoji: '🏆',
    gradient: 'bg-gradient-to-br from-amber-100 via-yellow-50 to-orange-100',
  },
  'Curated Gifts': {
    emoji: '🎁',
    gradient: 'bg-gradient-to-br from-indigo-100 via-slate-50 to-violet-100',
  },
  'Upcycled Gifts': {
    emoji: '♻️',
    gradient: 'bg-gradient-to-br from-stone-200 via-lime-50 to-emerald-100',
  },
  'Gift Accessories': {
    emoji: '🎀',
    gradient: 'bg-gradient-to-br from-purple-100 via-fuchsia-50 to-rose-100',
  },
}

const unknownGradients = [
  'bg-gradient-to-br from-sky-100 via-white to-indigo-100',
  'bg-gradient-to-br from-rose-100 via-white to-orange-100',
  'bg-gradient-to-br from-emerald-100 via-white to-teal-100',
  'bg-gradient-to-br from-amber-100 via-white to-pink-100',
  'bg-gradient-to-br from-violet-100 via-white to-cyan-100',
  'bg-gradient-to-br from-lime-100 via-white to-blue-100',
]

function hashLabel(label) {
  let hash = 0
  for (const character of label) {
    hash = (hash * 31 + character.codePointAt(0)) >>> 0
  }
  return hash
}

/** Return the category artwork, selecting unknown-category colours predictably. */
export function getCategoryStyle(category) {
  const knownStyle = CATEGORY_STYLES[category]
  if (knownStyle) {
    return knownStyle
  }

  const label = typeof category === 'string' ? category : ''
  return {
    emoji: '🎁',
    gradient: unknownGradients[hashLabel(label) % unknownGradients.length],
  }
}
