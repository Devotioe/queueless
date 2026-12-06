// i18n.tsx —— 很簡單的中英雙語：一份翻譯字典 + React Context。
// 用法：const { t, lang } = useI18n()；t('key') 或 t('key', { n: 3 }) 會把 {n} 換成 3。
// 語言選擇存在 localStorage；第一次來的時候，瀏覽器是英文就用英文，其他都用繁體中文。
import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'

export type Lang = 'zh-TW' | 'en'
const LANG_KEY = 'queueless.lang'

const zh = {
  appTitle: 'Queueless 學生點餐',
  myPoints: '⭐ 我的點數',
  menu: '選單',
  account: '帳號',
  pointsMenu: '點數',
  ordersMenu: '訂單',
  accountTitle: '帳號',
  accountHint: '點餐和查點數會用這裡的姓名和手機。',
  clearAccount: '清除帳號資料',
  settingsHint: '語言和外觀請點右上角 ⚙️',
  needAccount: '請先在帳號填入手機號碼。',
  goAccount: '前往帳號',
  orderLog: '點餐紀錄',
  noOrderLog: '還沒有點餐紀錄',
  enterPhoneForOrders: '填入手機後，這裡會顯示你的訂單。',
  settings: '設定',
  language: '語言 Language',
  appearance: '外觀',
  themeLight: '淺色',
  themeDark: '暗色',
  themeSystem: '跟隨系統',
  close: '關閉',
  signIn: '用政大 Google 帳號登入',
  signOut: '登出',
  back: '← 回店家列表',
  // 列表
  whereLess: '現在哪裡人少？',
  queueExplain: '等待時間 = 店家還沒做好的訂單（線上 + 現場）× 每單分鐘',
  legendGreen: '少於 10 分',
  legendYellow: '10–20 分',
  legendRed: '超過 20 分',
  searchPlaceholder: '🔍 搜尋店名、類別、建築…',
  allCategories: '全部類別',
  allCrowd: '全部擁擠度',
  crowdGreen: '🟢 人少',
  crowdYellow: '🟡 普通',
  crowdRed: '🔴 很擠',
  anyWait: '不限等待',
  maxWait: '≤ {n} 分',
  loading: '載入中…',
  backendError: '無法連到後端：{msg}',
  noMatch: '沒有符合條件的店家',
  myOrders: '我的訂單',
  noActiveOrders: '沒有進行中的訂單',
  orderHistory: '點餐紀錄',
  aboutMin: '約 {n} 分',
  noWait: '不用等',
  closed: '休息中',
  queueLine: '{n} 張訂單還沒做好・每單約 {m} 分',
  queueEmpty: '目前沒有訂單，點了馬上做',
  'crowd.green': '人少',
  'crowd.yellow': '普通',
  'crowd.red': '很擠',
  // 店家頁
  aboutMinutes: '約 {n} 分鐘',
  ordersInQueue: '前面有 {n} 張訂單（線上 + 現場）',
  nowCalling: '📣 請取餐：',
  nowCallingNone: '目前沒有叫號',
  menuTitle: '🧾 菜單 / 線上點餐',
  closedNoOrder: '店家暫停接單，現在不能點餐',
  soldOut: '賣完了',
  name: '姓名',
  namePlaceholder: '例如 陳小美',
  phone: '手機',
  phonePlaceholder: '例如 0912-345-678',
  phoneInvalid: '請輸入正確的台灣手機號碼（09 開頭 10 碼）',
  contactHint: '取餐完成自動加 {n} 點（用手機號碼查點數和訂單）',
  signInToOrder: '登入政大 Google 帳號就能點餐，取餐完成自動加 {n} 點',
  orderingAs: '以 {name}（{email}）點餐，取餐完成自動加 {n} 點',
  submitting: '送出中…',
  placeOrder: '送出訂單　${n}',
  // 訂單頁
  yourNumber: '你的取餐號碼',
  orderTitle: '訂單 #{id}',
  readyBanner: '🔔 餐點好了！請到 {store} 取餐，號碼 {num}',
  readyTitle: '🔔 可以取餐了！',
  preparingToastTitle: '店家已接單，製作中',
  readyToastTitle: '可以取餐了！',
  readyToastBody: '{store}　號碼 {num}',
  readyToastDismiss: '關閉',
  aheadLine: '前面還有 {n} 張單',
  etaLine: '預計 {time} 可取餐（約 {n} 分鐘）',
  'status.pending': '已下單',
  'status.preparing': '製作中',
  'status.ready': '可取餐',
  'status.picked_up': '已取餐',
  orderedAt: '{time} 下單',
  customerLine: '{name}　{phone}',
  confirmPickup: '我已取餐',
  confirmingPickup: '確認中…',
  pickupHint: '到店取餐後按一下；店員也可以在看板幫你按。',
  total: '合計',
  autoRefresh: '此頁每 5 秒自動更新',
  firstEstimate: '下單時預估 {time} 可取餐（{n} 分鐘）',
  feedbackTitle: '⏱ 實際拿到餐點，比預估早還是晚？',
  feedbackHint: '回饋一次 +{n} 點，幫店家把預計時間算得更準（不會影響紅綠燈）',
  timingEarly: '早',
  timingLate: '晚',
  onTime: '準時',
  minutesUnit: '分鐘',
  send: '送出',
  skipFeedback: '不回報',
  feedbackThanks: '感謝回饋！',
  feedbackSkipped: '已跳過回報',
  feedbackGiven: '你的回饋：{what}',
  feedbackEarly: '比預估早 {n} 分鐘',
  feedbackLate: '比預估晚 {n} 分鐘',
  feedbackOnTime: '跟預估差不多',
  pointsEarned: '這張訂單共獲得 {n} 點',
  // 點數頁
  pointsTitle: '⭐ 我的點數',
  loginLater: '之後會改成用學校 Google 帳號登入。現在先用手機號碼查點數。',
  signInForPoints: '用政大 Google 帳號登入就能查看點數。',
  pointsBig: '{n} 點',
  pointsRule: '可折抵 NT${d}（每 {p} 點折 NT${u}）',
  pointsHow: '取餐完成 +{a} 點、取餐後回饋準不準 +{b} 點',
  recent: '最近紀錄',
  noPoints: '還沒有點數，去點餐吧！',
  'reason.order_completed': '取餐完成',
  'reason.eta_feedback': '回饋預估準不準',
}

