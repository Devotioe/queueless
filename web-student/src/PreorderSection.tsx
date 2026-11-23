import { useEffect, useState } from 'react'
import { createOrder, getMenu, type MenuItem, type Store } from './api'

interface Props {
  store: Store
  studentId: string
  onStudentIdChange: (id: string) => void
  onOrdered: (orderId: number) => void
}

// 預購是次要功能：預設收起來，按「展開」才顯示菜單
export default function PreorderSection({ store, studentId, onStudentIdChange, onOrdered }: Props) {
  const [expanded, setExpanded] = useState(false)
  const [menu, setMenu] = useState<MenuItem[]>([])
  // 購物車：key 是餐點 id，value 是數量
  const [cart, setCart] = useState<Record<number, number>>({})
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  useEffect(() => {
    if (!expanded) return
    getMenu(store.id)
      .then(setMenu)
      .catch((e: Error) => setError(e.message))
  }, [expanded, store.id])

  const changeQty = (id: number, delta: number) =>
    setCart((prev) => {
      const qty = Math.max(0, Math.min(20, (prev[id] ?? 0) + delta))
      const next = { ...prev, [id]: qty }
      if (qty === 0) delete next[id]
      return next
    })

  const total = menu.reduce((sum, item) => sum + item.price * (cart[item.id] ?? 0), 0)
  const hasItems = Object.keys(cart).length > 0

  const submit = async () => {
    setError('')
    setSubmitting(true)
    try {
      const order = await createOrder({
        store_id: store.id,
        student_id: studentId.trim(),
        items: Object.entries(cart).map(([id, quantity]) => ({ menu_item_id: Number(id), quantity })),
      })
      onOrdered(order.id)
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="card">
      <button className="row toggle" onClick={() => setExpanded(!expanded)}>
        <h3>🧾 菜單 / 預先點餐</h3>
        <span>{expanded ? '收起 ▲' : '展開 ▼'}</span>
      </button>

      {expanded && (
        <>
          {!store.is_open && <p className="muted">店家休息中，暫時不能預購</p>}
          {menu.map((item) => (
            <div key={item.id} className="row menu-row">
              <div>
                <div>{item.name}</div>
                <div className="muted">${item.price}</div>
              </div>
              {item.is_available ? (
                <div className="qty">
                  <button onClick={() => changeQty(item.id, -1)} disabled={!cart[item.id]}>
                    −
                  </button>
                  <span>{cart[item.id] ?? 0}</span>
                  <button onClick={() => changeQty(item.id, 1)} disabled={!store.is_open}>
                    ＋
                  </button>
                </div>
              ) : (
                <span className="badge closed">賣完了</span>
              )}
            </div>
          ))}
          <label className="field">
            取餐學號
            <input value={studentId} onChange={(e) => onStudentIdChange(e.target.value)} placeholder="例如 114ZU1017" maxLength={30} />
          </label>
          {error && <p className="error">{error}</p>}
          <button className="primary" disabled={!store.is_open || !hasItems || !studentId.trim() || submitting} onClick={submit}>
            {submitting ? '送出中…' : `送出預購　$${total}`}
          </button>
        </>
      )}
    </div>
  )
}
