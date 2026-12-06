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
  account: '帳號',
  signIn: '用 Google 帳號登入',
  signOut: '登出',
  signInHint: '請先用店長的 Google 帳號登入（政大帳號或一般 Gmail 都可以）。',
  noOwnedStores: '{email} 還不是任何一家店的店長。請管理員在 Supabase 的 store 表，把這個 email 填進該店的 owner_email 欄位。',
  pickStore: '— 選擇店家 —',
  pickStoreHint: '請先在右上角選擇你的店家。',
  backendError: '無法連到後端：{msg}',
  tabCounter: '🧾 櫃台點餐',
  tabBoard: '📋 訂單看板',
  tabCalling: '📣 叫號螢幕',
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
  account: 'Account',
  signIn: 'Sign in with Google',
  signOut: 'Sign out',
  signInHint: 'Sign in with the shop owner\'s Google account first (NCCU or regular Gmail).',
  noOwnedStores: '{email} does not own a shop yet. Ask the admin to put this email in the owner_email column of the shop in Supabase\'s store table.',
  pickStore: '— Choose shop —',
  pickStoreHint: 'Choose your shop at the top right first.',
  backendError: 'Cannot reach the server: {msg}',
  tabCounter: '🧾 Counter',
  tabBoard: '📋 Orders',
  tabCalling: '📣 Calling screen',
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
  '請先用政大 Google 帳號登入': 'Please sign in with your NCCU Google account',
  '登入已過期，請重新登入': 'Your sign-in expired. Please sign in again',
  '請用政大 Google 帳號（@g.nccu.edu.tw）登入；店家請用已指定為店長的帳號':
    'Please sign in with an NCCU Google account (@g.nccu.edu.tw). Shops: use the account set as the shop owner',
  你的帳號不是這家店的店長: 'Your account does not own this shop',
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
