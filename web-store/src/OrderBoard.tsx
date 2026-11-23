import { useCallback, useEffect, useState } from 'react'
import CrowdControl from './CrowdControl'
import {
  formatTime,
  getStoreOrders,
  NEXT_STATUS,
  setStoreOpen,
  STATUS_LABEL,
  updateOrderStatus,
  type Order,
  type OrderStatus,
  type Store,
} from './api'

interface Props {
  store: Store
  onStoreChange: (store: Store) => void
}

// 看板的三個欄位（已取餐的訂單不顯示）
const COLUMNS: OrderStatus[] = ['pending', 'preparing', 'ready']

// 按鈕上的文字：按下去會把訂單推到下一個狀態
const ACTION_LABEL: Partial<Record<OrderStatus, string>> = {
  pending: '開始製作',
  preparing: '做好了',
  ready: '已取餐',
}

export default function OrderBoard({ store, onStoreChange }: Props) {
  const [orders, setOrders] = useState<Order[]>([])
  const [error, setError] = useState('')

  const load = useCallback(
    () =>
      getStoreOrders(store.id)
        .then((data) => {
          setOrders(data)
          setError('')
        })
        .catch((e: Error) => setError(e.message)),
    [store.id],
  )

  useEffect(() => {
    // 每 5 秒抓一次新訂單（polling）
    load()
    const timer = setInterval(load, 5_000)
    return () => clearInterval(timer)
  }, [load])

  const advance = async (order: Order) => {
    const next = NEXT_STATUS[order.status]
    if (!next) return
    try {
      await updateOrderStatus(store.id, order.id, next)
      await load()
    } catch (e) {
      setError((e as Error).message)
    }
  }

  const toggleOpen = async () => {
    try {
      onStoreChange(await setStoreOpen(store.id, !store.is_open))
    } catch (e) {
      setError((e as Error).message)
    }
  }

  return (
    <section>
      <div className="toolbar">
        <div>
          <h2>{store.name}</h2>
          <span className="muted">📍 {store.building}</span>
        </div>
        <button className={store.is_open ? 'open-btn is-open' : 'open-btn'} onClick={toggleOpen}>
          {store.is_open ? '🟢 接單中（點擊暫停）' : '⏸ 暫停接單（點擊開始）'}
        </button>
      </div>
      {error && <p className="error">{error}</p>}

      <CrowdControl store={store} onStoreChange={onStoreChange} />

      <h3 className="section-title">預購訂單</h3>
      <div className="board">
        {COLUMNS.map((status) => {
          const list = orders.filter((o) => o.status === status)
          return (
            <div key={status} className={`column col-${status}`}>
              <h3>
                {STATUS_LABEL[status]} <span className="count">{list.length}</span>
              </h3>
              {list.length === 0 && <p className="muted">沒有訂單</p>}
              {list.map((order) => (
                <div key={order.id} className="order-card">
                  <div className="row">
                    <strong>#{order.id} {order.student_id}</strong>
                    <span className="muted">{formatTime(order.created_at)}</span>
                  </div>
                  <ul>
                    {order.items.map((item) => (
                      <li key={item.menu_item_id}>
                        {item.name} × {item.quantity}
                      </li>
                    ))}
                  </ul>
                  <div className="row">
                    <span className="muted">${order.total_price}</span>
                    <button className="action" onClick={() => advance(order)}>
                      {ACTION_LABEL[order.status]} →
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )
        })}
      </div>
      <p className="muted small">每 5 秒自動更新</p>
    </section>
  )
}
