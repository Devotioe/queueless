// api.ts —— 管理端跟後端溝通的程式。所有 /admin/... API 都要管理員登入。

// 後端網址：從環境變數 VITE_API_BASE_URL 讀；沒設定就用「目前網頁的主機名稱 + 後端 port（VITE_API_PORT，預設 8760）」。
export const API_BASE_URL: string =
  import.meta.env.VITE_API_BASE_URL ??
  `http://${window.location.hostname || 'localhost'}:${import.meta.env.VITE_API_PORT || '8760'}`

export type CrowdLevel = 'green' | 'yellow' | 'red'

export interface AdminStore {
  id: number
  name: string
  category: string
  tags: string[]
  building: string
  latitude: number | null
  longitude: number | null
  description: string
  is_open: boolean // 「暫停接單」開關（false = 暫停）
  is_hidden: boolean
  // ---- 營業時間（只能看；店家自己在店家端改）----
  open_now: boolean // 現在能不能點餐 = 沒暫停 + 在營業時間內
  closed_reason: 'paused' | 'hours' | null
  has_hours: boolean
  opening_hours: Record<string, string[][]> | null
  today_ranges: string[][]
  hours_verified: boolean
  hours_source: string
  hours_note: string
  estimated_wait_minutes: number
  actual_avg_wait_minutes: number
  crowd_level: CrowdLevel
  active_order_count: number
  menu_item_count: number
  today_order_count: number
  account_count: number
}

export interface StoreWrite {
  name?: string
  category?: string
  tags?: string[]
  building?: string
  latitude?: number | null
  longitude?: number | null
  description?: string
  is_open?: boolean
  is_hidden?: boolean
}

export interface Overview {
  business_date: string
  today_orders: number
  today_online_orders: number
  active_orders: number
  stores_total: number
  stores_open: number
  stores_hidden: number
  students_registered: number
  store_accounts: number
  top_stores: { store_id: number; name: string; orders: number }[]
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
    } catch {
      // 回應不是 JSON，就用預設訊息
    }
    throw new Error(message)
  }
  if (res.status === 204) return null as T
  return res.json() as Promise<T>
}

export const getOverview = () => request<Overview>('/admin/overview')
export const getAdminStores = () => request<AdminStore[]>('/admin/stores')
export const createStore = (data: StoreWrite) => request<AdminStore>('/admin/stores', { method: 'POST', body: JSON.stringify(data) })
export const updateStore = (id: number, data: StoreWrite) =>
  request<AdminStore>(`/admin/stores/${id}`, { method: 'PATCH', body: JSON.stringify(data) })

export const getAccounts = (role?: Role | '', q?: string) => {
  const params = new URLSearchParams()
  if (role) params.set('role', role)
  if (q && q.trim()) params.set('q', q.trim())
  const qs = params.toString()
  return request<Account[]>(`/admin/accounts${qs ? `?${qs}` : ''}`)
}
export const createAccount = (data: { role: Role; login: string; display_name: string; password: string; store_id?: number | null }) =>
  request<Account>('/admin/accounts', { method: 'POST', body: JSON.stringify(data) })
export const updateAccount = (id: number, data: { role?: Role; display_name?: string; store_id?: number | null; is_active?: boolean }) =>
  request<Account>(`/admin/accounts/${id}`, { method: 'PATCH', body: JSON.stringify(data) })
export const resetPassword = (id: number, newPassword: string) =>
  request<null>(`/admin/accounts/${id}/password`, { method: 'POST', body: JSON.stringify({ new_password: newPassword }) })

export function formatDate(iso: string, locale: string): string {
  const hasZone = /[zZ]|[+-]\d\d:\d\d$/.test(iso)
  return new Date(hasZone ? iso : `${iso}Z`).toLocaleDateString(locale, { year: 'numeric', month: '2-digit', day: '2-digit' })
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
