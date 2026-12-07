// i18n.tsx —— 很簡單的中英雙語：一份翻譯字典 + React Context（跟學生端同樣的做法）。
// 用法：const { t, lang } = useI18n()；t('key', { n: 3 }) 會把 {n} 換成 3。
import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'

export type Lang = 'zh-TW' | 'en'
const LANG_KEY = 'queueless.lang'

const zh = {
  appTitle: 'Queueless 店家後台',
  brand: '🍱 Queueless 店家後台',
  settings: '設定',
  language: '語言 Language',
  close: '關閉',
  pickStore: '— 選擇店家 —',
  pickStoreHint: '請先在右上角選擇你的店家。',
  backendError: '無法連到後端：{msg}',
  tabCounter: '🧾 櫃台點餐',
  tabBoard: '📋 訂單看板',
  tabCalling: '📣 叫號螢幕',
  tabReports: '📊 營業報表',
  tabCosts: '💲 成本設定',
  // 報表 / 成本
  privacyNote: '🔒 這些資料只存在店家自己的系統（本機資料庫）裡，不會傳送給 Queueless。報表在你自己的電腦上計算，CSV 也是在瀏覽器裡產生。',
  reportTitle: '營業報表',
  periodDay: '今天',
  periodMonth: '本月',
  periodYear: '本年',
  pickDay: '選擇日期',
  pickMonth: '選擇月份',
  pickYear: '選擇年份',
  jumpCurrent: '回到目前',
  reportRange: '統計範圍：{start} ～ {end}（只計「已取餐」的訂單）',
  cardOrders: '訂單數',
  cardRevenue: '營收',
  cardCost: '成本',
  cardProfit: '盈餘',
  cardMargin: '毛利率',
  cardProfitHint: '盈餘 = 有設定成本的品項營收 − 成本',
  uncostedNote: '有 {n} 個品項還沒設定成本，它們的營收 {rev} 不列入成本、盈餘和毛利率。',
  noCostData: '還沒有任何品項設定成本，所以算不出盈餘。',
  setCostLink: '去設定成本 →',
  chartTitleDay: '每小時營收',
  chartTitleMonth: '每日營收',
  chartTitleYear: '每月營收',
  axisDay: '時段（小時）',
  axisMonth: '日期',
  axisYear: '月份',
  legendRevenue: '營收',
  legendProfit: '盈餘',
  chartEmpty: '這段期間沒有已取餐的訂單',
  itemsTitle: '各品項銷售分析',
  sortHint: '點欄位標題可以排序',
  colItem: '品項',
  colQty: '售出份數',
  colRevenue: '營收',
  colCost: '成本',
  colProfit: '盈餘',
  costUnset: '未設定成本',
  exportCsv: '⬇ 匯出 CSV',
  csvStore: '店家',
  csvPeriod: '期間',
  csvRange: '統計範圍',
  costsTitle: '品項成本設定',
  costsHint: '填每賣出一份的成本（食材、包材等，新台幣整數）。報表用它算盈餘；修改後歷史報表會一起重算。留空 = 未設定。',
  colPrice: '售價',
  colUnitCost: '單位成本',
  colUnitProfit: '每份毛利',
  save: '儲存',
  saved: '已儲存 ✓',
  costInvalid: '請輸入 0 以上的整數',
  costsMissing: '還有 {n} 個品項未設定成本',
  costsAllSet: '所有品項都已設定成本',
  // 店家狀態
  studentsSee: '學生看到：{wait}・{crowd}',
  aboutMinutes: '約 {n} 分鐘',
  noWait: '不用等',
  'crowd.green': '人少',
  'crowd.yellow': '普通',
  'crowd.red': '很擠',
  queueFormula: '{n} 張還沒做好（線上 + 櫃台）× 每單 {m} 分',
  prepSetting: '每單大約',
  prepUnit: '分鐘',
  prepRecent: '（已參考最近實際製作時間：{m} 分）',
  openOn: '🟢 接單中（點擊暫停）',
  openOff: '⏸ 暫停接單（點擊開始）',
  accuracyTitle: '⏱ 預估準不準（學生取餐後回饋）',
  accuracyNone: '還沒有回饋',
  accuracyLine: '最近 {n} 筆：平均 {avg}・±2 分鐘內 {pct}%',
  accuracyCounts: '早 {e}・準 {o}・晚 {l}',
  avgEarly: '早 {n} 分',
  avgLate: '晚 {n} 分',
  avgOnTime: '很準',
  etaAdjust: '預計完成時間已自動 {dir} {n} 分鐘（不影響紅綠燈）',
  later: '延後',
  earlier: '提前',
  // 櫃台點餐
  counterTitle: '櫃台點餐（現場客人）',
  counterHint: '點餐點加入，跟線上訂單共用同一組取餐號碼',
  cartEmpty: '還沒有點餐',
  nameOptional: '姓名（選填）',
  namePlaceholder: '例如 陳小美',
  phoneOptional: '手機（選填，有填才集點）',
  phonePlaceholder: '例如 0912-345-678',
  phoneInvalid: '請輸入正確的台灣手機號碼（09 開頭 10 碼）',
  clear: '清空',
  createOrder: '建立訂單　${n}',
  submitting: '送出中…',
  numberForCustomer: '請告訴客人取餐號碼',
  aheadEta: '前面 {n} 張・約 {m} 分鐘',
  nextCustomer: '下一位客人 ➜',
  soldOut: '賣完了',
  closedNoOrder: '目前暫停接單，請先在看板右上角開始接單',
  // 看板
  boardTitle: '訂單看板（線上 + 櫃台同一個佇列）',
  'status.pending': '已下單',
  'status.preparing': '製作中',
  'status.ready': '可取餐',
  'status.picked_up': '已取餐',
  'source.online': '線上',
  'source.counter': '櫃台',
  noOrders: '沒有訂單',
  'action.pending': '開始製作',
  'action.preparing': '做好了（叫號）',
  'action.ready': '已取餐',
  autoRefresh: '每 5 秒自動更新',
  // 叫號螢幕
  callingPreparing: '製作中',
  callingReady: '請取餐',
  callingNone: '—',
  callingFooter: '目前約等 {n} 分鐘',
  exitCalling: '← 回後台',
}

