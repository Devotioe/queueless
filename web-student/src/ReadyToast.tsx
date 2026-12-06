import { useEffect, useRef, useState } from 'react'
import { formatNumber, getMyOrders, getOrder, normalizePhone, type Order, type OrderStatus } from './api'
import { useI18n } from './i18n'

const SEEN_KEY = 'queueless.readyToast.v1'
const POLL_MS = 5_000
const DISMISS_MS = 6_000

interface TrackedOrder {
  id: number
}

interface Notice {
  orderId: number
  store: string
  number: number
}

interface Props {
  phone: string
  myOrders: TrackedOrder[]
  onOpenOrder: (orderId: number) => void
}

function loadSeen(): Set<number> {
  try {
    const raw = JSON.parse(localStorage.getItem(SEEN_KEY) ?? '[]') as unknown
    return new Set(Array.isArray(raw) ? raw.filter((id): id is number => typeof id === 'number') : [])
  } catch {
    return new Set()
  }
}

function saveSeen(seen: Set<number>) {
  // 只留最近 50 筆，避免 localStorage 一直變大
  localStorage.setItem(SEEN_KEY, JSON.stringify([...seen].slice(-50)))
}

export default function ReadyToast({ phone, myOrders, onOpenOrder }: Props) {
  const { t } = useI18n()
  const [notice, setNotice] = useState<Notice | null>(null)
  const [visible, setVisible] = useState(false)
  const seenRef = useRef<Set<number>>(loadSeen())
  const lastStatusRef = useRef<Map<number, OrderStatus>>(new Map())
  const myOrdersRef = useRef(myOrders)
  myOrdersRef.current = myOrders
  const phoneRef = useRef(phone)
  phoneRef.current = phone
  const orderIds = myOrders.map((o) => o.id).join(',')

  const show = (next: Notice) => {
    setNotice(next)
    setVisible(false)
    requestAnimationFrame(() => {
      requestAnimationFrame(() => setVisible(true))
    })
    try {
      navigator.vibrate?.([80, 40, 120])
    } catch {
      // 有些瀏覽器有 vibrate 但會丟例外，忽略即可
    }
  }

  const dismiss = () => setVisible(false)

  useEffect(() => {
    let cancelled = false

    const poll = async () => {
      const list = myOrdersRef.current
      const normalized = normalizePhone(phoneRef.current)
      if (!normalized && list.length === 0) return

      let orders: Order[]
      try {
        orders = normalized ? await getMyOrders(normalized) : await Promise.all(list.map((o) => getOrder(o.id)))
      } catch {
        return
      }
      if (cancelled) return

      const last = lastStatusRef.current
      const seen = seenRef.current
      let seenChanged = false
      let toShow: Notice | null = null

      for (const order of orders) {
        const prev = last.get(order.id)
        last.set(order.id, order.status)
        if (order.status !== 'ready' || seen.has(order.id)) continue
        // 第一次看到這張單已經是 ready（例如重新整理）→ 記住但不跳通知
        // 先前是已下單 / 製作中，這次變成可取餐 → 從頂部滑下來
        if (prev === 'pending' || prev === 'preparing') {
          toShow = { orderId: order.id, store: order.store_name, number: order.pickup_number }
        }
        seen.add(order.id)
        seenChanged = true
      }
      if (seenChanged) saveSeen(seen)
      if (toShow) show(toShow)
    }

    poll()
    const timer = window.setInterval(poll, POLL_MS)
    return () => {
      cancelled = true
      clearInterval(timer)
    }
  }, [phone, orderIds])

  useEffect(() => {
    if (!visible) return
    const timer = window.setTimeout(() => setVisible(false), DISMISS_MS)
    return () => clearTimeout(timer)
  }, [visible, notice?.orderId])

  if (!notice) return null

  return (
    <div
      className={`ready-toast ${visible ? 'is-in' : ''}`}
      role="status"
      aria-live="polite"
      onTransitionEnd={(e) => {
        if (e.propertyName === 'transform' && !visible) setNotice(null)
      }}
    >
      <button
        type="button"
        className="ready-toast-body"
        onClick={() => {
          dismiss()
          onOpenOrder(notice.orderId)
        }}
      >
        <div className="ready-toast-title">{t('readyToastTitle')}</div>
        <div className="ready-toast-detail">{t('readyToastBody', { store: notice.store, num: formatNumber(notice.number) })}</div>
      </button>
      <button type="button" className="ready-toast-close" aria-label={t('readyToastDismiss')} onClick={dismiss}>
        ×
      </button>
    </div>
  )
}
