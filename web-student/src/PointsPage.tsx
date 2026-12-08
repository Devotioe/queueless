import { useEffect, useState } from 'react'
import { formatTime, getMePoints, getPoints, normalizePhone, type PointsSummary } from './api'
import { AUTH_ENABLED, signIn, useUser } from './auth'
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
  const user = useUser()
  const userEmail = user?.email

  useEffect(() => {
    const show = (data: PointsSummary) => {
      setSummary(data)
      setError('')
    }
    // 啟用登入時：用登入的政大帳號查
    if (AUTH_ENABLED) {
      setSummary(null)
      if (userEmail) getMePoints().then(show).catch((e: Error) => setError(e.message))
      return
    }
    if (!normalized) {
      setSummary(null)
      setError('')
      return
    }
    const timer = setTimeout(() => {
      getPoints(normalized)
        .then(show)
        .catch((e: Error) => setError(e.message))
    }, 300)
    return () => clearTimeout(timer)
  }, [normalized, userEmail])

  const reasonLabel = (reason: string) =>
    reason === 'order_completed' ? t('reason.order_completed') : reason === 'eta_feedback' ? t('reason.eta_feedback') : reason

  return (
    <section>
      <button className="link" onClick={onBack}>
        {t('back')}
      </button>
      <h2>{t('pointsTitle')}</h2>
      {AUTH_ENABLED ? (
        user ? (
          <p className="muted small">{user.email}</p>
        ) : (
          <>
            <p className="muted small">{t('signInForPoints')}</p>
            <button className="primary" onClick={() => signIn()}>
              {t('signIn')}
            </button>
          </>
        )
      ) : (
        !normalized && (
          <>
            <p className="muted">{t('needAccount')}</p>
            <button type="button" className="primary" onClick={onGoAccount}>
              {t('goAccount')}
            </button>
          </>
        )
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
