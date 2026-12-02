import { useCallback, useEffect, useState } from 'react'
import {
  formatNumber,
  formatTime,
  getStoreOrders,
  NEXT_STATUS,
  updateOrderStatus,
  type Order,
  type OrderStatus,
  type StoreAdmin,
} from './api'
import { useI18n } from './i18n'

interface Props {
  store: StoreAdmin
  onChanged: () => void
}

// 看板的三個欄位（已取餐的訂單不顯示）。線上和櫃台的訂單混在同一個佇列，先下單的在上面。
const COLUMNS: OrderStatus[] = ['pending', 'preparing', 'ready']

export default function OrderBoard({ store, onChanged }: Props) {
  const { t, tError, lang } = useI18n()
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
      onChanged()
    } catch (e) {
      setError((e as Error).message)
      load()
    }
  }

  return (
    <section>
      <h3 className="section-title">{t('boardTitle')}</h3>
      {error && <p className="error">{tError(error)}</p>}
      <div className="board">
        {COLUMNS.map((status) => {
          const list = orders.filter((o) => o.status === status)
          return (
            <div key={status} className={`column col-${status}`}>
              <h3>
                {t(`status.${status}`)} <span className="count">{list.length}</span>
              </h3>
              {list.length === 0 && <p className="muted">{t('noOrders')}</p>}
              {list.map((order) => (
                <div key={order.id} className="order-card">
                  <div className="row">
                    <span className="order-number">{formatNumber(order.pickup_number)}</span>
                    <span className={`source source-${order.source}`}>{t(`source.${order.source}`)}</span>
                  </div>
                  <div className="row muted">
                    <span className="customer">
                      {order.customer_name || order.phone_masked
                        ? [order.customer_name, order.phone_masked].filter(Boolean).join('　')
                        : '—'}
                    </span>
                    <span>{formatTime(order.created_at, lang)}</span>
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
                    <button className={`action action-${order.status}`} onClick={() => advance(order)}>
                      {t(`action.${order.status as 'pending' | 'preparing' | 'ready'}`)} →
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )
        })}
      </div>
      <p className="muted small">{t('autoRefresh')}</p>
    </section>
  )
}
