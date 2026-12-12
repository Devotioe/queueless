import { useEffect, useState } from 'react'
import { createCounterOrder, formatNumber, getMenu, normalizePhone, type MenuItem, type Order, type StoreAdmin } from './api'
import { useI18n } from './i18n'

interface Props {
  store: StoreAdmin
  onOrdered: () => void
}

// 櫃台點餐：點菜單按鈕加入 → 建立訂單 → 大大地顯示取餐號碼，告訴現場客人
export default function CounterPage({ store, onOrdered }: Props) {
  const { t, tError } = useI18n()
  const [menu, setMenu] = useState<MenuItem[]>([])
  const [cart, setCart] = useState<Record<number, number>>({})
  const [name, setName] = useState('')
  const [phone, setPhone] = useState('')
  const [created, setCreated] = useState<Order | null>(null)
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  useEffect(() => {
    getMenu(store.id)
      .then(setMenu)
      .catch((e: Error) => setError(e.message))
  }, [store.id])

  const add = (id: number, delta: number) =>
    setCart((prev) => {
      const qty = Math.max(0, Math.min(20, (prev[id] ?? 0) + delta))
      const next = { ...prev, [id]: qty }
      if (qty === 0) delete next[id]
      return next
    })

  const lines = menu.filter((m) => cart[m.id])
  const total = lines.reduce((sum, m) => sum + m.price * cart[m.id], 0)

  const submit = async () => {
    setError('')
    setSubmitting(true)
    try {
      const order = await createCounterOrder(store.id, {
        name: name.trim() || undefined,
        phone: phone.trim() || undefined,
        items: lines.map((m) => ({ menu_item_id: m.id, quantity: cart[m.id] })),
      })
      setCreated(order)
      setCart({})
      setName('')
      setPhone('')
      onOrdered()
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setSubmitting(false)
    }
  }

  if (created) {
    return (
      <section>
        <div className="number-modal">
          <div className="muted">{t('numberForCustomer')}</div>
          <div className="big-number">{formatNumber(created.pickup_number)}</div>
          <div className="number-meta">{t('aheadEta', { n: created.orders_ahead, m: created.estimated_wait_minutes })}</div>
          <ul className="number-items">
            {created.items.map((i) => (
              <li key={i.menu_item_id}>
                {i.name} × {i.quantity}
              </li>
            ))}
          </ul>
          <button className="primary" onClick={() => setCreated(null)} autoFocus>
            {t('nextCustomer')}
          </button>
        </div>
      </section>
    )
  }

  return (
    <section className="counter">
      <div>
        <h3 className="section-title">{t('counterTitle')}</h3>
        <p className="muted">{t('counterHint')}</p>
        {!store.is_open && <p className="error">{t('closedNoOrder')}</p>}
        {store.is_open && !store.open_now && <p className="muted">{t('closedByHoursCounter')}</p>}
        <div className="menu-grid">
          {menu.map((item) => (
            <button
              key={item.id}
              className="menu-btn"
              disabled={!item.is_available || !store.is_open}
              onClick={() => add(item.id, 1)}
            >
              <span className="menu-name">{item.name}</span>
              <span className="muted">{item.is_available ? `$${item.price}` : t('soldOut')}</span>
              {cart[item.id] ? <span className="menu-qty">{cart[item.id]}</span> : null}
            </button>
          ))}
        </div>
      </div>
      <div className="cart">
        {lines.length === 0 && <p className="muted">{t('cartEmpty')}</p>}
        {lines.map((m) => (
          <div key={m.id} className="row cart-row">
            <span>{m.name}</span>
            <span className="qty">
              <button className="preset" onClick={() => add(m.id, -1)} aria-label="-">
                −
              </button>
              <strong>{cart[m.id]}</strong>
              <button className="preset" onClick={() => add(m.id, 1)} aria-label="+">
                ＋
              </button>
            </span>
          </div>
        ))}
        <label className="field">
          {t('nameOptional')}
          <input value={name} onChange={(e) => setName(e.target.value)} placeholder={t('namePlaceholder')} maxLength={30} />
        </label>
        <label className="field">
          {t('phoneOptional')}
          <input
            value={phone}
            onChange={(e) => setPhone(e.target.value)}
            placeholder={t('phonePlaceholder')}
            inputMode="tel"
            autoComplete="tel"
            maxLength={20}
          />
        </label>
        {phone.trim() && !normalizePhone(phone) && <p className="error">{t('phoneInvalid')}</p>}
        {error && <p className="error">{tError(error)}</p>}
        <div className="row">
          <button className="preset" onClick={() => setCart({})} disabled={lines.length === 0}>
            {t('clear')}
          </button>
          <button
            className="primary"
            disabled={lines.length === 0 || submitting || !store.is_open || Boolean(phone.trim() && !normalizePhone(phone))}
            onClick={submit}
          >
            {submitting ? t('submitting') : t('createOrder', { n: total })}
          </button>
        </div>
      </div>
    </section>
  )
}
