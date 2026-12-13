import RatingBadge from './RatingBadge'
import { useCallback, useEffect, useState } from 'react'
import OrderSection from './OrderSection'
import PastAvg from './PastAvg'
import { formatNumber, getStore, type Order, type StoreDetail } from './api'
import HoursCard from './HoursCard'
import { hoursLine, nextOpenText, stateLabel } from './hours'
import { useI18n } from './i18n'

interface Props {
  storeId: number
  onBack: () => void
  onOrdered: (order: Order) => void
}

export default function StoreDetailPage({ storeId, onBack, onOrdered }: Props) {
  const { t, tError } = useI18n()
  const [store, setStore] = useState<StoreDetail | null>(null)
  const [error, setError] = useState('')

  const load = useCallback(
    () =>
      getStore(storeId)
        .then((data) => {
          setStore(data)
          setError('')
        })
        .catch((e: Error) => setError(e.message)),
    [storeId],
  )

  useEffect(() => {
    load()
    const timer = setInterval(load, 5_000)
    return () => clearInterval(timer)
  }, [load])

  return (
    <section>
      <button className="link" onClick={onBack}>
        {t('back')}
      </button>
      {error && <p className="error">{tError(error)}</p>}
      {store && (
        <>
          <h2>{store.name}</h2>
          <p className="muted">
            📍 {store.building}・{store.category}
            {store.tags.length > 0 && `・${store.tags.join('、')}`}
          </p>
          <RatingBadge store={store} />

          <div className={`card status-card status-${store.open_now ? store.crowd_level : 'closed'}`}>
            {store.open_now ? (
              <>
                <div className="big">
                  {store.estimated_wait_minutes === 0 ? t('noWait') : t('aboutMinutes', { n: store.estimated_wait_minutes })}
                </div>
                <PastAvg store={store} />
                <div>
                  {t(`crowd.${store.crowd_level}`)}・
                  {store.active_order_count > 0
                    ? t('ordersInQueue', { n: store.active_order_count })
                    : t('queueEmpty')}
                </div>
              </>
            ) : (
              <>
                <div className="big">{stateLabel(store, t)}</div>
                {nextOpenText(store, t) && <div>{nextOpenText(store, t)}</div>}
              </>
            )}
            {store.open_now && store.has_hours && (
              <div className="status-hours">🕒 {hoursLine(store, t)}</div>
            )}
          </div>

          <HoursCard store={store} />

          <div className="card calling-strip">
            {store.now_calling.length > 0 ? (
              <>
                <span>{t('nowCalling')}</span>
                {store.now_calling.map((n) => (
                  <span key={n} className="num-chip">
                    {formatNumber(n)}
                  </span>
                ))}
              </>
            ) : (
              <span className="muted">{t('nowCallingNone')}</span>
            )}
          </div>

          <OrderSection
            store={store}
            onOrdered={onOrdered}
          />
        </>
      )}
    </section>
  )
}
