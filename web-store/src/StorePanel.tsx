import { useState } from 'react'
import { setStoreOpen, setStorePrep, type StoreAdmin } from './api'
import { useI18n } from './i18n'

interface Props {
  store: StoreAdmin
  onChange: (store: StoreAdmin) => void
}

// 店家狀態列：學生看到的等待時間（只由號碼佇列算出來）、每單分鐘、接單開關、預估準確度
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
  const wait = store.estimated_wait_minutes === 0 ? t('noWait') : t('aboutMinutes', { n: store.estimated_wait_minutes })

  return (
    <div className={`crowd-panel crowd-${store.is_open ? store.crowd_level : 'closed'}`}>
      <div className="panel-top">
        <div>
          <h2 className="store-name">{store.name}</h2>
          <div className="crowd-now">{t('studentsSee', { wait, crowd: t(`crowd.${store.crowd_level}`) })}</div>
          <div className="muted">{t('queueFormula', { n: store.active_order_count, m: store.prep_minutes })}</div>
        </div>
        <button className={store.is_open ? 'open-btn is-open' : 'open-btn'} onClick={() => run(() => setStoreOpen(store.id, !store.is_open))}>
          {store.is_open ? t('openOn') : t('openOff')}
        </button>
      </div>
      <div className="panel-row">
        <div className="prep">
          <span>{t('prepSetting')}</span>
          <button
            className="preset"
            aria-label="-"
            disabled={store.prep_minutes_setting <= 1}
            onClick={() => run(() => setStorePrep(store.id, store.prep_minutes_setting - 1))}
          >
            −
          </button>
          <strong>
            {store.prep_minutes_setting} {t('prepUnit')}
          </strong>
          <button
            className="preset"
            aria-label="+"
            disabled={store.prep_minutes_setting >= 60}
            onClick={() => run(() => setStorePrep(store.id, store.prep_minutes_setting + 1))}
          >
            ＋
          </button>
          {store.prep_source === 'recent' && <span className="muted">{t('prepRecent', { m: store.prep_minutes })}</span>}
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
