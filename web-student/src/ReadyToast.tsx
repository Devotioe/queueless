import { useEffect, useRef, useState } from 'react'
import { formatNumber, getOrder, normalizePhone, type Order, type OrderStatus } from './api'
import { useI18n } from './i18n'

const SEEN_KEY = 'queueless.orderToast.v3'
const POLL_MS = 5_000
const DISMISS_MS = 6_000
const HIDE_CLEANUP_MS = 450

type Stage = 'preparing' | 'ready'

interface TrackedOrder {
  id: number
  number?: number
  store?: string
  status?: OrderStatus
  created_at?: string
}

interface SeenStages {
  createdAt?: string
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

function emptySeen(createdAt?: string): SeenStages {
  return { ...(createdAt ? { createdAt } : {}), preparing: false, ready: false }
}

function loadSeen(): Map<number, SeenStages> {
  try {
    const raw = JSON.parse(localStorage.getItem(SEEN_KEY) ?? '{}') as unknown
    const map = new Map<number, SeenStages>()
    if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return map
    for (const [key, value] of Object.entries(raw as Record<string, unknown>)) {
      const id = Number(key)
      if (!Number.isInteger(id) || !value || typeof value !== 'object') continue
      const v = value as { createdAt?: unknown; preparing?: unknown; ready?: unknown }
      map.set(id, {
        ...(typeof v.createdAt === 'string' ? { createdAt: v.createdAt } : {}),
        preparing: Boolean(v.preparing),
        ready: Boolean(v.ready),
      })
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

function getSeenForOrder(seen: Map<number, SeenStages>, id: number, createdAt?: string): { stages: SeenStages; reset: boolean } {
  const cur = seen.get(id)
  if (!cur) return { stages: emptySeen(createdAt), reset: false }
  // 重跑 seed 後訂單 id 會重用，用 createdAt 比對避免舊紀錄擋住新訂單的通知
  if (createdAt && cur.createdAt !== createdAt) {
    const fresh = emptySeen(createdAt)
    seen.set(id, fresh)
    return { stages: fresh, reset: true }
  }
  return { stages: cur, reset: false }
}

function markSeen(seen: Map<number, SeenStages>, id: number, stage: Stage, createdAt?: string) {
  const { stages } = getSeenForOrder(seen, id, createdAt)
  stages[stage] = true
  if (createdAt) stages.createdAt = createdAt
  // 已跳過或已顯示「可取餐」就不必再補「製作中」
  if (stage === 'ready') stages.preparing = true
  seen.set(id, stages)
}

export default function ReadyToast({ phone, myOrders, onOpenOrder }: Props) {
  const { t } = useI18n()
  const [notice, setNotice] = useState<Notice | null>(null)
  const [visible, setVisible] = useState(false)
  const seenRef = useRef<Map<number, SeenStages>>(loadSeen())
  const visibleRef = useRef(false)
  const hideTimerRef = useRef<number | null>(null)
  const rafRef = useRef<number | null>(null)
  const myOrdersRef = useRef(myOrders)
  const phoneRef = useRef(phone)
  myOrdersRef.current = myOrders
  phoneRef.current = phone
  visibleRef.current = visible
  const orderIds = myOrders.map((o) => o.id).join(',')

  const clearHideTimer = () => {
    if (hideTimerRef.current !== null) {
      clearTimeout(hideTimerRef.current)
      hideTimerRef.current = null
    }
  }

  const clearPendingShow = () => {
    if (rafRef.current !== null) {
      cancelAnimationFrame(rafRef.current)
      rafRef.current = null
    }
  }

  const show = (next: Notice) => {
    clearHideTimer()
    clearPendingShow()
    const alreadyOpen = visibleRef.current
    setNotice(next)
    if (alreadyOpen) {
      // 紅色直接取代還在畫面上的黃色，不必先滑上去
      visibleRef.current = true
      setVisible(true)
    } else {
      visibleRef.current = false
      setVisible(false)
      rafRef.current = requestAnimationFrame(() => {
        rafRef.current = requestAnimationFrame(() => {
          rafRef.current = null
          visibleRef.current = true
          setVisible(true)
        })
      })
    }
    try {
      if (next.stage === 'ready') navigator.vibrate?.([80, 40, 120])
      else navigator.vibrate?.([40])
    } catch {
      // 有些瀏覽器有 vibrate 但會丟例外，忽略即可
    }
  }

  const dismiss = () => {
    clearPendingShow()
    clearHideTimer()
    visibleRef.current = false
    setVisible(false)
    // 保底清除：prefers-reduced-motion 關閉 transition 時 onTransitionEnd 不會觸發
    hideTimerRef.current = window.setTimeout(() => {
      hideTimerRef.current = null
      if (!visibleRef.current) setNotice(null)
    }, HIDE_CLEANUP_MS)
  }

  const processOrders = (orders: TrackedOrder[]) => {
    const seen = seenRef.current
    let seenChanged = false
    let preparingNotice: Notice | null = null
    let readyNotice: Notice | null = null

    for (const order of orders) {
      if (!order.status) continue
      const { stages, reset } = getSeenForOrder(seen, order.id, order.created_at)
      if (reset) seenChanged = true

      if (order.status === 'pending') {
        if (stages.preparing || stages.ready) {
          seen.set(order.id, emptySeen(order.created_at))
          seenChanged = true
        }
        continue
      }

      if (order.store === undefined || order.number === undefined) continue
      const asNotice = (stage: Stage): Notice => ({
        orderId: order.id,
        store: order.store!,
        number: order.number!,
        stage,
      })

      if (order.status === 'preparing' && !stages.preparing) {
        preparingNotice = asNotice('preparing')
        markSeen(seen, order.id, 'preparing', order.created_at)
        seenChanged = true
      }

      if (order.status === 'ready' && !stages.ready) {
        readyNotice = asNotice('ready')
        markSeen(seen, order.id, 'ready', order.created_at)
        seenChanged = true
      }
    }
    if (seenChanged) saveSeen(seen)
    if (readyNotice) show(readyNotice)
    else if (preparingNotice) show(preparingNotice)
  }

  // 直接反應 App.tsx 與 OrderStatusPage 更新的 myOrders，避免重複輪詢競爭或漏掉 pending → preparing
  useEffect(() => {
    processOrders(myOrders)
  }, [myOrders])

  // 沒登入手機（僅傳入 order id）時才自行輪詢 getOrder
  useEffect(() => {
    const normalized = normalizePhone(phoneRef.current)
    if (normalized || myOrdersRef.current.length === 0) return
    let cancelled = false

    const poll = async () => {
      const list = myOrdersRef.current
      if (list.length === 0) return
      let orders: Order[]
      try {
        orders = await Promise.all(list.map((o) => getOrder(o.id)))
      } catch {
        return
      }
      if (cancelled) return
      processOrders(
        orders.map((o) => ({
          id: o.id,
          number: o.pickup_number,
          store: o.store_name,
          status: o.status,
          created_at: o.created_at,
        })),
      )
    }

    poll()
    const timer = window.setInterval(poll, POLL_MS)
    return () => {
      cancelled = true
      clearInterval(timer)
    }
  }, [phone, orderIds])

  useEffect(() => {
    return () => {
      clearHideTimer()
      clearPendingShow()
    }
  }, [])

  useEffect(() => {
    if (!visible) return
    const timer = window.setTimeout(dismiss, DISMISS_MS)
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
        if (e.propertyName === 'transform' && !visibleRef.current) {
          clearHideTimer()
          setNotice(null)
        }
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
