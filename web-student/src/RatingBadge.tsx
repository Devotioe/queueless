import type { Store } from './api'
import { useI18n } from './i18n'

// Google 地圖星等小徽章「⭐ 4.3 (120)」。星等是種子資料裡的快照，不是即時資料；沒有星等（null）就不顯示。
export function ratingText(store: Pick<Store, 'rating' | 'rating_count'>): string | null {
  if (store.rating === null || store.rating === undefined) return null
  const count = store.rating_count !== null && store.rating_count !== undefined ? ` (${store.rating_count})` : ''
  return `⭐ ${store.rating.toFixed(1)}${count}`
}

export default function RatingBadge({ store }: { store: Pick<Store, 'rating' | 'rating_count' | 'ratings_as_of'> }) {
  const { t } = useI18n()
  const text = ratingText(store)
  if (!text) return null
  const title = t('ratingTitle', { date: store.ratings_as_of ?? '' })
  return (
    <span className="rating-badge" title={title} aria-label={`${title} ${text}`}>
      {text}
    </span>
  )
}
