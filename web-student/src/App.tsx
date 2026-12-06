import { useEffect, useState } from 'react'
import StoreList from './StoreList'
import StoreDetailPage from './StoreDetailPage'
import OrderStatusPage from './OrderStatusPage'
import PointsPage from './PointsPage'
import ReadyToast from './ReadyToast'
import Settings from './Settings'
import { getMeOrders, getMyOrders, normalizePhone, type Order } from './api'
import { AUTH_ENABLED, useUser } from './auth'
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

// 記住「我的訂單」：訂單 id（查詢用）+ 取餐號碼 + 店名（顯示用）
export interface MyOrder {
  id: number
  number: number
  store: string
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
  // 沒啟用登入時學生自己輸入姓名和手機；啟用登入時用政大 Google 帳號（見 auth.ts）
  const user = useUser()
  const userEmail = user?.email
  const [name, setName] = useState(() => localStorage.getItem(NAME_KEY) ?? '')
  const [phone, setPhone] = useState(() => localStorage.getItem(PHONE_KEY) ?? '')
  // 把下過的訂單編號存在瀏覽器（localStorage），重新整理頁面也不會忘記；有手機時也會從後端再抓一次
  const [myOrders, setMyOrders] = useState<MyOrder[]>(loadMyOrders)

  useEffect(() => localStorage.setItem(NAME_KEY, name), [name])
  useEffect(() => localStorage.setItem(PHONE_KEY, phone), [phone])
  useEffect(() => localStorage.setItem(MY_ORDERS_KEY, JSON.stringify(myOrders)), [myOrders])
  useEffect(() => {
    // 向後端查「我的訂單」（登入的帳號或手機號碼），這樣換裝置也能找回
    const showMine = (orders: Order[]) =>
      setMyOrders(orders.map((o) => ({ id: o.id, number: o.pickup_number, store: o.store_name })).slice(0, 10))
    if (AUTH_ENABLED) {
      // 沒登入（或登出）就清掉，同一台裝置換人用時才不會看到上一個人的訂單
      if (userEmail) getMeOrders().then(showMine).catch(() => {})
      else setMyOrders([])
      return
    }
    const normalized = normalizePhone(phone)
    if (!normalized) return
    getMyOrders(normalized).then(showMine).catch(() => {})
  }, [phone, userEmail])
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

      <ReadyToast phone={AUTH_ENABLED ? '' : phone} myOrders={myOrders} onOpenOrder={(orderId) => setView({ name: 'order', orderId })} />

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
              const mine = { id: order.id, number: order.pickup_number, store: order.store_name }
              setMyOrders((prev) => [mine, ...prev.filter((o) => o.id !== order.id)].slice(0, 10))
              setView({ name: 'order', orderId: order.id })
            }}
          />
        )}
        {view.name === 'order' && <OrderStatusPage orderId={view.orderId} onBack={() => setView({ name: 'stores' })} />}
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
