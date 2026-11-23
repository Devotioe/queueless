import { useEffect, useState } from 'react'
import { formatTime, getOrder, STATUS_LABEL, type Order, type OrderStatus } from './api'

interface Props {
  orderId: number
  onBack: () => void
}

const STEPS: OrderStatus[] = ['pending', 'preparing', 'ready', 'picked_up']

export default function OrderStatusPage({ orderId, onBack }: Props) {
  const [order, setOrder] = useState<Order | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    // 「輪詢（polling）」：每 5 秒問一次後端「我的餐好了沒？」
    // 進階一點可以改用 WebSocket 讓後端主動通知，但輪詢最簡單。
    const load = () =>
      getOrder(orderId)
        .then((data) => {
          setOrder(data)
          setError('')
        })
        .catch((e: Error) => setError(e.message))
    load()
    const timer = setInterval(load, 5_000)
    return () => clearInterval(timer)
  }, [orderId])

  // 餐點做好時，把分頁標題改掉，切到別的分頁也看得到
  useEffect(() => {
    document.title = order?.status === 'ready' ? '🔔 可以取餐了！' : 'Queueless 學生點餐'
  }, [order?.status])

  return (
    <section>
      <button className="link" onClick={onBack}>
        ← 回店家列表
      </button>
      <h2>訂單 #{orderId}</h2>
      {error && <p className="error">{error}</p>}
      {order && (
        <>
          {order.status === 'ready' && <div className="ready-banner">🔔 餐點好了！請到 {order.store_name} 取餐</div>}

          <ol className="steps">
            {STEPS.map((step) => (
              <li key={step} className={STEPS.indexOf(step) <= STEPS.indexOf(order.status) ? 'done' : ''}>
                {STATUS_LABEL[step]}
              </li>
            ))}
          </ol>

          {(order.status === 'pending' || order.status === 'preparing') && (
            <p>
              前面還有 <strong>{order.orders_ahead}</strong> 單，預估再等 <strong>{order.estimated_wait_minutes}</strong> 分鐘
            </p>
          )}

          <div className="card">
            <div className="row">
              <strong>{order.store_name}</strong>
              <span className="muted">{formatTime(order.created_at)} 下單</span>
            </div>
            <div className="muted">取餐學號：{order.student_id}</div>
            <ul className="items">
              {order.items.map((item) => (
                <li key={item.menu_item_id} className="row">
                  <span>
                    {item.name} × {item.quantity}
                  </span>
                  <span>${item.unit_price * item.quantity}</span>
                </li>
              ))}
            </ul>
            <div className="row">
              <strong>合計</strong>
              <strong>${order.total_price}</strong>
            </div>
          </div>
          <p className="muted small">此頁每 5 秒自動更新</p>
        </>
      )}
    </section>
  )
}