type Key = keyof typeof zh

const en: Record<Key, string> = {
  appTitle: 'Queueless — Student',
  myPoints: '⭐ My points',
  menu: 'Menu',
  account: 'Account',
  pointsMenu: 'Points',
  ordersMenu: 'Orders',
  accountTitle: 'Account',
  accountHint: 'Your name and mobile number are used when you order and look up points.',
  clearAccount: 'Clear account',
  settingsHint: 'Language and appearance are under ⚙️ in the header.',
  needAccount: 'Add your mobile number in Account first.',
  goAccount: 'Go to Account',
  orderLog: 'Order history',
  noOrderLog: 'No past orders yet',
  enterPhoneForOrders: 'Add a mobile number to see your orders here.',
  settings: 'Settings',
  language: 'Language 語言',
  appearance: 'Appearance',
  themeLight: 'Light',
  themeDark: 'Dark',
  themeSystem: 'System',
  close: 'Close',
  signIn: 'Sign in with NCCU Google',
  signOut: 'Sign out',
  back: '← Back to shops',
  whereLess: 'Where is it quiet right now?',
  queueExplain: 'Wait = unfinished orders at the shop (online + walk-in) × minutes per order',
  legendGreen: 'under 10 min',
  legendYellow: '10–20 min',
  legendRed: 'over 20 min',
  searchPlaceholder: '🔍 Search shop, category, building…',
  allCategories: 'All categories',
  allCrowd: 'Any crowd',
  crowdGreen: '🟢 Quiet',
  crowdYellow: '🟡 Moderate',
  crowdRed: '🔴 Busy',
  anyWait: 'Any wait',
  maxWait: '≤ {n} min',
  loading: 'Loading…',
  backendError: 'Cannot reach the server: {msg}',
  noMatch: 'No shops match your filters',
  myOrders: 'My orders',
  noActiveOrders: 'No orders in progress',
  orderHistory: 'Order history',
  aboutMin: '~{n} min',
  noWait: 'No wait',
  closed: 'Closed',
  queueLine: 'Queue: {n} · ~{m} min each',
  queueEmpty: 'No orders right now — made as soon as you order',
  'crowd.green': 'Quiet',
  'crowd.yellow': 'Moderate',
  'crowd.red': 'Busy',
  aboutMinutes: '~{n} minutes',
  ordersInQueue: 'Orders in queue: {n} (online + walk-in)',
  nowCalling: '📣 Now serving:',
  nowCallingNone: 'No numbers called right now',
  menuTitle: '🧾 Menu / order online',
  closedNoOrder: 'This shop has paused ordering',
  soldOut: 'Sold out',
  name: 'Name',
  namePlaceholder: 'e.g. Chen Xiaomei',
  phone: 'Mobile',
  phonePlaceholder: 'e.g. 0912-345-678',
  phoneInvalid: 'Enter a valid Taiwan mobile number (09xxxxxxxx)',
  contactHint: '+{n} points when you pick up (orders and points are keyed by your number)',
  signInToOrder: 'Sign in with your NCCU Google account to order. +{n} points when you pick up',
  orderingAs: 'Ordering as {name} ({email}). +{n} points when you pick up',
  submitting: 'Sending…',
  placeOrder: 'Place order  NT${n}',
  yourNumber: 'Your pickup number',
  orderTitle: 'Order #{id}',
  readyBanner: '🔔 Your food is ready! Pick up number {num} at {store}',
  readyTitle: '🔔 Ready for pickup!',
  preparingToastTitle: 'Order accepted — preparing',
  readyToastTitle: 'Your order is ready!',
  readyToastBody: '{store}  ·  No. {num}',
  readyToastDismiss: 'Dismiss',
  aheadLine: 'Orders ahead of you: {n}',
  etaLine: 'Ready around {time} (~{n} min)',
  'status.pending': 'Ordered',
  'status.preparing': 'Preparing',
  'status.ready': 'Ready',
  'status.picked_up': 'Picked up',
  orderedAt: 'Ordered {time}',
  customerLine: '{name}  {phone}',
  confirmPickup: "I've picked up",
  confirmingPickup: 'Confirming…',
  pickupHint: 'Tap this when you collect your food. The shop can also mark it on their board.',
  total: 'Total',
  autoRefresh: 'This page refreshes every 5 seconds',
  firstEstimate: 'Estimate when ordered: {time} ({n} min)',
  feedbackTitle: '⏱ Did you get your food earlier or later than estimated?',
  feedbackHint: '+{n} points, once per order. Helps the shop make better estimates (does not change the traffic light)',
  timingEarly: 'Early',
  timingLate: 'Late',
  onTime: 'On time',
  minutesUnit: 'min',
  send: 'Send',
  skipFeedback: 'Skip',
  feedbackThanks: 'Thanks for the feedback!',
  feedbackSkipped: 'You skipped feedback',
  feedbackGiven: 'Your feedback: {what}',
  feedbackEarly: '{n} min earlier than estimated',
  feedbackLate: '{n} min later than estimated',
  feedbackOnTime: 'about as estimated',
  pointsEarned: 'This order earned {n} points',
  pointsTitle: '⭐ My points',
  loginLater: 'NCCU Google sign-in will come later. For now, look up points with your mobile number.',
  signInForPoints: 'Sign in with your NCCU Google account to see your points.',
  pointsBig: '{n} pts',
  pointsRule: 'Worth NT${d} off ({p} pts = NT${u})',
  pointsHow: '+{a} per pickup, +{b} for early/late feedback',
  recent: 'Recent activity',
  noPoints: 'No points yet — go order something!',
  'reason.order_completed': 'Order picked up',
  'reason.eta_feedback': 'Early/late feedback',
}

