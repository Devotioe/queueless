import { useEffect, useState } from 'react'
import StoreList from './StoreList'
import StoreDetailPage from './StoreDetailPage'
import OrderStatusPage from './OrderStatusPage'
import PointsPage from './PointsPage'
import AccountPage from './AccountPage'
import LoginPage from './LoginPage'
import { useAuth } from './auth'
import OrdersPage from './OrdersPage'
import ReadyToast from './ReadyToast'
import ProfilePage from './ProfilePage'
import ForYouPage from './ForYouPage'
import OnboardingPage from './OnboardingPage'
import PhonePage from './PhonePage'
import PreferencesPage from './PreferencesPage'
import ActiveOrders from './ActiveOrders'
import TabBar from './TabBar'
import HomePage, { Top10Page } from './HomePage'
import { hrefs, navigate, tabOf, useRoute } from './route'
import { getMyOrders, normalizePhone, type Order, type OrderStatus } from './api'
import { useI18n } from './i18n'

// 畫面由網址 hash 決定（見 route.ts）：底部五個分頁 首頁 / 列表 / 地圖 / AI 推薦 / 我的，
// 加上店家頁、訂單頁，以及「我的」底下的帳號 / 點數 / 訂單。
// 為了保持簡單，沒有用 react-router。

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
  const route = useRoute()
  const tab = tabOf(route)
  // 學生帳號登入（手機 + 密碼）：姓名、手機都來自登入的帳號，手機也是訂單和點數的識別
  const { account } = useAuth()
  const needsPhone = account !== null && account.role === 'student' && !account.phone
  const name = account?.display_name ?? ''
  const phone = account?.phone ?? ''
  // 不從 localStorage 還原訂單列表：重跑 seed 後舊的訂單 id 可能變成別人的單。
  // 有手機就以後端為準；這一輪自己新點的單會先寫進 state。
  const [myOrders, setMyOrders] = useState<MyOrder[]>([])

  // 換帳號 / 登出：清掉這一輪記住的訂單，避免看到上一個人的單
  useEffect(() => setMyOrders([]), [phone])
  useEffect(() => localStorage.setItem(MY_ORDERS_KEY, JSON.stringify(myOrders)), [myOrders])
  useEffect(() => {
    // 用手機號碼向後端查「我的訂單」，這樣換裝置只要記得手機就能找回
    // 每 5 秒更新狀態，取餐並回報（或超過寬限期）後就會從進行中列表消失
    let cancelled = false
    const refresh = async () => {
      const normalized = normalizePhone(phone)
      try {
        if (normalized) {
          const orders = await getMyOrders(normalized)
          if (!cancelled) setMyOrders(orders.map(orderToMine))
        }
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
  // 用 Google 登入但還沒設手機：不管走到哪都先去設手機（訂單和點數靠手機）
  useEffect(() => {
    if (needsPhone && route.name !== 'phone') navigate(hrefs.phone(window.location.hash.replace(/^#/, '') || 'me'))
  }, [needsPhone, route.name])
  useEffect(() => {
    if (route.name !== 'order') document.title = t('appTitle')
  }, [route.name, t])

  const goTab = () => navigate(hrefs.tab(tab))
  const rememberOrder = (order: Order) => {
    const mine = orderToMine(order)
    setMyOrders((prev) => [mine, ...prev.filter((o) => o.id !== order.id)].slice(0, 20))
  }

  const activeOrders = myOrders.filter((o) => !isFinishedOrder(o))
  // 店家菜單 / 結帳頁不顯示底部分頁列，畫面比較乾淨
  const showTabBar = route.name !== 'store' && route.name !== 'login' && route.name !== 'onboarding' && route.name !== 'phone'
  const openOrder = (orderId: number) => navigate(hrefs.order(orderId, tab))
  const showActive = route.name === 'tab' && route.tab !== 'me'

  return (
    <div className={`app${showTabBar ? ' has-tabbar' : ''}`}>
      <header className="topbar">
        <button className="brand" onClick={() => navigate(hrefs.tab('home'))}>
          🍱 Queueless
        </button>
      </header>

      <ReadyToast phone={phone} myOrders={myOrders} onOpenOrder={openOrder} />

      <main>
        {showActive && <ActiveOrders myOrders={myOrders} onSelectOrder={openOrder} />}
        {route.name === 'tab' && route.tab === 'home' && <HomePage />}
        {route.name === 'top10' && <Top10Page kind={route.kind} />}
        {route.name === 'tab' && (route.tab === 'list' || route.tab === 'map') && (
          <StoreList view={route.tab} onSelectStore={(storeId) => navigate(hrefs.store(storeId, route.tab))} />
        )}
        {route.name === 'tab' && route.tab === 'foryou' && (
          <ForYouPage phone={phone} onSelectStore={(storeId) => navigate(hrefs.store(storeId, 'foryou'))} />
        )}
        {route.name === 'tab' && route.tab === 'me' && <ProfilePage name={name} phone={phone} activeOrderCount={activeOrders.length} />}
        {route.name === 'store' && (
          <StoreDetailPage
            storeId={route.storeId}
            onBack={goTab}
            onOrdered={(order) => {
              rememberOrder(order)
              navigate(hrefs.order(order.id, route.from))
            }}
          />
        )}
        {route.name === 'order' && (
          <OrderStatusPage
            orderId={route.orderId}
            onBack={() => navigate(route.from === 'orders' ? hrefs.orders : hrefs.tab(route.from))}
            onOrderChange={rememberOrder}
          />
        )}
        {route.name === 'account' && (
          <AccountPage
            onBack={goTab}
            onLoggedOut={() => {
              setMyOrders([])
              navigate(hrefs.tab('me'))
            }}
          />
        )}
        {route.name === 'onboarding' && <OnboardingPage next={route.next} />}
        {route.name === 'phone' && <PhonePage next={route.next} />}
        {route.name === 'preferences' && <PreferencesPage onBack={goTab} />}
        {route.name === 'login' && <LoginPage key={route.mode} mode={route.mode} next={route.next} />}
        {route.name === 'points' && <PointsPage phone={phone} onGoAccount={() => navigate(hrefs.login('me/points'))} onBack={goTab} />}
        {route.name === 'orders' && (
          <OrdersPage
            phone={phone}
            myOrders={myOrders}
            onSelectOrder={(orderId) => navigate(hrefs.order(orderId, 'orders'))}
            onGoAccount={() => navigate(hrefs.login('me/orders'))}
            onBack={goTab}
          />
        )}
      </main>

      {showTabBar && <TabBar active={tab} activeOrderCount={activeOrders.length} />}
    </div>
  )
}
