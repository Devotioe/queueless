import { useEffect, useState } from 'react'
import StoreList from './StoreList'
import StoreDetailPage from './StoreDetailPage'
import OrderStatusPage from './OrderStatusPage'
import PointsPage from './PointsPage'

// 畫面：店家列表 → 店家詳細（回報排隊 / 預購）→ 訂單狀態；另有「我的點數」
// 為了保持簡單，沒有用 react-router，而是用一個 state 記住「現在在哪個畫面」
type View =
  | { name: 'stores' }
  | { name: 'store'; storeId: number }
  | { name: 'order'; orderId: number }
  | { name: 'points' }

const STUDENT_ID_KEY = 'queueless.studentId'
const MY_ORDERS_KEY = 'queueless.myOrders'

function loadMyOrders(): number[] {
  try {
    return JSON.parse(localStorage.getItem(MY_ORDERS_KEY) ?? '[]') as number[]
  } catch {
    return []
  }
}

export default function App() {
  const [view, setView] = useState<View>({ name: 'stores' })
  // TODO（之後的階段）：改成學校 Google 帳號登入，現在先讓學生自己輸入學號
  const [studentId, setStudentId] = useState(() => localStorage.getItem(STUDENT_ID_KEY) ?? '')
  // 把下過的訂單編號存在瀏覽器（localStorage），重新整理頁面也不會忘記
  const [myOrders, setMyOrders] = useState<number[]>(loadMyOrders)

  useEffect(() => localStorage.setItem(STUDENT_ID_KEY, studentId), [studentId])
  useEffect(() => localStorage.setItem(MY_ORDERS_KEY, JSON.stringify(myOrders)), [myOrders])

  return (
    <div className="app">
      <header className="topbar">
        <button className="brand" onClick={() => setView({ name: 'stores' })}>
          🍱 Queueless
        </button>
        <button className="points-btn" onClick={() => setView({ name: 'points' })}>
          ⭐ 我的點數
        </button>
      </header>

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
            studentId={studentId}
            onStudentIdChange={setStudentId}
            onBack={() => setView({ name: 'stores' })}
            onOrdered={(orderId) => {
              setMyOrders((prev) => [orderId, ...prev.filter((id) => id !== orderId)].slice(0, 10))
              setView({ name: 'order', orderId })
            }}
          />
        )}
        {view.name === 'order' && (
          <OrderStatusPage orderId={view.orderId} onBack={() => setView({ name: 'stores' })} />
        )}
        {view.name === 'points' && (
          <PointsPage studentId={studentId} onStudentIdChange={setStudentId} onBack={() => setView({ name: 'stores' })} />
        )}
      </main>
    </div>
  )
}