// 後端錯誤訊息是中文，英文模式下翻成英文（找不到就原樣顯示）
const ERRORS_EN: Record<string, string> = {
  這家店目前暫停接單: 'This shop has paused ordering',
  請先輸入姓名: 'Please enter your name',
  請先輸入手機號碼: 'Please enter your mobile number',
  '請輸入正確的台灣手機號碼（例如 0912-345-678）': 'Enter a valid Taiwan mobile number (e.g. 0912-345-678)',
  '姓名請在 30 個字以內': 'Name must be 30 characters or fewer',
  餐點做好之後才能取餐: 'You can confirm pickup after the food is ready',
  這張訂單已經取餐了: 'This order is already marked as picked up',
  找不到這家店: 'Shop not found',
  找不到這張訂單: 'Order not found',
  取餐之後才能回饋喔: 'You can give feedback after pickup',
  '這張訂單已經回饋過了，謝謝！': 'Feedback already sent for this order — thanks!',
  請選擇早或晚幾分鐘: 'Please choose early, on time, or late',
  請從選單選擇分鐘數: 'Please pick a number of minutes from the list',
  已跳過回報: 'You skipped feedback',
  '請先用政大 Google 帳號登入': 'Please sign in with your NCCU Google account',
  '登入已過期，請重新登入': 'Your sign-in expired. Please sign in again',
  '請用政大 Google 帳號（@g.nccu.edu.tw）登入；店家請用已指定為店長的帳號':
    'Please sign in with an NCCU Google account (@g.nccu.edu.tw). Shops: use the account set as the shop owner',
  線上點餐限政大學生帳號: 'Online ordering is for NCCU student accounts only',
  這不是你的訂單: 'This is not your order',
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
  }, [lang])
  const t = (key: Key, vars?: Record<string, string | number>) => {
    let text = DICTS[lang][key] ?? key
    for (const [k, v] of Object.entries(vars ?? {})) text = text.split(`{${k}}`).join(String(v))
    return text
  }
  const tError = (message: string) => (lang === 'en' ? (ERRORS_EN[message] ?? message) : message)
  return <I18nContext.Provider value={{ lang, setLang, t, tError }}>{children}</I18nContext.Provider>
}

export function useI18n(): I18n {
  const ctx = useContext(I18nContext)
  if (!ctx) throw new Error('useI18n 必須在 <I18nProvider> 裡面使用')
  return ctx
}
