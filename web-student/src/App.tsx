import { useEffect, useRef, useState } from 'react'
import StoreList from './StoreList'
import StoreDetailPage from './StoreDetailPage'
import OrderStatusPage from './OrderStatusPage'
import PointsPage from './PointsPage'
import AccountPage from './AccountPage'
import OrdersPage from './OrdersPage'
import ReadyToast from './ReadyToast'
import Settings from './Settings'
import StudentMenu from './StudentMenu'
import { getMeOrders, getMyOrders, getOrder, normalizePhone, type Order, type OrderStatus } from './api'
import { AUTH_ENABLED, useUser } from './auth'
import { useI18n } from './i18n'

// 畫面：店家列表 → 店家詳細 → 訂單狀態；右上 ☰ 可開帳號 / 點數 / 我的訂單
// 為了保持簡單，沒有用 react-router，而是用一個 state 記住「現在在哪個畫面」
type View =
  | { name: 'stores' }
  | { name: 'store'; storeId: number }
  | { name: 'order'; orderId: number; back?: 'stores' | 'orders' }
  | { name: 'points' }
  | { name: 'account' }
  | { name: 'orders' }

const NAME_KEY = 'queueless.customerName'
const PHONE_KEY = 'queueless.phone'
const MY_ORDERS_KEY = 'queueless.myOrders.v3'
// 取餐後若一直不回報、也不按「不回報」，過了這段時間就從「進行中」移到點餐紀錄
export const FEEDBACK_GRACE_MS = 30 * 60 * 1000

// 記住「我的訂單」：訂單 id（查詢用）+ 取餐號碼 + 店名（顯示用）；狀態用來決定要不要移到點餐紀錄
export interface MyOrder {
  id: number
  number: number
  store: string
  status?: OrderStatus
  can_give_feedback?: boolean
  picked_up_at?: string | null
  created_at?: string
  total_price?: number
}

export function orderToMine(order: Order): MyOrder {
  return {
    id: order.id,
    number: order.pickup_number,
    store: order.store_name,
    status: order.status,
    can_give_feedback: order.can_give_feedback,
    picked_up_at: order.picked_up_at,
    created_at: order.created_at,
    total_price: order.total_price,
  }
}

function parseIso(iso: string): number {
  const hasZone = /[zZ]|[+-]\d\d:\d\d$/.test(iso)
  return new Date(hasZone ? iso : `${iso}Z`).getTime()
}

// 已取餐且（已回報 / 已跳過，或超過寬限期）→ 放到「點餐紀錄」
export function isFinishedOrder(order: MyOrder, now = Date.now()): boolean {
  if (order.status !== 'picked_up') return false
  if (order.can_give_feedback === false) return true
  if (order.picked_up_at) {
    const t = parseIso(order.picked_up_at)
    if (!Number.isNaN(t) && now - t >= FEEDBACK_GRACE_MS) return true
  }
  return false
}

export default function App() {
  const { t } = useI18n()
  const [view, setView] = useState<View>({ name: 'stores' })
  // 沒啟用登入時學生自己輸入姓名和手機；啟用登入時用政大 Google 帳號（見 auth.ts）
  const user = useUser()
  const userEmail = user?.email
  const [name, setName] = useState(() => localStorage.getItem(NAME_KEY) ?? '')
  const [phone, setPhone] = useState(() => localStorage.getItem(PHONE_KEY) ?? '')
  // 不從 localStorage 還原訂單列表：重跑 seed 後舊的訂單 id 可能變成別人的單。
  // 有手機就以後端為準；這一輪自己新點的單會先寫進 state。
  const [myOrders, setMyOrders] = useState<MyOrder[]>([])
  const myOrdersRef = useRef(myOrders)
  myOrdersRef.current = myOrders

  useEffect(() => localStorage.setItem(NAME_KEY, name), [name])
  useEffect(() => localStorage.setItem(PHONE_KEY, phone), [phone])
  useEffect(() => localStorage.setItem(MY_ORDERS_KEY, JSON.stringify(myOrders)), [myOrders])
  useEffect(() => {
    // 向後端查「我的訂單」（啟用登入時用政大帳號，否則用手機號碼），這樣換裝置也能找回
    // 每 5 秒更新狀態，取餐並回報（或超過寬限期）後就會從進行中列表消失
    let cancelled = false
    const refresh = async () => {
      const normalized = normalizePhone(phone)
      try {
        if (AUTH_ENABLED) {
          // 沒登入（或登出）就清掉，同一台裝置換人用時才不會看到上一個人的訂單
          const orders = userEmail ? await getMeOrders() : []
          if (!cancelled) setMyOrders(orders.map(orderToMine))
          return
        }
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
  }, [phone, userEmail])
  useEffect(() => {
    if (view.name !== 'order') document.title = t('appTitle')
  }, [view.name, t])

  const goStores = () => setView({ name: 'stores' })
  const rememberOrder = (order: Order) => {
    const mine = orderToMine(order)
    setMyOrders((prev) => [mine, ...prev.filter((o) => o.id !== order.id)].slice(0, 20))
  }

  return (
    <div className="app">
      <header className="topbar">
        <button className="brand" onClick={goStores}>
          🍱 Queueless
        </button>
        <StudentMenu
          onAccount={() => setView({ name: 'account' })}
          onPoints={() => setView({ name: 'points' })}
          onOrders={() => setView({ name: 'orders' })}
        />
        <Settings />
      </header>

      <ReadyToast
        phone={AUTH_ENABLED ? '' : phone}
        myOrders={myOrders}
        onOpenOrder={(orderId) => setView({ name: 'order', orderId, back: 'stores' })}
      />

      <main>
        {view.name === 'stores' && (
          <StoreList
            myOrders={myOrders}
            onSelectStore={(storeId) => setView({ name: 'store', storeId })}
            onSelectOrder={(orderId) => setView({ name: 'order', orderId, back: 'stores' })}
          />
        )}
        {view.name === 'store' && (
          <StoreDetailPage
            storeId={view.storeId}
            name={name}
            phone={phone}
            onNameChange={setName}
            onPhoneChange={setPhone}
            onBack={goStores}
            onOrdered={(order) => {
              rememberOrder(order)
              setView({ name: 'order', orderId: order.id, back: 'stores' })
            }}
          />
        )}
        {view.name === 'order' && (
          <OrderStatusPage
            orderId={view.orderId}
            onBack={() => setView(view.back === 'orders' ? { name: 'orders' } : { name: 'stores' })}
            onOrderChange={rememberOrder}
          />
        )}
        {view.name === 'account' && (
          <AccountPage
            name={name}
            phone={phone}
            onNameChange={setName}
            onPhoneChange={setPhone}
            onClear={() => {
              setName('')
              setPhone('')
              setMyOrders([])
            }}
            onBack={goStores}
          />
        )}
        {view.name === 'points' && <PointsPage phone={phone} onGoAccount={() => setView({ name: 'account' })} onBack={goStores} />}
        {view.name === 'orders' && (
          <OrdersPage
            phone={phone}
            myOrders={myOrders}
            onSelectOrder={(orderId) => setView({ name: 'order', orderId, back: 'orders' })}
            onGoAccount={() => setView({ name: 'account' })}
            onBack={goStores}
          />
        )}
      </main>
    </div>
  )
}
