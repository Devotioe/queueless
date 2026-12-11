// i18n.tsx —— 中英雙語（跟學生端、店家端同樣的做法）。t('key', { n: 3 }) 會把 {n} 換成 3。
import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'

export type Lang = 'zh-TW' | 'en'
const LANG_KEY = 'queueless.lang'

const zh = {
  appTitle: 'Queueless 管理端',
  brand: '🛠️ Queueless 管理端',
  tabOverview: '總覽',
  tabStores: '店家管理',
  tabAccounts: '帳號管理',
  logout: '登出',
  language: '語言',
  appearance: '外觀',
  themeLight: '淺色',
  themeDark: '暗色',
  themeSystem: '跟隨系統',
  // 登入
  loginTitle: '管理員登入',
  loginHint: '只有管理員帳號能進入。',
  username: '帳號',
  password: '密碼',
  login: '登入',
  loggingIn: '登入中…',
  demoLoginHint: '課堂 demo：admin / admin123',
  classroomNote: '課堂等級的登入：走一般 HTTP、沒有 HTTPS，請勿使用真實密碼。',
  // 總覽
  overviewTitle: '全站總覽',
  overviewDate: '營業日 {d}・每 10 秒更新',
  statTodayOrders: '今天訂單',
  statTodayOrdersSub: '線上 {n} 張',
  statRevenue: '今天營收',
  statRevenueSub: '已取餐訂單',
  statActive: '進行中訂單',
  statActiveSub: '已下單 / 製作中 / 可取餐',
  statStoresOpen: '營業中店家',
  statStoresOpenSub: '共 {total} 家・隱藏 {hidden} 家',
  statStudents: '註冊學生',
  statStudentsSub: '店家帳號 {n} 個',
  topStores: '今天最熱門的店',
  colRank: '#',
  colStore: '店家',
  colOrders: '訂單',
  colRevenue: '營收',
  noOrdersToday: '今天還沒有訂單',
  // 店家
  storesTitle: '店家管理',
  addStore: '＋ 新增店家',
  colCategory: '類別',
  colBuilding: '位置',
  colWait: '等待',
  colToday: '今天',
  colMenu: '菜單',
  colStatus: '狀態',
  colActions: '操作',
  minutes: '{n} 分',
  items: '{n} 項',
  open: '營業中',
  closed: '休息中',
  hidden: '已隱藏',
  visible: '學生看得到',
  edit: '編輯',
  setOpen: '開始營業',
  setClosed: '暫停營業',
  hide: '隱藏',
  unhide: '取消隱藏',
  hiddenHint: '隱藏的店家不會出現在學生端的列表、地圖和推薦，但店家帳號和歷史資料都保留。',
  editStore: '編輯店家',
  newStore: '新增店家',
  fName: '店名',
  fCategory: '類別',
  fTags: '標籤（用逗號分隔）',
  fBuilding: '位置 / 建築',
  fLat: '緯度',
  fLng: '經度',
  fDescription: '簡介',
  fOpen: '營業中（可以接單）',
  fHidden: '對學生隱藏',
  save: '儲存',
  cancel: '取消',
  saved: '已儲存 ✅',
  newStoreMenuNote: '新店家的菜單一開始是空的。',
  searchStores: '🔍 搜尋店名、類別、位置…',
  // 帳號
  accountsTitle: '帳號管理',
  allRoles: '全部角色',
  role_student: '學生',
  role_store: '店家',
  role_admin: '管理員',
  searchAccounts: '🔍 搜尋帳號、手機、名稱…',
  addAccount: '＋ 新增帳號',
  colLogin: '帳號',
  colName: '名稱',
  colRole: '角色',
  colBoundStore: '綁定店家',
  colCreated: '建立日期',
  active: '啟用中',
  inactive: '已停用',
  activate: '啟用',
  deactivate: '停用',
  resetPassword: '重設密碼',
  changeRole: '改角色',
  newPasswordFor: '幫 {login} 設定新密碼（至少 6 個字）',
  passwordReset: '已重設 {login} 的密碼，該帳號所有裝置都已登出',
  newAccount: '新增帳號',
  fRole: '角色',
  fLogin: '帳號（學生 = 手機；店家 / 管理員 = 小寫英數）',
  fDisplayName: '名稱',
  fPassword: '初始密碼（至少 6 個字）',
  fStore: '綁定店家',
  pickStore: '— 選擇店家 —',
  you: '（你）',
  noAccounts: '沒有符合的帳號',
  count: '共 {n} 筆',
  confirmDeactivate: '確定要停用 {login}？該帳號會立刻被登出。',
}

type Key = keyof typeof zh

