// api.ts —— 所有跟後端溝通的程式都放這裡，畫面元件只要呼叫這些函式就好。

// 後端網址：從環境變數 VITE_API_BASE_URL 讀；沒設定就用「目前網頁的主機名稱 + :8000」。
// 這樣在電腦上開 localhost 會連 localhost:8000，用手機開 http://電腦IP:5173 就會自動連 http://電腦IP:8000。
export const API_BASE_URL: string =
  import.meta.env.VITE_API_BASE_URL ?? `http://${window.location.hostname || 'localhost'}:8000`

export type OrderStatus = 'pending' | 'preparing' | 'ready' | 'picked_up'
export type CrowdLevel = 'green' | 'yellow' | 'red'
export type WaitSource = 'store' | 'reports' | 'orders' | 'none'

export interface Store {
  id: number
  name: string
  category: string
  tags: string[]
  building: string
  latitude: number | null
  longitude: number | null
  description: string
  is_open: boolean
  estimated_wait_minutes: number
  crowd_level: CrowdLevel
  wait_source: WaitSource
  recent_report_count: number
  pending_order_count: number
  last_report_at: string | null
}

export interface QueueReport {
  id: number
  store_id: number
  queue_length: number | null
  wait_minutes: number | null
  ticket_number: string | null
  created_at: string
}

export interface StoreDetail extends Store {
  recent_reports: QueueReport[]
}

export interface MenuItem {
  id: number
  store_id: number
  name: string
  price: number
  is_available: boolean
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
  student_id: string
  status: OrderStatus
  total_price: number
  items: OrderItem[]
  created_at: string
  updated_at: string
  orders_ahead: number
  estimated_wait_minutes: number
}

export const STATUS_LABEL: Record<OrderStatus, string> = {
  pending: '已下單',
  preparing: '製作中',
  ready: '可取餐',
  picked_up: '已取餐',
}

export const CROWD_LABEL: Record<CrowdLevel, string> = {
  green: '人少',
  yellow: '普通',
  red: '很擠',
}

export const SOURCE_LABEL: Record<WaitSource, string> = {
  store: '店家提供',
  reports: '同學回報',
  orders: '預購單估計',
  none: '尚無資料',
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

// 後端存的是 UTC 時間，這裡換成台灣時間顯示
export function formatTime(iso: string): string {
  return parseTime(iso).toLocaleTimeString('zh-TW', { hour: '2-digit', minute: '2-digit' })
}

// 「幾分鐘前」
export function minutesAgo(iso: string): string {
  const mins = Math.max(0, Math.round((Date.now() - parseTime(iso).getTime()) / 60_000))
  return mins === 0 ? '剛剛' : `${mins} 分鐘前`
}

export interface ReportResult {
  report: QueueReport
  points_awarded: number
  points_balance: number
  message: string
}

export interface PointsSummary {
  student_id: string
  balance: number
  discount_ntd: number
  points_per_discount: number
  discount_unit_ntd: number
  history: { delta: number; reason: string; created_at: string }[]
}

export interface StoreFilters {
  q?: string
  category?: string
  crowd?: CrowdLevel | ''
  max_wait?: number | ''
}

// ---- 學生端用到的 API ----
export function getStores(filters: StoreFilters = {}) {
  // URLSearchParams 會幫我們把中文等特殊字元正確編碼進網址
  const params = new URLSearchParams({ sort: 'wait' })
  if (filters.q) params.set('q', filters.q)
  if (filters.category) params.set('category', filters.category)
  if (filters.crowd) params.set('crowd', filters.crowd)
  if (filters.max_wait !== undefined && filters.max_wait !== '') params.set('max_wait', String(filters.max_wait))
  return request<Store[]>(`/stores?${params}`)
}
export const getCategories = () => request<string[]>('/categories')
export const getStore = (storeId: number) => request<StoreDetail>(`/stores/${storeId}`)
export const getMenu = (storeId: number) => request<MenuItem[]>(`/stores/${storeId}/menu`)
export const createReport = (
  storeId: number,
  data: { student_id: string; queue_length?: number; wait_minutes?: number; ticket_number?: string },
) => request<ReportResult>(`/stores/${storeId}/reports`, { method: 'POST', body: JSON.stringify(data) })
export const getPoints = (studentId: string) =>
  request<PointsSummary>(`/students/${encodeURIComponent(studentId)}/points`)
export const getOrder = (orderId: number) => request<Order>(`/orders/${orderId}`)
export const createOrder = (data: {
  store_id: number
  student_id: string
  items: { menu_item_id: number; quantity: number }[]
}) => request<Order>('/orders', { method: 'POST', body: JSON.stringify(data) })
