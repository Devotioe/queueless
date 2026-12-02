import { useCallback, useEffect, useState } from 'react'
import OrderSection from './OrderSection'
import { formatNumber, getStore, type Order, type StoreDetail } from './api'
import { useI18n } from './i18n'

interface Props {
  storeId: number
  name: string
  phone: string
  onNameChange: (name: string) => void
  onPhoneChange: (phone: string) => void
  onBack: () => void
  onOrdered: (order: Order) => void
}

export default function StoreDetailPage({ storeId, name, phone, onNameChange, onPhoneChange, onBack, onOrdered }: Props) {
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

          <div className={`card status-card status-${store.is_open ? store.crowd_level : 'closed'}`}>
            {store.is_open ? (
              <>
                <div className="big">
                  {store.estimated_wait_minutes === 0 ? t('noWait') : t('aboutMinutes', { n: store.estimated_wait_minutes })}
                </div>
                <div>
                  {t(`crowd.${store.crowd_level}`)}・
                  {store.active_order_count > 0
                    ? t('ordersInQueue', { n: store.active_order_count })
                    : t('queueEmpty')}
                </div>
              </>
            ) : (
              <div className="big">{t('closed')}</div>
            )}
          </div>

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
            name={name}
            phone={phone}
            onNameChange={onNameChange}
            onPhoneChange={onPhoneChange}
            onOrdered={onOrdered}
          />
        </>
      )}
    </section>
  )
}
