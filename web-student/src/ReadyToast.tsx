import { useEffect, useRef, useState } from 'react'
import { formatNumber, getMyOrders, getOrder, normalizePhone, type Order, type OrderStatus } from './api'
import { useI18n } from './i18n'

const SEEN_KEY = 'queueless.orderToast.v2'
const POLL_MS = 5_000
const DISMISS_MS = 6_000

type Stage = 'preparing' | 'ready'

interface TrackedOrder {
  id: number
}

interface SeenStages {
  preparing: boolean
  ready: boolean
}

interface Notice {
  orderId: number
  store: string
  number: number
  stage: Stage
}

interface Props {
  phone: string
  myOrders: TrackedOrder[]
  onOpenOrder: (orderId: number) => void
}

function emptySeen(): SeenStages {
  return { preparing: false, ready: false }
}

function loadSeen(): Map<number, SeenStages> {
  try {
    const raw = JSON.parse(localStorage.getItem(SEEN_KEY) ?? '{}') as unknown
    const map = new Map<number, SeenStages>()
    if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return map
    for (const [key, value] of Object.entries(raw as Record<string, unknown>)) {
      const id = Number(key)
      if (!Number.isInteger(id) || !value || typeof value !== 'object') continue
      const v = value as { preparing?: unknown; ready?: unknown }
      map.set(id, { preparing: Boolean(v.preparing), ready: Boolean(v.ready) })
    }
    return map
  } catch {
    return new Map()
  }
}

function saveSeen(seen: Map<number, SeenStages>) {
  const obj: Record<string, SeenStages> = {}
  for (const [id, stages] of [...seen.entries()].slice(-50)) obj[String(id)] = stages
  localStorage.setItem(SEEN_KEY, JSON.stringify(obj))
}

function markSeen(seen: Map<number, SeenStages>, id: number, stage: Stage) {
  const cur = seen.get(id) ?? emptySeen()
  cur[stage] = true
  // 已跳過或已顯示「可取餐」就不必再補「製作中」
  if (stage === 'ready') cur.preparing = true
  seen.set(id, cur)
}

export default function ReadyToast({ phone, myOrders, onOpenOrder }: Props) {
  const { t } = useI18n()
  const [notice, setNotice] = useState<Notice | null>(null)
  const [visible, setVisible] = useState(false)
  const seenRef = useRef<Map<number, SeenStages>>(loadSeen())
  const lastStatusRef = useRef<Map<number, OrderStatus>>(new Map())
  const visibleRef = useRef(false)
  const myOrdersRef = useRef(myOrders)
  const phoneRef = useRef(phone)
  myOrdersRef.current = myOrders
  phoneRef.current = phone
  visibleRef.current = visible
  const orderIds = myOrders.map((o) => o.id).join(',')

  const show = (next: Notice) => {
    const alreadyOpen = visibleRef.current
    setNotice(next)
    if (alreadyOpen) {
      // 紅色直接取代還在畫面上的黃色，不必先滑上去
      setVisible(true)
    } else {
      setVisible(false)
      requestAnimationFrame(() => {
        requestAnimationFrame(() => setVisible(true))
      })
    }
    try {
      if (next.stage === 'ready') navigator.vibrate?.([80, 40, 120])
      else navigator.vibrate?.([40])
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
      let preparingNotice: Notice | null = null
      let readyNotice: Notice | null = null

      for (const order of orders) {
        const prev = last.get(order.id)
        last.set(order.id, order.status)
        const stages = seen.get(order.id) ?? emptySeen()
        const asNotice = (stage: Stage): Notice => ({
          orderId: order.id,
          store: order.store_name,
          number: order.pickup_number,
          stage,
        })

        if (order.status === 'preparing' && !stages.preparing) {
          // 第一次看到已是製作中（重新整理）→ 記住但不跳；從已下單轉來才跳黃通知
          if (prev === 'pending') preparingNotice = asNotice('preparing')
          markSeen(seen, order.id, 'preparing')
          seenChanged = true
        }

        if (order.status === 'ready' && !stages.ready) {
          // 從已下單直接跳到可取餐：只顯示紅色，不補黃色
          if (prev === 'pending' || prev === 'preparing') readyNotice = asNotice('ready')
          markSeen(seen, order.id, 'ready')
          seenChanged = true
        }
      }
      if (seenChanged) saveSeen(seen)
      if (readyNotice) show(readyNotice)
      else if (preparingNotice) show(preparingNotice)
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
  }, [visible, notice?.orderId, notice?.stage])

  if (!notice) return null

  const title = notice.stage === 'ready' ? t('readyToastTitle') : t('preparingToastTitle')

  return (
    <div
      className={`ready-toast is-${notice.stage} ${visible ? 'is-in' : ''}`}
      data-stage={notice.stage}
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
        <div className="ready-toast-title">{title}</div>
        <div className="ready-toast-detail">{t('readyToastBody', { store: notice.store, num: formatNumber(notice.number) })}</div>
      </button>
      <button type="button" className="ready-toast-close" aria-label={t('readyToastDismiss')} onClick={dismiss}>
        ×
      </button>
    </div>
  )
}
