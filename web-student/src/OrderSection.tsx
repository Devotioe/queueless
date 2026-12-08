import { useEffect, useState } from 'react'
import { createOrder, getMenu, normalizePhone, type MenuItem, type Order, type Store } from './api'
import { AUTH_ENABLED, signIn, useUser } from './auth'
import { useI18n } from './i18n'

interface Props {
  store: Store
  name: string
  phone: string
  onNameChange: (name: string) => void
  onPhoneChange: (phone: string) => void
  onOrdered: (order: Order) => void
}

const POINTS_PER_ORDER = 5 // 跟後端 config.POINTS_PER_ORDER 一樣，只是顯示用

// 線上點餐：選餐點 → 輸入姓名和手機（啟用登入時改成用政大 Google 帳號）→ 送出，
// 後端會給一個取餐號碼（跟現場櫃台同一組號碼）
export default function OrderSection({ store, name, phone, onNameChange, onPhoneChange, onOrdered }: Props) {
  const { t, tError } = useI18n()
  const user = useUser()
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
  const hasIdentity = AUTH_ENABLED ? user !== null : Boolean(name.trim() && normalizePhone(phone))

  const submit = async () => {
    setError('')
    setSubmitting(true)
    try {
      const items = Object.entries(cart).map(([id, quantity]) => ({ menu_item_id: Number(id), quantity }))
      // 啟用登入時後端用登入的帳號，不用送姓名和手機
      const order = await createOrder(
        AUTH_ENABLED ? { store_id: store.id, items } : { store_id: store.id, name: name.trim(), phone, items },
      )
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
      {AUTH_ENABLED ? (
        <p className="muted small">
          {user
            ? t('orderingAs', { name: user.name, email: user.email, n: POINTS_PER_ORDER })
            : t('signInToOrder', { n: POINTS_PER_ORDER })}
        </p>
      ) : (
        <>
          <div className="grid2">
            <label className="field">
              {t('name')}
              <input value={name} onChange={(e) => onNameChange(e.target.value)} placeholder={t('namePlaceholder')} maxLength={30} />
            </label>
            <label className="field">
              {t('phone')}
              <input
                value={phone}
                onChange={(e) => onPhoneChange(e.target.value)}
                placeholder={t('phonePlaceholder')}
                inputMode="tel"
                autoComplete="tel"
                maxLength={20}
              />
            </label>
          </div>
          {phone.trim() && !normalizePhone(phone) && <p className="error">{t('phoneInvalid')}</p>}
          <p className="muted small">{t('contactHint', { n: POINTS_PER_ORDER })}</p>
        </>
      )}
      {error && <p className="error">{tError(error)}</p>}
      {AUTH_ENABLED && !user ? (
        <button className="primary" onClick={() => signIn()}>
          {t('signIn')}
        </button>
      ) : (
        <button className="primary" disabled={!store.is_open || !hasItems || !hasIdentity || submitting} onClick={submit}>
          {submitting ? t('submitting') : t('placeOrder', { n: total })}
        </button>
      )}
    </div>
  )
}
