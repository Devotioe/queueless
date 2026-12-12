// hours.ts —— 營業時間的顯示小工具。「現在有沒有營業」一律以後端算好的 open_now 為準（後端用台灣時間、也支援 demo 假時間），
// 這裡只負責把時間段排成文字，不自己判斷開 / 休息，所以手機時間不準也不會誤判。
import type { Store } from './api'
import type { useI18n } from './i18n'

type TFn = ReturnType<typeof useI18n>['t']

export const DAY_KEYS = ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun'] as const
const TZ = 'Asia/Taipei'

interface TaipeiParts {
  date: string // YYYY-MM-DD
  weekday: number // 0 = 週一 … 6 = 週日
  hm: string // HH:MM
}

const WEEKDAY_INDEX: Record<string, number> = { Mon: 0, Tue: 1, Wed: 2, Thu: 3, Fri: 4, Sat: 5, Sun: 6 }

function parseIso(iso: string): Date {
  return new Date(/[zZ]|[+-]\d\d:\d\d$/.test(iso) ? iso : `${iso}Z`)
}

export function taipeiParts(iso: string): TaipeiParts {
  const parts = new Intl.DateTimeFormat('en-US', {
    timeZone: TZ, year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hour12: false, weekday: 'short',
  }).formatToParts(parseIso(iso))
  const get = (type: string) => parts.find((p) => p.type === type)?.value ?? ''
  const hour = get('hour') === '24' ? '00' : get('hour')
  return { date: `${get('year')}-${get('month')}-${get('day')}`, weekday: WEEKDAY_INDEX[get('weekday')] ?? 0, hm: `${hour}:${get('minute')}` }
}

/** 今天是星期幾（0 = 週一），用後端的「現在」，沒有就用手機時間。 */
export function todayIndex(store: Store): number {
  return taipeiParts(store.server_now ?? new Date().toISOString()).weekday
}

export function rangesText(ranges: string[][], t: TFn): string {
  if (ranges.length === 0) return t('hoursClosedDay')
  return ranges.map(([a, b]) => `${a}–${b}`).join(t('hoursSep'))
}

/** 某個時間點說成「今天 17:00 / 明天 11:30 / 週一 11:30」（台灣時間，相對於後端的現在）。 */
export function whenText(iso: string, nowIso: string | null, t: TFn): string {
  const target = taipeiParts(iso)
  const now = taipeiParts(nowIso ?? new Date().toISOString())
  const days = Math.round((Date.parse(`${target.date}T00:00:00Z`) - Date.parse(`${now.date}T00:00:00Z`)) / 86_400_000)
  if (days === 0) return t('whenToday', { time: target.hm })
  if (days === 1) return t('whenTomorrow', { time: target.hm })
  return t('whenDay', { day: t(`day.${DAY_KEYS[target.weekday]}`), time: target.hm })
}

/** 營業中：離打烊還有幾分鐘；不是營業中或沒資料 = null。 */
export function minutesToClose(store: Store): number | null {
  if (!store.open_now || !store.closes_at || !store.server_now) return null
  return Math.round((parseIso(store.closes_at).getTime() - parseIso(store.server_now).getTime()) / 60_000)
}

export function closesAtText(store: Store): string | null {
  return store.closes_at ? taipeiParts(store.closes_at).hm : null
}

/** 「營業中」「休息中」「暫停接單」的標籤。 */
export function stateLabel(store: Store, t: TFn): string {
  if (store.open_now) return t('openNow')
  return store.closed_reason === 'paused' ? t('pausedNow') : t('closed')
}

export function nextOpenText(store: Store, t: TFn): string | null {
  if (store.open_now || store.closed_reason === 'paused' || !store.has_hours) return null
  return store.next_open_at ? t('opensAt', { when: whenText(store.next_open_at, store.server_now, t) }) : t('noOpenThisWeek')
}

/** 卡片 / 地圖彈窗的一行營業時間說明；沒有營業時間資料就回傳空字串。 */
export function hoursLine(store: Store, t: TFn): string {
  if (!store.has_hours) return ''
  const today = t('todayHours', { h: rangesText(store.today_ranges, t) })
  if (store.open_now) {
    const left = minutesToClose(store)
    const soon = left !== null && left <= 30 && closesAtText(store) ? `・${t('closingSoon', { time: closesAtText(store) ?? '', n: Math.max(left, 0) })}` : ''
    return `${today}${soon}`
  }
  if (store.closed_reason === 'paused') return `${today}・${t('pausedLine')}`
  const next = nextOpenText(store, t)
  return next ? `${today}・${next}` : today
}
