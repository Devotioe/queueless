import { useEffect, useState } from 'react'
import { formatTime, getPoints, normalizePhone, type PointsSummary } from './api'
import { useI18n } from './i18n'

interface Props {
  phone: string
  onGoAccount: () => void
  onBack: () => void
}

export default function PointsPage({ phone, onGoAccount, onBack }: Props) {
  const { t, tError, lang } = useI18n()
  const [summary, setSummary] = useState<PointsSummary | null>(null)
  const [error, setError] = useState('')
  const normalized = normalizePhone(phone)

  useEffect(() => {
    if (!normalized) {
      setSummary(null)
      setError('')
      return
    }
    const timer = setTimeout(() => {
      getPoints(normalized)
        .then((data) => {
          setSummary(data)
          setError('')
        })
        .catch((e: Error) => setError(e.message))
    }, 300)
    return () => clearTimeout(timer)
  }, [normalized])

  const reasonLabel = (reason: string) =>
    reason === 'order_completed' ? t('reason.order_completed') : reason === 'eta_feedback' ? t('reason.eta_feedback') : reason

  return (
    <section>
      <button className="link" onClick={onBack}>
        {t('backToMe')}
      </button>
      <h2>{t('pointsTitle')}</h2>
      {!normalized && (
        <>
          <p className="muted">{t('needAccount')}</p>
          <button type="button" className="primary" onClick={onGoAccount}>
            {t('goAccount')}
          </button>
        </>
      )}
      {error && <p className="error">{tError(error)}</p>}
      {summary && (
        <>
          <div className="card status-card status-green">
            <div className="big">{t('pointsBig', { n: summary.balance })}</div>
            <div>
              {t('pointsRule', { d: summary.discount_ntd, p: summary.points_per_discount, u: summary.discount_unit_ntd })}
            </div>
            <div className="muted small">{t('pointsHow', { a: summary.points_per_order, b: 3 })}</div>
          </div>
          <div className="card">
            <h3>{t('recent')}</h3>
            {summary.history.length === 0 && <p className="muted">{t('noPoints')}</p>}
            <ul className="reports">
              {summary.history.map((h, i) => (
                <li key={i} className="row">
                  <span>{reasonLabel(h.reason)}</span>
                  <span>
                    {h.delta > 0 ? `+${h.delta}` : h.delta}　<span className="muted">{formatTime(h.created_at, lang)}</span>
                  </span>
                </li>
              ))}
            </ul>
          </div>
        </>
      )}
    </section>
  )
}
