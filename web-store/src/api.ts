// api.ts —— 店家端跟後端溝通的程式。

// 後端網址：從環境變數 VITE_API_BASE_URL 讀；沒設定就用「目前網頁的主機名稱 + 後端 port（VITE_API_PORT，預設 8760）」。
export const API_BASE_URL: string =
  import.meta.env.VITE_API_BASE_URL ??
  `http://${window.location.hostname || 'localhost'}:${import.meta.env.VITE_API_PORT || '8760'}`

export type OrderStatus = 'pending' | 'preparing' | 'ready' | 'picked_up'
export type OrderSource = 'online' | 'counter'
export type CrowdLevel = 'green' | 'yellow' | 'red'

export interface FeedbackStats {
  count: number
  average_delta_minutes: number | null // 負 = 通常比預估早，正 = 通常比預估晚
  within_2_minutes_pct: number | null
  earlier_count: number
  on_time_count: number
  later_count: number
  eta_adjust_minutes: number
}

export interface Store {
  id: number
  name: string
  category: string
  tags: string[]
  building: string
  description: string
  is_open: boolean // 「暫停接單」開關（false = 暫停）
  // ---- 營業時間（後端用台灣時間算好）----
  open_now: boolean // 現在能不能點餐 = 沒暫停 + 在營業時間內
  closed_reason: 'paused' | 'hours' | null
  has_hours: boolean
  opening_hours: Record<string, string[][]> | null // mon..sun → [[開始, 結束], ...]；公休 = []
  today_ranges: string[][]
  closes_at: string | null
  next_open_at: string | null
  hours_verified: boolean
  hours_source: string
  hours_note: string
  server_now: string | null
  estimated_wait_minutes: number
  crowd_level: CrowdLevel
  active_order_count: number
  actual_avg_wait_minutes: number // 過去實際平均：同樣加總，但用品項近 30 天實際平均
}

export interface StoreAdmin extends Store {
  feedback: FeedbackStats
}

export interface MenuItem {
  id: number
  store_id: number
  name: string
  price: number
  is_available: boolean
}

// 店家端菜單：多了單位成本（學生端 API 不會回傳成本）
export interface MenuItemAdmin extends MenuItem {
  unit_cost: number | null
  default_prep_minutes: number | null // 品項預設製餐時間（分鐘 / 份）；null = 未設定 → 預估改用近 30 天平均，再沒有就用 5 分
  avg_prep_minutes_30d: number | null // 近 30 天實際平均出餐時間（接單開始製作 → 做好了）；null = 沒有資料
  prep_sample_count: number // 平均用了幾張訂單
}

export type ReportPeriod = 'day' | 'month' | 'year'

export interface ReportTotals {
  order_count: number
  revenue: number
  cost: number
  profit: number
  margin_pct: number | null
  costed_revenue: number
  uncosted_revenue: number
}

export interface ReportItem {
  menu_item_id: number
  name: string
  quantity: number
  revenue: number
  unit_cost: number | null
  cost: number | null
  profit: number | null
}

export interface ReportPoint {
  label: string
  orders: number
  revenue: number
  profit: number
}

export interface StoreReport {
  store_id: number
  period: ReportPeriod
  date: string
  start_date: string
  end_date: string
  totals: ReportTotals
  items: ReportItem[]
  series: ReportPoint[]
  uncosted_item_count: number
}

export interface OrderItem {
  menu_item_id: number
  name: string
  unit_price: number
  quantity: number
}

export interface Order {
  id: number
  store_id: number
  store_name: string
  source: OrderSource
  pickup_number: number
  customer_name: string | null
  phone_masked: string | null
  has_phone: boolean
  status: OrderStatus
  total_price: number
  items: OrderItem[]
  created_at: string
  orders_ahead: number
  estimated_wait_minutes: number
  estimated_ready_at: string | null
}

export interface CallingBoard {
  store_id: number
  store_name: string
  is_open: boolean
  preparing_numbers: number[]
  ready_numbers: number[]
  estimated_wait_minutes: number
  actual_avg_wait_minutes: number
  crowd_level: CrowdLevel
}

// 取餐號碼顯示成 3 位數，例如 7 → "007"
export const formatNumber = (n: number) => String(n).padStart(3, '0')

export function normalizePhone(raw: string): string | null {
  let s = raw.replace(/[\s\-()]+/g, '')
  if (s.startsWith('+886')) s = '0' + s.slice(4)
  else if (s.startsWith('886')) s = '0' + s.slice(3)
  return /^09\d{8}$/.test(s) ? s : null
}

// 共用的請求函式：送出請求（有登入就帶 token）、檢查錯誤、把回應轉成 JSON
async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const token = loadAuth()?.token
  const res = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...init?.headers,
    },
  })
  if (!res.ok) {
    // 帶了 token 卻被說沒登入 = token 過期 / 被登出（例如重新 seed、帳號被停用）→ 清掉並通知畫面回到登入
    if (res.status === 401 && token) {
      clearAuth()
      window.dispatchEvent(new Event(AUTH_EXPIRED_EVENT))
    }
    let message = `${res.status} ${res.statusText}`
    try {
      const body = await res.json()
      if (typeof body.detail === 'string') message = body.detail
      else if (body.detail && typeof body.detail.message_zh === 'string') {
        // 營業時間 / 暫停接單的 409：{ code, message_zh, message_en, ... }
        message = body.detail.message_zh
        if (typeof body.detail.message_en === 'string') ENGLISH_ERRORS.set(message, body.detail.message_en)
      }
    } catch {
      // 回應不是 JSON，就用預設訊息
    }
    throw new Error(message)
  }
  if (res.status === 204) return null as T
  return res.json() as Promise<T>
}