type Key = keyof typeof zh

const en: Record<Key, string> = {
  appTitle: 'Queueless — Shop',
  brand: '🍱 Queueless Shop',
  settings: 'Settings',
  language: 'Language 語言',
  close: 'Close',
  pickStore: '— Choose shop —',
  pickStoreHint: 'Choose your shop at the top right first.',
  backendError: 'Cannot reach the server: {msg}',
  tabCounter: '🧾 Counter',
  tabBoard: '📋 Orders',
  tabCalling: '📣 Calling screen',
  tabReports: '📊 Reports',
  tabCosts: '💲 Item costs',
  privacyNote: '🔒 This data stays in your own system (your local database) and is never sent to Queueless. Reports are computed on your own machine and the CSV is generated in your browser.',
  reportTitle: 'Sales report',
  periodDay: 'Today',
  periodMonth: 'This month',
  periodYear: 'This year',
  pickDay: 'Pick a day',
  pickMonth: 'Pick a month',
  pickYear: 'Pick a year',
  jumpCurrent: 'Back to current',
  reportRange: 'Range: {start} – {end} (picked-up orders only)',
  cardOrders: 'Orders',
  cardRevenue: 'Revenue',
  cardCost: 'Cost',
  cardProfit: 'Profit',
  cardMargin: 'Margin',
  cardProfitHint: 'Profit = revenue of items with a cost set − their cost',
  uncostedNote: '{n} item(s) have no cost set. Their revenue {rev} is left out of cost, profit and margin.',
  noCostData: 'No item has a cost yet, so profit cannot be computed.',
  setCostLink: 'Set costs →',
  chartTitleDay: 'Revenue by hour',
  chartTitleMonth: 'Revenue by day',
  chartTitleYear: 'Revenue by month',
  axisDay: 'Hour of day',
  axisMonth: 'Day of month',
  axisYear: 'Month',
  legendRevenue: 'Revenue',
  legendProfit: 'Profit',
  chartEmpty: 'No picked-up orders in this period',
  itemsTitle: 'Sales by item',
  sortHint: 'Click a column header to sort',
  colItem: 'Item',
  colQty: 'Qty sold',
  colRevenue: 'Revenue',
  colCost: 'Cost',
  colProfit: 'Profit',
  costUnset: 'No cost set',
  exportCsv: '⬇ Export CSV',
  csvStore: 'Shop',
  csvPeriod: 'Period',
  csvRange: 'Range',
  costsTitle: 'Item costs',
  costsHint: 'Enter what one serving costs you (ingredients, packaging, etc., whole NT$). Reports use it to compute profit; changing it recalculates past reports too. Empty = not set.',
  colPrice: 'Price',
  colUnitCost: 'Unit cost',
  colUnitProfit: 'Profit / unit',
  save: 'Save',
  saved: 'Saved ✓',
  costInvalid: 'Enter a whole number, 0 or more',
  costsMissing: '{n} item(s) still have no cost',
  costsAllSet: 'All items have a cost',
  studentsSee: 'Students see: {wait} · {crowd}',
  aboutMinutes: '~{n} minutes',
  noWait: 'No wait',
  'crowd.green': 'Quiet',
  'crowd.yellow': 'Moderate',
  'crowd.red': 'Busy',
  queueFormula: 'Unfinished orders (online + counter): {n} × {m} min each',
  prepSetting: 'Minutes per order',
  prepUnit: 'min',
  prepRecent: '(blended with recent actual prep time: {m} min)',
  openOn: '🟢 Taking orders (tap to pause)',
  openOff: '⏸ Paused (tap to resume)',
  accuracyTitle: '⏱ Estimate accuracy (student feedback after pickup)',
  accuracyNone: 'No feedback yet',
  accuracyLine: 'Last {n}: average {avg} · within ±2 min {pct}%',
  accuracyCounts: 'early {e} · on time {o} · late {l}',
  avgEarly: '{n} min early',
  avgLate: '{n} min late',
  avgOnTime: 'on time',
  etaAdjust: 'Ready-time estimates auto-{dir} by {n} min (traffic light unaffected)',
  later: 'delayed',
  earlier: 'advanced',
  counterTitle: 'Counter order (walk-in customer)',
  counterHint: 'Tap items to add. Shares the same pickup numbers as online orders',
  cartEmpty: 'Nothing added yet',
  nameOptional: 'Name (optional)',
  namePlaceholder: 'e.g. Chen Xiaomei',
  phoneOptional: 'Mobile (optional, for points)',
  phonePlaceholder: 'e.g. 0912-345-678',
  phoneInvalid: 'Enter a valid Taiwan mobile number (09xxxxxxxx)',
  clear: 'Clear',
  createOrder: 'Create order  NT${n}',
  submitting: 'Sending…',
  numberForCustomer: "Tell the customer their pickup number",
  aheadEta: '{n} ahead · ~{m} min',
  nextCustomer: 'Next customer ➜',
  soldOut: 'Sold out',
  closedNoOrder: 'Ordering is paused. Resume it on the Orders tab first',
  boardTitle: 'Orders (online + counter in one queue)',
  'status.pending': 'Ordered',
  'status.preparing': 'Preparing',
  'status.ready': 'Ready',
  'status.picked_up': 'Picked up',
  'source.online': 'Online',
  'source.counter': 'Counter',
  noOrders: 'No orders',
  'action.pending': 'Start',
  'action.preparing': 'Done (call)',
  'action.ready': 'Picked up',
  autoRefresh: 'Refreshes every 5 seconds',
  callingPreparing: 'Preparing',
  callingReady: 'Please collect',
  callingNone: '—',
  callingFooter: 'Current wait ~{n} min',
  exitCalling: '← Back to admin',
}

