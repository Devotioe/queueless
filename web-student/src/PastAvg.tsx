import type { Store } from './api'
import { useI18n } from './i18n'

// 「過去平均 約 Y 分鐘」：和店家端「過去實際平均」同一個數字（actual_avg_wait_minutes）——
// 目前佇列裡還沒做好的每一張單，用品項近 30 天實際平均出餐時間加總。
// 放在「約 X 分鐘」正下方的灰色小字。店家休息中不顯示。
export default function PastAvg({ store }: { store: Store }) {
  const { t } = useI18n()
  if (!store.open_now) return null
  return <span className="past-avg">{t('pastAvg', { n: store.actual_avg_wait_minutes })}</span>
}

/** 地圖 popup 用（HTML 字串）。 */
export function pastAvgHtml(store: Store, t: ReturnType<typeof useI18n>['t'], escape: (s: string) => string): string {
  if (!store.open_now) return ''
  return '<div class="past-avg past-avg-map">' + escape(t('pastAvg', { n: store.actual_avg_wait_minutes })) + '</div>'
}