// 後端有附英文版的錯誤訊息（中文 → 英文），i18n 的 tError 會查這張表
export const ENGLISH_ERRORS = new Map<string, string>()

function parseTime(iso: string): Date {
  const hasZone = /[zZ]|[+-]\d\d:\d\d$/.test(iso)
  return new Date(hasZone ? iso : `${iso}Z`)
}

export function formatTime(iso: string, locale: string): string {
  return parseTime(iso).toLocaleTimeString(locale, { hour: '2-digit', minute: '2-digit' })
}

// 每個狀態的下一步（跟後端 NEXT_STATUS 一樣）
export const NEXT_STATUS: Partial<Record<OrderStatus, OrderStatus>> = {
  pending: 'preparing',
  preparing: 'ready',
  ready: 'picked_up',
}

// ---- 店家端用到的 API ----
// TODO（之後的階段）：店家登入，現在任何人都能選任何一家店
export const getStores = () => request<Store[]>('/stores?sort=name')
export const getStoreAdmin = (storeId: number) => request<StoreAdmin>(`/store/${storeId}`)
export const getMenu = (storeId: number) => request<MenuItem[]>(`/stores/${storeId}/menu`)
export const getCalling = (storeId: number) => request<CallingBoard>(`/stores/${storeId}/calling`)
export const getStoreOrders = (storeId: number) => request<Order[]>(`/store/${storeId}/orders`)
export const createCounterOrder = (
  storeId: number,
  data: { name?: string; phone?: string; items: { menu_item_id: number; quantity: number }[] },
) => request<Order>(`/store/${storeId}/orders`, { method: 'POST', body: JSON.stringify(data) })
export const updateOrderStatus = (storeId: number, orderId: number, status: OrderStatus) =>
  request<Order>(`/store/${storeId}/orders/${orderId}/status`, { method: 'PATCH', body: JSON.stringify({ status }) })
export const setStoreOpen = (storeId: number, isOpen: boolean) =>
  request<StoreAdmin>(`/store/${storeId}/open`, { method: 'PATCH', body: JSON.stringify({ is_open: isOpen }) })

// 店家設定自己的每週營業時間（傳 null = 清除，不限制點餐）；管理員呼叫會得到 403
export const setStoreHours = (storeId: number, week: Record<string, string[][]> | null, note: string) =>
  request<StoreAdmin>(`/store/${storeId}/hours`, {
    method: 'PUT',
    body: JSON.stringify({ opening_hours: week, hours_note: note }),
  })

// ---- 品項成本與報表：全部只呼叫「自己的」後端（API_BASE_URL），沒有任何第三方 / 外部服務 ----
export const getMenuAdmin = (storeId: number) => request<MenuItemAdmin[]>(`/store/${storeId}/menu`)
export const setItemCost = (storeId: number, itemId: number, unitCost: number | null) =>
  request<MenuItemAdmin>(`/store/${storeId}/menu/${itemId}/cost`, {
    method: 'PATCH',
    body: JSON.stringify({ unit_cost: unitCost }),
  })
export const setItemPrep = (storeId: number, itemId: number, minutes: number | null) =>
  request<MenuItemAdmin>(`/store/${storeId}/menu/${itemId}/prep`, {
    method: 'PATCH',
    body: JSON.stringify({ default_prep_minutes: minutes }),
  })
export const getReport = (storeId: number, period: ReportPeriod, date?: string | null) => {
  const params = new URLSearchParams({ period })
  if (date) params.set('date', date)
  return request<StoreReport>(`/store/${storeId}/report?${params}`)
}

// ---- 登入（token 存在這個瀏覽器的 localStorage，每個請求帶 Authorization: Bearer <token>）----
export type Role = 'student' | 'store' | 'admin'
export interface Account {
  id: number
  role: Role
  login: string
  display_name: string
  phone: string | null
  store_id: number | null
  store_name: string | null
  is_active: boolean
  created_at: string
}
interface LoginResult {
  token: string
  expires_at: string
  account: Account
}

const AUTH_KEY = 'queueless.auth.v1'
export const AUTH_EXPIRED_EVENT = 'queueless:auth-expired'

export function loadAuth(): { token: string; account: Account } | null {
  try {
    const raw = localStorage.getItem(AUTH_KEY)
    const parsed = raw ? JSON.parse(raw) : null
    return parsed && typeof parsed.token === 'string' && parsed.account ? parsed : null
  } catch {
    return null
  }
}
export function saveAuth(token: string, account: Account) {
  localStorage.setItem(AUTH_KEY, JSON.stringify({ token, account }))
}
export function clearAuth() {
  localStorage.removeItem(AUTH_KEY)
}

export const apiLogin = (login: string, password: string, portal: Role) =>
  request<LoginResult>('/auth/login', { method: 'POST', body: JSON.stringify({ login, password, portal }) })
export const apiRegister = (phone: string, name: string, password: string) =>
  request<LoginResult>('/auth/register', { method: 'POST', body: JSON.stringify({ phone, name, password }) })
export const apiMe = () => request<Account>('/auth/me')
export const apiLogout = () => request<null>('/auth/logout', { method: 'POST' })
export const apiChangePassword = (oldPassword: string, newPassword: string) =>
  request<null>('/auth/password', { method: 'POST', body: JSON.stringify({ old_password: oldPassword, new_password: newPassword }) })
