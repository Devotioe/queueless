import { useCallback, useEffect, useRef, useState } from 'react'
import { confirmPickup, formatNumber, formatTime, getOrder, sendFeedback, skipFeedback, type Order, type OrderStatus } from './api'
import { useI18n } from './i18n'

interface Props {
  orderId: number
  onBack: () => void
  onOrderChange?: (order: Order) => void
}

const STEPS: OrderStatus[] = ['pending', 'preparing', 'ready', 'picked_up']
// 跟後端 config.FEEDBACK_MINUTE_OPTIONS 一樣，只是顯示用
const MINUTE_OPTIONS = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 15, 20, 25, 30]
const POINTS_PER_FEEDBACK = 3 // 跟後端 config.POINTS_PER_FEEDBACK 一樣，只是顯示用

type Timing = 'early' | 'on_time' | 'late'

export default function OrderStatusPage({ orderId, onBack, onOrderChange }: Props) {
  const { t, tError, lang } = useI18n()
  const onOrderChangeRef = useRef(onOrderChange)
  onOrderChangeRef.current = onOrderChange
  const [order, setOrder] = useState<Order | null>(null)
  const [error, setError] = useState('')
  const [timing, setTiming] = useState<Timing | ''>('')
  const [minutes, setMinutes] = useState(5)
  const [thanks, setThanks] = useState('')
  const [sending, setSending] = useState(false)
  const [pickingUp, setPickingUp] = useState(false)

  const load = useCallback(
    () =>
      getOrder(orderId)
        .then((data) => {
          setOrder(data)
          onOrderChangeRef.current?.(data)
          setError('')
        })
        .catch((e: Error) => setError(e.message)),
    [orderId],
  )

  useEffect(() => {
    // 「輪詢（polling）」：每 5 秒問一次後端「我的餐好了沒？」
    // 進階一點可以改用 WebSocket 讓後端主動通知，但輪詢最簡單。
    load()
    const timer = setInterval(load, 5_000)
    return () => clearInterval(timer)
  }, [load])

  // 餐點做好時，把分頁標題改掉，切到別的分頁也看得到
  useEffect(() => {
    document.title = order?.status === 'ready' ? t('readyTitle') : t('appTitle')
  }, [order?.status, t])

  const pickup = async () => {
    setPickingUp(true)
    setError('')
    try {
      const updated = await confirmPickup(orderId)
      setOrder(updated)
      onOrderChangeRef.current?.(updated)
    } catch (e) {
      setError((e as Error).message)
      load() // 可能店家剛好先按了「已取餐」，重新抓狀態
    } finally {
      setPickingUp(false)
    }
  }

  const describe = (d: number) =>
    d < 0 ? t('feedbackEarly', { n: -d }) : d > 0 ? t('feedbackLate', { n: d }) : t('feedbackOnTime')

  const submitFeedback = async (delta: number) => {
    setSending(true)
    setError('')
    try {
      const result = await sendFeedback(orderId, delta)
      setOrder(result.order)
      onOrderChangeRef.current?.(result.order)
      setThanks(t('feedbackThanks') + (result.points_awarded ? ` +${result.points_awarded}` : ''))
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setSending(false)
    }
  }

  const submitSkip = async () => {
    setSending(true)
    setError('')
    try {
      const result = await skipFeedback(orderId)
      setOrder(result.order)
      onOrderChangeRef.current?.(result.order)
      setThanks(t('feedbackSkipped'))
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setSending(false)
    }
  }

  const active = order && (order.status === 'pending' || order.status === 'preparing')

  return (
    <section>
      <button className="link" onClick={onBack}>
        {t('back')}
      </button>
      {error && <p className="error">{tError(error)}</p>}
      {order && (
        <>
          <div className={`card number-card number-${order.status}`}>
            <div className="muted">{t('yourNumber')}</div>
            <div className="pickup-number">{formatNumber(order.pickup_number)}</div>
            <div>
              <strong>{order.store_name}</strong>・{t(`status.${order.status}`)}
            </div>
          </div>

          {order.status === 'ready' && (
            <>
              <div className="ready-banner">
                {t('readyBanner', { store: order.store_name, num: formatNumber(order.pickup_number) })}
              </div>
              {order.can_confirm_pickup && (
                <>
                  <button className="primary" disabled={pickingUp} onClick={pickup}>
                    {pickingUp ? t('confirmingPickup') : t('confirmPickup')}
                  </button>
                  <p className="muted small">{t('pickupHint')}</p>
                </>
              )}
            </>
          )}

          <ol className="steps">
            {STEPS.map((step) => (
              <li key={step} className={STEPS.indexOf(step) <= STEPS.indexOf(order.status) ? 'done' : ''}>
                {t(`status.${step}`)}
              </li>
            ))}
          </ol>

          {active && (
            <div className="card eta-card">
              <div className="eta-ahead">{t('aheadLine', { n: order.orders_ahead })}</div>
              {order.estimated_ready_at && (
                <div>{t('etaLine', { time: formatTime(order.estimated_ready_at, lang), n: order.estimated_wait_minutes })}</div>
              )}
              <div className="muted small">{t('actualAvgLine', { n: order.actual_avg_wait_minutes })}</div>
            </div>
          )}

          {order.status === 'picked_up' && (
            <div className="card feedback-card">
              {order.can_give_feedback ? (
                <>
                  <h3>{t('feedbackTitle')}</h3>
                  {order.initial_estimated_ready_at && (
                    <p className="muted small">
                      {t('firstEstimate', {
                        time: formatTime(order.initial_estimated_ready_at, lang),
                        n: order.initial_wait_minutes,
                      })}
                    </p>
                  )}
                  <div className="timing-row" role="group" aria-label={t('feedbackTitle')}>
                    <button
                      type="button"
                      className={`timing ${timing === 'early' ? 'is-on' : ''}`}
                      disabled={sending}
                      onClick={() => setTiming('early')}
                    >
                      {t('timingEarly')}
                    </button>
                    <button
                      type="button"
                      className={`timing ${timing === 'on_time' ? 'is-on' : ''}`}
                      disabled={sending}
                      onClick={() => setTiming('on_time')}
                    >
                      {t('onTime')}
                    </button>
                    <button
                      type="button"
                      className={`timing ${timing === 'late' ? 'is-on' : ''}`}
                      disabled={sending}
                      onClick={() => setTiming('late')}
                    >
                      {t('timingLate')}
                    </button>
                  </div>
                  {timing !== 'on_time' && (
                    <div className="minutes-row">
                      <select
                        value={minutes}
                        disabled={sending || timing === ''}
                        aria-label={t('minutesUnit')}
                        onChange={(e) => setMinutes(Number(e.target.value))}
                      >
                        {MINUTE_OPTIONS.map((m) => (
                          <option key={m} value={m}>
                            {m}
                          </option>
                        ))}
                      </select>
                      <span>{t('minutesUnit')}</span>
                    </div>
                  )}
                  <button
                    className="primary"
                    disabled={sending || timing === ''}
                    onClick={() =>
                      submitFeedback(timing === 'on_time' ? 0 : timing === 'early' ? -minutes : minutes)
                    }
                  >
                    {t('send')}
                  </button>
                  <button type="button" className="skip" disabled={sending} onClick={submitSkip}>
                    {t('skipFeedback')}
                  </button>
                  <p className="muted small">{t('feedbackHint', { n: POINTS_PER_FEEDBACK })}</p>
                </>
              ) : (
                <>
                  {thanks && <p className="success">{thanks}</p>}
                  {!thanks && order.feedback_skipped && <p>{t('feedbackSkipped')}</p>}
                  {order.feedback_delta_minutes !== null && (
                    <p>{t('feedbackGiven', { what: describe(order.feedback_delta_minutes) })}</p>
                  )}
                </>
              )}
              {order.points_awarded > 0 && <p className="success">{t('pointsEarned', { n: order.points_awarded })}</p>}
            </div>
          )}

          <div className="card">
            <div className="row">
              <strong>{t('orderTitle', { id: order.id })}</strong>
              <span className="muted">{t('orderedAt', { time: formatTime(order.created_at, lang) })}</span>
            </div>
            {(order.customer_name || order.phone_masked) && (
              <div className="muted">
                {t('customerLine', { name: order.customer_name ?? '—', phone: order.phone_masked ?? '' })}
              </div>
            )}
            <ul className="items">
              {order.items.map((item) => (
                <li key={item.menu_item_id} className="row">
                  <span>
                    {item.name} × {item.quantity}
                  </span>
                  <span>${item.unit_price * item.quantity}</span>
                </li>
              ))}
            </ul>
            <div className="row">
              <strong>{t('total')}</strong>
              <strong>${order.total_price}</strong>
            </div>
          </div>
          <p className="muted small">{t('autoRefresh')}</p>
        </>
      )}
    </section>
  )
}
