import { useEffect, useState } from 'react'
import { createOrder, formatPhone, getMenu, type MenuItem, type Order, type Store } from './api'
import { useAuth } from './auth'
import { hrefs, navigate } from './route'
import { closesAtText, minutesToClose, nextOpenText } from './hours'
import { useI18n } from './i18n'

interface Props {
  store: Store
  onOrdered: (order: Order) => void
}

const POINTS_PER_ORDER = 5 // 跟後端 config.POINTS_PER_ORDER 一樣，只是顯示用

// 線上點餐：選餐點 → 送出（要先登入，姓名和手機用帳號的），後端會給一個取餐號碼（跟現場櫃台同一組號碼）
export default function OrderSection({ store, onOrdered }: Props) {
  const { t, tError } = useI18n()
  const { account } = useAuth()
  const [menu, setMenu] = useState<MenuItem[]>([])
  // 購物車：key 是餐點 id，value 是數量
  // 存在 sessionStorage：中途跑去登入再回來，購物車還在
  const cartKey = `queueless.cart.${store.id}`
  const [cart, setCart] = useState<Record<number, number>>(() => {
    try {
      return JSON.parse(sessionStorage.getItem(cartKey) ?? '{}') as Record<number, number>
    } catch {
      return {}
    }
  })
  useEffect(() => sessionStorage.setItem(cartKey, JSON.stringify(cart)), [cartKey, cart])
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
  const closingIn = minutesToClose(store) // 營業中：離打烊幾分鐘（店家頁每 5 秒重抓，中途打烊會馬上變成休息中並鎖住下單；購物車留在 sessionStorage）

  const submit = async () => {
    setError('')
    setSubmitting(true)
    try {
      const order = await createOrder({
        store_id: store.id,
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
      {!store.open_now && (
        <p className="closed-notice">
          {store.closed_reason === 'paused'
            ? t('closedNoOrder')
            : t('closedNowOrder', { next: nextOpenText(store, t) ?? '' })}
          {hasItems && ` ${t('cartKept')}`}
        </p>
      )}
      {store.open_now && closingIn !== null && closingIn <= 30 && closesAtText(store) && (
        <p className="closing-notice">⏰ {t('closingSoonOrder', { time: closesAtText(store) ?? '', n: Math.max(closingIn, 0) })}</p>
      )}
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
              <button onClick={() => changeQty(item.id, 1)} disabled={!store.open_now} aria-label="+">
                ＋
              </button>
            </div>
          ) : (
            <span className="badge closed">{t('soldOut')}</span>
          )}
        </div>
      ))}
      {account ? (
        <p className="muted small order-as">
          {t('orderingAs', { name: account.display_name, phone: account.phone ? formatPhone(account.phone) : account.login })}
        </p>
      ) : (
        <div className="login-gate">
          <p className="muted small">{t('loginToOrder')}</p>
          <button type="button" className="secondary" onClick={() => navigate(hrefs.login(window.location.hash.replace(/^#/, '')))}>
            {t('loginOrRegister')}
          </button>
        </div>
      )}
      <p className="muted small">{t('contactHint', { n: POINTS_PER_ORDER })}</p>
      {error && <p className="error">{tError(error)}</p>}
      <button
        className="primary"
        disabled={!store.open_now || !hasItems || !account || submitting}
        onClick={submit}
      >
        {submitting ? t('submitting') : t('placeOrder', { n: total })}
      </button>
    </div>
  )
}
