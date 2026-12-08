// api.ts —— 店家端跟後端溝通的程式。

// 後端網址：從環境變數 VITE_API_BASE_URL 讀；沒設定就用「目前網頁的主機名稱 + :8000」。
export const API_BASE_URL: string =
  import.meta.env.VITE_API_BASE_URL ?? `http://${window.location.hostname || 'localhost'}:8000`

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
  is_open: boolean
  estimated_wait_minutes: number
  crowd_level: CrowdLevel
  active_order_count: number
  prep_minutes: number
  prep_minutes_setting: number
  prep_source: 'setting' | 'recent'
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
  default_prep_minutes: number | null // 品項預設製餐時間（分鐘）；null = 未設定 → 預估用店家的每單分鐘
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

// 共用的請求函式：送出請求、檢查錯誤、把回應轉成 JSON
async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: { 'Content-Type': 'application/json', ...init?.headers },
  })
  if (!res.ok) {
    let message = `${res.status} ${res.statusText}`
    try {
      const body = await res.json()
      if (typeof body.detail === 'string') message = body.detail
    } catch {
      // 回應不是 JSON，就用預設訊息
    }
    throw new Error(message)
  }
  return res.json() as Promise<T>
}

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
export const setStorePrep = (storeId: number, minutes: number) =>
  request<StoreAdmin>(`/store/${storeId}/prep`, { method: 'PATCH', body: JSON.stringify({ avg_prep_minutes: minutes }) })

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
