import { useState } from 'react'
import { setStoreOpen, type StoreAdmin } from './api'
import { useI18n } from './i18n'

interface Props {
  store: StoreAdmin
  onChange: (store: StoreAdmin) => void
}

// 店家狀態列：學生看到的等待時間（系統預估，只由號碼佇列 × 品項製餐時間算出來）、過去實際平均、接單開關、預估準確度
export default function StorePanel({ store, onChange }: Props) {
  const { t, tError } = useI18n()
  const [error, setError] = useState('')

  const run = async (action: () => Promise<StoreAdmin>) => {
    setError('')
    try {
      onChange(await action())
    } catch (e) {
      setError((e as Error).message)
    }
  }

  const fb = store.feedback
  const avg = fb.average_delta_minutes
  const avgText =
    avg === null ? '' : avg < 0 ? t('avgEarly', { n: -avg }) : avg > 0 ? t('avgLate', { n: avg }) : t('avgOnTime')
  const fmt = (n: number) => (n === 0 ? t('noWait') : t('aboutMinutes', { n }))

  return (
    <div className={`crowd-panel crowd-${store.open_now ? store.crowd_level : 'closed'}`}>
      <div className="panel-top">
        <div>
          <h2 className="store-name">{store.name}</h2>
          {store.has_hours && (
            <div className="muted small panel-state">
              {store.open_now ? t('panelOpenNow') : store.closed_reason === 'paused' ? t('panelPaused') : t('panelClosedHours')}
            </div>
          )}
        </div>
        <button className={store.is_open ? 'open-btn is-open' : 'open-btn'} onClick={() => run(() => setStoreOpen(store.id, !store.is_open))}>
          {store.is_open ? t('openOn') : t('openOff')}
        </button>
      </div>
      <div className="panel-row">
        <div className="prep-summary">
          <div className="prep-line">
            <span className="prep-label">{t('systemEstimate')}</span>
            <strong>{fmt(store.estimated_wait_minutes)}</strong>
          </div>
          <div className="prep-line">
            <span className="prep-label">{t('actualAverage')}</span>
            <strong>{fmt(store.actual_avg_wait_minutes)}</strong>
          </div>
          <div className="muted small">
            {store.active_order_count > 0 ? t('queueCount', { n: store.active_order_count }) : t('queueNone')}
          </div>
        </div>
        <div className="accuracy">
          <div className="accuracy-title">{t('accuracyTitle')}</div>
          {fb.count === 0 ? (
            <div className="muted">{t('accuracyNone')}</div>
          ) : (
            <>
              <div>{t('accuracyLine', { n: fb.count, avg: avgText, pct: fb.within_2_minutes_pct ?? 0 })}</div>
              <div className="muted">
                {t('accuracyCounts', { e: fb.earlier_count, o: fb.on_time_count, l: fb.later_count })}
              </div>
              {fb.eta_adjust_minutes !== 0 && (
                <div className="muted">
                  {t('etaAdjust', {
                    dir: fb.eta_adjust_minutes > 0 ? t('later') : t('earlier'),
                    n: Math.abs(fb.eta_adjust_minutes),
                  })}
                </div>
              )}
            </>
          )}
        </div>
      </div>
      {error && <p className="error">{tError(error)}</p>}
    </div>
  )
}
