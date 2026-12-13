// api.ts —— 所有跟後端溝通的程式都放這裡，畫面元件只要呼叫這些函式就好。

// 後端網址：從環境變數 VITE_API_BASE_URL 讀；沒設定就用「目前網頁的主機名稱 + 後端 port（VITE_API_PORT，預設 8760）」。
// 這樣在電腦上開 localhost 會連 localhost:8760，用手機開 http://電腦IP:5760 就會自動連 http://電腦IP:8760。
export const API_BASE_URL: string =
  import.meta.env.VITE_API_BASE_URL ??
  `http://${window.location.hostname || 'localhost'}:${import.meta.env.VITE_API_PORT || '8760'}`

export type OrderStatus = 'pending' | 'preparing' | 'ready' | 'picked_up'
export type OrderSource = 'online' | 'counter'
export type CrowdLevel = 'green' | 'yellow' | 'red'

export interface Store {
  id: number
  name: string
  category: string
  tags: string[]
  building: string
  latitude: number | null
  longitude: number | null
  description: string
  is_open: boolean // 店家的「暫停接單」開關（false = 暫停）。要不要顯示可以點餐請看 open_now
  // ---- 營業時間（後端用台灣時間算好；沒營業時間資料的店 has_hours = false，不限制點餐）----
  open_now: boolean // 現在能不能點餐 = 沒暫停 + 在營業時間內
  closed_reason: 'paused' | 'hours' | null
  has_hours: boolean
  opening_hours: Record<string, string[][]> | null // mon..sun → [[開始, 結束], ...]；公休 = []
  today_ranges: string[][]
  closes_at: string | null // 營業中：這一段幾點打烊（UTC ISO）
  next_open_at: string | null // 休息中：下次開門（UTC ISO）
  hours_verified: boolean
  hours_source: string
  hours_note: string
  server_now: string | null // 後端現在的時間（demo 時可能是假時間）
  estimated_wait_minutes: number // 系統預估：還沒做好的每一張單 Σ（品項預設製餐時間 × 份數）
  crowd_level: CrowdLevel
  active_order_count: number // 還沒做好的訂單（線上 + 櫃台）
  actual_avg_wait_minutes: number // 過去實際平均：同樣加總，但用品項近 30 天實際平均
  past_avg_wait_min: number | null // 過去平均：近 30 天已完成訂單「下單 → 做好」實際平均分鐘；null = 資料不足
  rating: number | null // Google 地圖星等快照（1～5）；null = 沒有資料
  rating_count: number | null // Google 地圖評論數
  ratings_as_of: string | null // 星等快照日期
}

export interface StoreDetail extends Store {
  now_calling: number[] // 可取餐的號碼
  preparing_numbers: number[]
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
  source: OrderSource
  pickup_number: number
  business_date: string
  customer_name: string | null
  phone_masked: string | null
  has_phone: boolean
  status: OrderStatus
  total_price: number
  items: OrderItem[]
  created_at: string
  updated_at: string
  started_at: string | null
  ready_at: string | null
  picked_up_at: string | null
  orders_ahead: number
  estimated_wait_minutes: number // 系統預估
  actual_avg_wait_minutes: number // 過去實際平均（次要參考）
  estimated_ready_at: string | null
  initial_wait_minutes: number
  initial_estimated_ready_at: string | null
  points_awarded: number
  feedback_delta_minutes: number | null
  feedback_skipped: boolean
  can_give_feedback: boolean
  can_confirm_pickup: boolean
}

export interface FeedbackResult {
  order: Order
  points_awarded: number
  points_balance: number | null
  message: string
}

export interface PointsSummary {
  phone: string
  phone_masked: string
  balance: number
  discount_ntd: number
  points_per_discount: number
  discount_unit_ntd: number
  points_per_order: number
  history: { delta: number; reason: string; created_at: string }[]
}

export interface StoreFilters {
  q?: string
  category?: string
  crowd?: CrowdLevel | ''
  max_wait?: number | ''
}

// 取餐號碼顯示成 3 位數，例如 7 → "007"
export const formatNumber = (n: number) => String(n).padStart(3, '0')

// 台灣手機：去掉空格和連字號，+886 / 886 改成 0 開頭，必須是 09 再加 8 碼
export function normalizePhone(raw: string): string | null {
  let s = raw.replace(/[\s\-()]+/g, '')
  if (s.startsWith('+886')) s = '0' + s.slice(4)
  else if (s.startsWith('886')) s = '0' + s.slice(3)
  return /^09\d{8}$/.test(s) ? s : null
}

