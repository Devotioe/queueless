import { useEffect, useState } from 'react'
import { createOrder, getMenu, type MenuItem, type Order, type Store } from './api'
import { useI18n } from './i18n'

interface Props {
  store: Store
  studentId: string
  onStudentIdChange: (id: string) => void
  onOrdered: (order: Order) => void
}

const POINTS_PER_ORDER = 5 // 跟後端 config.POINTS_PER_ORDER 一樣，只是顯示用

// 線上點餐：選餐點 → 輸入學號 → 送出，後端會給一個取餐號碼（跟現場櫃台同一組號碼）
export default function OrderSection({ store, studentId, onStudentIdChange, onOrdered }: Props) {
  const { t, tError } = useI18n()
  const [menu, setMenu] = useState<MenuItem[]>([])
  // 購物車：key 是餐點 id，value 是數量
  const [cart, setCart] = useState<Record<number, number>>({})
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  useEffect(() => {
    getMenu(store.id)
      .then(setMenu)
      .catch((e: Error) => setError(e.message))
  }, [store.id])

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
      setCart({})
      onOrdered(order)
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="card">
      <h3>{t('menuTitle')}</h3>
      {!store.is_open && <p className="muted">{t('closedNoOrder')}</p>}
      {menu.map((item) => (
        <div key={item.id} className="row menu-row">
          <div>
            <div>{item.name}</div>
            <div className="muted">${item.price}</div>
          </div>
          {item.is_available ? (
            <div className="qty">
              <button onClick={() => changeQty(item.id, -1)} disabled={!cart[item.id]} aria-label="-">
                −
              </button>
              <span>{cart[item.id] ?? 0}</span>
              <button onClick={() => changeQty(item.id, 1)} disabled={!store.is_open} aria-label="+">
                ＋
              </button>
            </div>
          ) : (
            <span className="badge closed">{t('soldOut')}</span>
          )}
        </div>
      ))}
      <label className="field">
        {t('studentId')}
        <input
          value={studentId}
          onChange={(e) => onStudentIdChange(e.target.value)}
          placeholder={t('studentIdPlaceholder')}
          maxLength={30}
        />
      </label>
      <p className="muted small">{t('studentIdHint', { n: POINTS_PER_ORDER })}</p>
      {error && <p className="error">{tError(error)}</p>}
      <button className="primary" disabled={!store.is_open || !hasItems || !studentId.trim() || submitting} onClick={submit}>
        {submitting ? t('submitting') : t('placeOrder', { n: total })}
      </button>
    </div>
  )
}