// 後端錯誤訊息是中文，英文模式下翻成英文（找不到就原樣顯示）
const ERRORS_EN: Record<string, string> = {
  這家店目前暫停接單: 'This shop has paused ordering',
  找不到這家店: 'Shop not found',
  這家店沒有這張訂單: 'This order does not belong to this shop',
  '請輸入正確的台灣手機號碼（例如 0912-345-678）': 'Enter a valid Taiwan mobile number (e.g. 0912-345-678)',
  '姓名請在 30 個字以內': 'Name must be 30 characters or fewer',
  這張訂單已經取餐了: 'This order is already marked as picked up',
  餐點做好之後才能取餐: 'You can confirm pickup after the food is ready',
  這家店沒有這個品項: 'This shop has no such item',
  日期格式不正確: 'Invalid date format',
}

const DICTS: Record<Lang, Record<Key, string>> = { 'zh-TW': zh, en }

function initialLang(): Lang {
  const saved = localStorage.getItem(LANG_KEY)
  if (saved === 'zh-TW' || saved === 'en') return saved
  return navigator.language?.toLowerCase().startsWith('en') ? 'en' : 'zh-TW'
}

interface I18n {
  lang: Lang
  setLang: (lang: Lang) => void
  t: (key: Key, vars?: Record<string, string | number>) => string
  tError: (message: string) => string
}

const I18nContext = createContext<I18n | null>(null)

export function I18nProvider({ children }: { children: ReactNode }) {
  const [lang, setLang] = useState<Lang>(initialLang)
  useEffect(() => {
    localStorage.setItem(LANG_KEY, lang)
    document.documentElement.lang = lang === 'en' ? 'en' : 'zh-Hant-TW'
    document.title = DICTS[lang].appTitle
  }, [lang])
  const t = (key: Key, vars?: Record<string, string | number>) => {
    let text = DICTS[lang][key] ?? key
    for (const [k, v] of Object.entries(vars ?? {})) text = text.split(`{${k}}`).join(String(v))
    return text
  }
  const tError = (message: string) =>
    lang === 'en' ? (ERRORS_EN[message] ?? (message.startsWith('訂單目前是') ? 'Status changed elsewhere — refresh' : message)) : message
  return <I18nContext.Provider value={{ lang, setLang, t, tError }}>{children}</I18nContext.Provider>
}

export function useI18n(): I18n {
  const ctx = useContext(I18nContext)
  if (!ctx) throw new Error('useI18n 必須在 <I18nProvider> 裡面使用')
  return ctx
}
