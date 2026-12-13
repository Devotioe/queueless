import type { Store } from './api'
import { useI18n } from './i18n'

// 「過去平均 約 Y 分鐘」：和店家端「過去實際平均」同一個數字（actual_avg_wait_minutes）——
// 目前佇列裡還沒做好的每一張單，用品項近 30 天實際平均出餐時間加總。
// 放在「約 X 分鐘」正下方的灰色小字。不顯示的情況：店家休息中、目前是「不用等」（預估 0 分）、過去平均是 0 或沒有資料。
export function showPastAvg(store: Store): boolean {
  const past = store.actual_avg_wait_minutes as number | null | undefined
  return store.open_now && store.estimated_wait_minutes > 0 && past != null && past > 0
}

export default function PastAvg({ store }: { store: Store }) {
  const { t } = useI18n()
  if (!showPastAvg(store)) return null
  return <span className="past-avg">{t('pastAvg', { n: store.actual_avg_wait_minutes })}</span>
}

/** 地圖 popup 用（HTML 字串）。 */
export function pastAvgHtml(store: Store, t: ReturnType<typeof useI18n>['t'], escape: (s: string) => string): string {
  if (!showPastAvg(store)) return ''
  return '<div class="past-avg past-avg-map">' + escape(t('pastAvg', { n: store.actual_avg_wait_minutes })) + '</div>'
}
