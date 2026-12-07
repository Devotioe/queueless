import { useEffect, useRef, useState } from 'react'
import StoreList from './StoreList'
import StoreDetailPage from './StoreDetailPage'
import OrderStatusPage from './OrderStatusPage'
import PointsPage from './PointsPage'
import ReadyToast from './ReadyToast'
import Settings from './Settings'
import { getMyOrders, getOrder, normalizePhone, type Order, type OrderStatus } from './api'
import { useI18n } from './i18n'

// 畫面：店家列表 → 店家詳細（看佇列 / 點餐）→ 訂單狀態（取餐號碼、前面幾張、預計時間、取餐後回饋）；另有「我的點數」
// 為了保持簡單，沒有用 react-router，而是用一個 state 記住「現在在哪個畫面」
type View =
  | { name: 'stores' }
  | { name: 'store'; storeId: number }
  | { name: 'order'; orderId: number }
  | { name: 'points' }

const NAME_KEY = 'queueless.customerName'
const PHONE_KEY = 'queueless.phone'
const MY_ORDERS_KEY = 'queueless.myOrders.v3'
// 取餐後若一直不回報、也不按「不回報」，過了這段時間就從「我的訂單」移到歷史
export const FEEDBACK_GRACE_MS = 30 * 60 * 1000

// 記住「我的訂單」：訂單 id（查詢用）+ 取餐號碼 + 店名（顯示用）；狀態用來決定要不要移到歷史
export interface MyOrder {
  id: number
  number: number
  store: string
  status?: OrderStatus
  can_give_feedback?: boolean
  picked_up_at?: string | null
}

export function orderToMine(order: Order): MyOrder {
  return {
    id: order.id,
    number: order.pickup_number,
    store: order.store_name,
    status: order.status,
    can_give_feedback: order.can_give_feedback,
    picked_up_at: order.picked_up_at,
  }
}

function parseIso(iso: string): number {
  const hasZone = /[zZ]|[+-]\d\d:\d\d$/.test(iso)
  return new Date(hasZone ? iso : `${iso}Z`).getTime()
}

// 已取餐且（已回報 / 已跳過，或超過寬限期）→ 放到「歷史訂單」
export function isFinishedOrder(order: MyOrder, now = Date.now()): boolean {
  if (order.status !== 'picked_up') return false
  if (order.can_give_feedback === false) return true
  if (order.picked_up_at) {
    const t = parseIso(order.picked_up_at)
    if (!Number.isNaN(t) && now - t >= FEEDBACK_GRACE_MS) return true
  }
  return false
}

function loadMyOrders(): MyOrder[] {
  try {
    const list = JSON.parse(localStorage.getItem(MY_ORDERS_KEY) ?? '[]') as MyOrder[]
    return Array.isArray(list) ? list.filter((o) => typeof o?.id === 'number') : []
  } catch {
    return []
  }
}

export default function App() {
  const { t } = useI18n()
  const [view, setView] = useState<View>({ name: 'stores' })
  // TODO（之後的階段）：改成學校 Google 帳號登入，現在先讓學生自己輸入姓名和手機
  const [name, setName] = useState(() => localStorage.getItem(NAME_KEY) ?? '')
  const [phone, setPhone] = useState(() => localStorage.getItem(PHONE_KEY) ?? '')
  // 把下過的訂單編號存在瀏覽器（localStorage），重新整理頁面也不會忘記；有手機時也會從後端再抓一次
  const [myOrders, setMyOrders] = useState<MyOrder[]>(loadMyOrders)
  const myOrdersRef = useRef(myOrders)
  myOrdersRef.current = myOrders

  useEffect(() => localStorage.setItem(NAME_KEY, name), [name])
  useEffect(() => localStorage.setItem(PHONE_KEY, phone), [phone])
  useEffect(() => localStorage.setItem(MY_ORDERS_KEY, JSON.stringify(myOrders)), [myOrders])
  useEffect(() => {
    // 用手機號碼向後端查「我的訂單」，這樣換裝置只要記得手機就能找回；沒有手機時改查本機記住的訂單 id
    // 每 5 秒更新狀態，取餐並回報（或超過寬限期）後就會從進行中列表消失
    let cancelled = false
    const refresh = async () => {
      const normalized = normalizePhone(phone)
      try {
        if (normalized) {
          const orders = await getMyOrders(normalized)
          if (!cancelled) setMyOrders(orders.map(orderToMine))
          return
        }
        const ids = myOrdersRef.current.map((o) => o.id)
        if (ids.length === 0) return
        const results = await Promise.allSettled(ids.map((id) => getOrder(id)))
        if (cancelled) return
        const fresh = new Map<number, MyOrder>()
        for (const result of results) {
          if (result.status === 'fulfilled') fresh.set(result.value.id, orderToMine(result.value))
        }
        if (fresh.size === 0) return
        setMyOrders((prev) => prev.map((o) => fresh.get(o.id) ?? o))
      } catch {
        // 暫時連不到後端就先用本機記住的列表
      }
    }
    refresh()
    const timer = setInterval(refresh, 5_000)
    return () => {
      cancelled = true
      clearInterval(timer)
    }
  }, [phone])
  useEffect(() => {
    if (view.name !== 'order') document.title = t('appTitle')
  }, [view.name, t])

  return (
    <div className="app">
      <header className="topbar">
        <button className="brand" onClick={() => setView({ name: 'stores' })}>
          🍱 Queueless
        </button>
        <button className="points-btn" onClick={() => setView({ name: 'points' })}>
          {t('myPoints')}
        </button>
        <Settings />
      </header>

      <ReadyToast phone={phone} myOrders={myOrders} onOpenOrder={(orderId) => setView({ name: 'order', orderId })} />

      <main>
        {view.name === 'stores' && (
          <StoreList
            myOrders={myOrders}
            onSelectStore={(storeId) => setView({ name: 'store', storeId })}
            onSelectOrder={(orderId) => setView({ name: 'order', orderId })}
          />
        )}
        {view.name === 'store' && (
          <StoreDetailPage
            storeId={view.storeId}
            name={name}
            phone={phone}
            onNameChange={setName}
            onPhoneChange={setPhone}
            onBack={() => setView({ name: 'stores' })}
            onOrdered={(order) => {
              const mine = orderToMine(order)
              setMyOrders((prev) => [mine, ...prev.filter((o) => o.id !== order.id)].slice(0, 20))
              setView({ name: 'order', orderId: order.id })
            }}
          />
        )}
        {view.name === 'order' && (
          <OrderStatusPage
            orderId={view.orderId}
            onBack={() => setView({ name: 'stores' })}
            onOrderChange={(order) => {
              const mine = orderToMine(order)
              setMyOrders((prev) => [mine, ...prev.filter((o) => o.id !== order.id)].slice(0, 20))
            }}
          />
        )}
        {view.name === 'points' && (
          <PointsPage
            name={name}
            phone={phone}
            onNameChange={setName}
            onPhoneChange={setPhone}
            onBack={() => setView({ name: 'stores' })}
          />
        )}
      </main>
    </div>
  )
}