export function formatPhone(phone: string): string {
  return `${phone.slice(0, 4)}-${phone.slice(4, 7)}-${phone.slice(7)}`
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
        // 營業時間相關的 409：{ code, message_zh, message_en, ... }。中文當訊息本身，英文記起來給 tError 查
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

// 後端有附英文版的錯誤訊息（中文訊息 → 英文訊息），i18n 的 tError 會查這張表
export const ENGLISH_ERRORS = new Map<string, string>()

function parseTime(iso: string): Date {
  const hasZone = /[zZ]|[+-]\d\d:\d\d$/.test(iso)
  return new Date(hasZone ? iso : `${iso}Z`)
}

// 後端存的是 UTC 時間，這裡換成使用者所在時區顯示（台灣就是 UTC+8）
export function formatTime(iso: string, locale: string): string {
  return parseTime(iso).toLocaleTimeString(locale, { hour: '2-digit', minute: '2-digit' })
}

export function formatDateTime(iso: string, locale: string): string {
  return parseTime(iso).toLocaleString(locale, { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' })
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
export const getPoints = (phone: string) =>
  request<PointsSummary>(`/customers/${encodeURIComponent(phone)}/points`)
export const getMyOrders = (phone: string) =>
  request<Order[]>(`/customers/${encodeURIComponent(phone)}/orders`)
export const getOrder = (orderId: number) => request<Order>(`/orders/${orderId}`)
// 點餐要先登入：姓名和手機由後端直接用登入帳號的
export const createOrder = (data: {
  store_id: number
  items: { menu_item_id: number; quantity: number }[]
}) => request<Order>('/orders', { method: 'POST', body: JSON.stringify(data) })
export const confirmPickup = (orderId: number) =>
  request<Order>(`/orders/${orderId}/pickup`, { method: 'POST' })
// 取餐後回饋：比預估早（負數）/ 晚（正數）幾分鐘，0 = 很準；skip=true 表示不回報
export const sendFeedback = (orderId: number, deltaMinutes: number) =>
  request<FeedbackResult>(`/orders/${orderId}/feedback`, {
    method: 'POST',
    body: JSON.stringify({ delta_minutes: deltaMinutes }),
  })
export const skipFeedback = (orderId: number) =>
  request<FeedbackResult>(`/orders/${orderId}/feedback`, {
    method: 'POST',
    body: JSON.stringify({ skipped: true }),
  })

// ---- 口味偏好（註冊小問卷；規則見 backend/app/preferences.py）----
export type BudgetKey = 'under80' | '80_120' | '120_180' | 'over180'
export type WalkMinutes = 5 | 10 | 15
export type DietKey = 'no_spicy' | 'vegetarian' | 'no_beef' | 'no_seafood'
export const BUDGET_KEYS: BudgetKey[] = ['under80', '80_120', '120_180', 'over180']
export const WALK_OPTIONS: WalkMinutes[] = [5, 10, 15]
export const DIET_KEYS: DietKey[] = ['no_spicy', 'vegetarian', 'no_beef', 'no_seafood']

export interface Preferences {
  categories: string[]
  budget: BudgetKey | null
  walk_minutes: WalkMinutes | null
  diet: DietKey[]
}
export interface PreferencesRead extends Preferences {
  is_set: boolean
  updated_at: string | null
}

export const getPreferences = () => request<PreferencesRead>('/preferences')
export const putPreferences = (prefs: Preferences) => request<PreferencesRead>('/preferences', { method: 'PUT', body: JSON.stringify(prefs) })
export const deletePreferences = () => request<void>('/preferences', { method: 'DELETE' })

// ---- 為你推薦（規則式加權打分，公式見 backend/app/recommend.py）----
export type RecReasonCode = 'no_wait' | 'pref_match' | 'popular' | 'similar_swap' | 'similar' | 'similar_closed' | 'try_new'
export type RecRowKey = 'no_wait' | 'pref_match' | 'popular' | 'similar' | 'try_new'
export type RecBadge = 'fav_category' | 'in_budget' | 'walkable' | 'veg_option'
export type Meal = 'morning' | 'lunch' | 'afternoon' | 'dinner' | 'late'

export interface RecItem {
  store: Store
  distance_m: number
  score: number
  reason: { code: RecReasonCode; params: Record<string, string | number> }
  badges: RecBadge[] // 有填口味偏好才會有
}
export interface RecRow {
  key: RecRowKey
  items: RecItem[]
}
export interface Recommendations {
  prefs: { categories: string[]; budget: BudgetKey | null; walk_minutes: WalkMinutes | null; diet: DietKey[]; filtered_out: string[] } | null
  cold_start: boolean
  meal: Meal
  hour: number
  reference: 'user' | 'nccu_gate'
  profile: { order_count: number; top_stores: string[]; top_categories: string[]; top_items: string[]; avg_unit_price: number | null }
  rows: RecRow[]
}

export const getRecommendations = (opts: { phone?: string | null; lat?: number; lng?: number; hour?: number }) => {
  const params = new URLSearchParams()
  if (opts.phone) params.set('phone', opts.phone)
  if (opts.lat !== undefined && opts.lng !== undefined) {
    params.set('lat', String(opts.lat))
    params.set('lng', String(opts.lng))
  }
  if (opts.hour !== undefined) params.set('hour', String(opts.hour))
  const qs = params.toString()
  return request<Recommendations>(`/recommendations${qs ? `?${qs}` : ''}`)
}

// ---- AI 推薦（規則式候選 + OpenAI 重排 / 寫理由；沒有 key 或出錯時後端會安靜地回規則式結果）----
export type AiFallbackReason = 'no_key' | 'disabled' | 'timeout' | 'error' | 'rate_limited' | 'invalid_output' | 'no_candidates'
export interface AiPick {
  store: Store
  distance_m: number
  badges: RecBadge[]
  ai_reason: string | null // AI 寫的理由（ai_used = true 才有）
  reason: RecItem['reason'] | null // 規則式理由（fallback 時用）
}
export interface AiRecommendations {
  ai_used: boolean
  fallback_reason: AiFallbackReason | null
  model: string | null
  query: string | null
  summary: string | null
  picks: AiPick[]
  cached: boolean
  reply_lang?: 'zh-TW' | 'en' // 這次回答的語言（依輸入文字的語言；沒輸入就依畫面語言）
  meal: Meal
  hour: number
  reference: 'user' | 'nccu_gate'
}
export const AI_QUERY_MAX = 80
export const getAiRecommendations = (opts: { query?: string; lat?: number; lng?: number; hour?: number; lang?: string }) =>
  request<AiRecommendations>('/recommendations/ai', { method: 'POST', body: JSON.stringify(opts) })

// ---- 登入（token 存在這個瀏覽器的 localStorage，每個請求帶 Authorization: Bearer <token>）----
export type Role = 'student' | 'store' | 'admin'
export interface Account {
  id: number
  role: Role
  login: string
  display_name: string
  phone: string | null // 用 Google 登入、還沒設手機的學生是 null
  email: string | null // 綁定的政大 Google email
  google_linked: boolean
  has_password: boolean // false = 只用 Google 登入，還沒設密碼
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
export interface GoogleConfig {
  enabled: boolean
  client_id: string | null
  allowed_domains: string[]
}
export interface GoogleLoginResult extends LoginResult {
  is_new: boolean // 第一次用 Google 登入（剛建立帳號）
  needs_phone: boolean // 還沒有手機
}
export const getGoogleConfig = () => request<GoogleConfig>('/auth/google/config')
export const apiGoogleLogin = (credential: string) =>
  request<GoogleLoginResult>('/auth/google', { method: 'POST', body: JSON.stringify({ credential }) })
export const apiGoogleLink = (credential: string) =>
  request<Account>('/auth/google/link', { method: 'POST', body: JSON.stringify({ credential }) })
export const apiSetPhone = (phone: string) => request<Account>('/auth/phone', { method: 'POST', body: JSON.stringify({ phone }) })
export const apiMe = () => request<Account>('/auth/me')
export const apiLogout = () => request<null>('/auth/logout', { method: 'POST' })
export const apiChangePassword = (oldPassword: string, newPassword: string) =>
  request<null>('/auth/password', { method: 'POST', body: JSON.stringify({ old_password: oldPassword, new_password: newPassword }) })

// ---- 首頁：本週人氣榜 ----
export type BoardKind = 'food' | 'drink'
export interface LeaderboardEntry {
  rank: number
  menu_item_id: number
  item_name: string
  store_id: number
  store_name: string
  store_category: string
  servings: number // 本週份數（已做好 / 已取餐訂單的 quantity 加總）
  order_count: number
}
export interface Leaderboard {
  kind: BoardKind
  week_start: string
  week_end: string
  next_reset_at: string
  total_servings: number // 這一類（食物 / 飲料）本週份數
  total_servings_all: number
  total_orders: number
  distinct_students: number
  entries: LeaderboardEntry[]
}
export const getLeaderboard = (kind: BoardKind, limit = 10) =>
  request<Leaderboard>(`/leaderboard?kind=${kind}&limit=${limit}`)