const en: Record<Key, string> = {
  appTitle: 'Queueless Admin',
  brand: '🛠️ Queueless Admin',
  tabOverview: 'Overview',
  tabStores: 'Shops',
  tabAccounts: 'Accounts',
  logout: 'Log out',
  language: 'Language',
  appearance: 'Appearance',
  themeLight: 'Light',
  themeDark: 'Dark',
  themeSystem: 'System',
  loginTitle: 'Admin login',
  loginHint: 'Admin accounts only.',
  username: 'Username',
  password: 'Password',
  login: 'Log in',
  loggingIn: 'Logging in…',
  demoLoginHint: 'Class demo: admin / admin123',
  classroomNote: 'Classroom-grade login over plain HTTP (no HTTPS). Do not use a real password.',
  overviewTitle: 'Site overview',
  overviewDate: 'Business day {d} · refreshes every 10 s',
  statTodayOrders: 'Orders today',
  statTodayOrdersSub: '{n} online',
  statRevenue: 'Revenue today',
  statRevenueSub: 'Picked-up orders',
  statActive: 'Active orders',
  statActiveSub: 'Placed / preparing / ready',
  statStoresOpen: 'Shops open',
  statStoresOpenSub: '{total} total · {hidden} hidden',
  statStudents: 'Students registered',
  statStudentsSub: '{n} shop accounts',
  topStores: 'Busiest shops today',
  colRank: '#',
  colStore: 'Shop',
  colOrders: 'Orders',
  colRevenue: 'Revenue',
  noOrdersToday: 'No orders yet today',
  storesTitle: 'Shops',
  addStore: '+ Add shop',
  colCategory: 'Category',
  colBuilding: 'Location',
  colWait: 'Wait',
  colToday: 'Today',
  colMenu: 'Menu',
  colStatus: 'Status',
  colActions: 'Actions',
  minutes: '{n} min',
  items: '{n} items',
  open: 'Open',
  closed: 'Closed',
  hidden: 'Hidden',
  visible: 'Visible to students',
  edit: 'Edit',
  setOpen: 'Open',
  setClosed: 'Pause',
  hide: 'Hide',
  unhide: 'Unhide',
  hiddenHint: 'Hidden shops are left out of the student list, map and recommendations; their accounts and history are kept.',
  editStore: 'Edit shop',
  newStore: 'New shop',
  fName: 'Name',
  fCategory: 'Category',
  fTags: 'Tags (comma-separated)',
  fBuilding: 'Location / building',
  fLat: 'Latitude',
  fLng: 'Longitude',
  fDescription: 'Description',
  fOpen: 'Open (taking orders)',
  fHidden: 'Hide from students',
  save: 'Save',
  cancel: 'Cancel',
  saved: 'Saved ✅',
  newStoreMenuNote: 'A new shop starts with an empty menu.',
  searchStores: '🔍 Search name, category, location…',
  accountsTitle: 'Accounts',
  allRoles: 'All roles',
  role_student: 'Student',
  role_store: 'Shop',
  role_admin: 'Admin',
  searchAccounts: '🔍 Search login, phone, name…',
  addAccount: '+ Add account',
  colLogin: 'Login',
  colName: 'Name',
  colRole: 'Role',
  colBoundStore: 'Shop',
  colCreated: 'Created',
  active: 'Active',
  inactive: 'Disabled',
  activate: 'Enable',
  deactivate: 'Disable',
  resetPassword: 'Reset password',
  changeRole: 'Change role',
  newPasswordFor: 'New password for {login} (at least 6 characters)',
  passwordReset: 'Password for {login} reset; all its sessions were logged out',
  newAccount: 'New account',
  fRole: 'Role',
  fLogin: 'Login (student = mobile; shop / admin = lowercase letters & digits)',
  fDisplayName: 'Name',
  fPassword: 'Initial password (at least 6 characters)',
  fStore: 'Shop',
  pickStore: '— Pick a shop —',
  you: ' (you)',
  noAccounts: 'No matching accounts',
  count: '{n} total',
  confirmDeactivate: 'Disable {login}? It will be logged out right away.',
}

// 後端的中文錯誤訊息 → 英文
const ERRORS_EN: Record<string, string> = {
  請先登入: 'Please log in first',
  '登入已過期，請重新登入': 'Your session expired — please log in again',
  帳號或密碼錯誤: 'Wrong username or password',
  這個帳號已被停用: 'This account has been disabled',
  '這裡是管理端，請用管理員帳號登入': 'This is the admin app — log in with an admin account',
  沒有權限: 'Not allowed',
  '密碼至少要 6 個字': 'Password must be at least 6 characters',
  這個帳號已經存在: 'That login already exists',
  店家帳號要綁定一家存在的店: 'A shop account must be bound to an existing shop',
  不能停用或降級自己的帳號: "You can't disable or demote your own account",
  '帳號名稱只能用 3–30 個小寫英文、數字、底線、點或減號': 'Usernames are 3–30 lowercase letters, digits, _ . or -',
  '學生帳號必須是手機號碼，店家 / 管理員帳號必須是英數帳號名稱': 'Student logins must be mobile numbers; shop/admin logins must be usernames',
  店名和類別必填: 'Name and category are required',
  找不到這家店: 'Shop not found',
  找不到這個帳號: 'Account not found',
  '請輸入正確的台灣手機號碼（例如 0912-345-678）': 'Enter a valid Taiwan mobile number (e.g. 0912-345-678)',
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
  const tError = (message: string) => (lang === 'en' ? (ERRORS_EN[message] ?? message) : message)
  return <I18nContext.Provider value={{ lang, setLang, t, tError }}>{children}</I18nContext.Provider>
}

export function useI18n(): I18n {
  const ctx = useContext(I18nContext)
  if (!ctx) throw new Error('useI18n 必須在 <I18nProvider> 裡面使用')
  return ctx
}
