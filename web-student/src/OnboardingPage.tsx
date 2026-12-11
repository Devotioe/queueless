import { useState } from 'react'
import { putPreferences, type Preferences } from './api'
import { useAuth } from './auth'
import { useI18n } from './i18n'
import { navigate } from './route'
import PreferenceFields, { EMPTY_PREFS, PREF_STEPS } from './PreferenceFields'

interface Props {
  next: string // 註冊前想去的畫面（hash，不含 #）
}

// 註冊成功後的小問卷：4 個小問題、一次一題、隨時可以「略過」。略過不會存任何東西。
export default function OnboardingPage({ next }: Props) {
  const { t, tError } = useI18n()
  const { account } = useAuth()
  const [index, setIndex] = useState(0)
  const [value, setValue] = useState<Preferences>(EMPTY_PREFS)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const step = PREF_STEPS[index]
  const last = index === PREF_STEPS.length - 1
  const anyAnswer = value.categories.length > 0 || value.budget !== null || value.walk_minutes !== null || value.diet.length > 0

  // 沒登入就不該看到這頁
  if (!account) {
    window.location.hash = '#login?next=me'
    return null
  }

  const leave = (answered: boolean) => {
    // 預設的 next 是 me：填完直接帶去「AI 推薦」，馬上看到差別；有指定 next（例如結帳前才註冊）就回去那裡
    navigate(next && next !== 'me' ? next : answered ? 'foryou' : 'me')
  }

  const finish = async () => {
    if (!anyAnswer) return leave(false)
    setBusy(true)
    setError('')
    try {
      await putPreferences(value)
      leave(true)
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="onboard">
      <div className="onboard-top">
        <span className="muted small">{t('prefStep', { n: index + 1, total: PREF_STEPS.length })}</span>
        <button type="button" className="onboard-skip" onClick={() => leave(false)}>
          {t('prefSkip')}
        </button>
      </div>
      <div className="onboard-progress" aria-hidden="true">
        {PREF_STEPS.map((s, i) => (
          <span key={s} className={i <= index ? 'is-on' : ''} />
        ))}
      </div>

      {index === 0 && (
        <div className="onboard-welcome">
          <div className="auth-logo" aria-hidden="true">🍜</div>
          <h2>{t('prefWelcome', { name: account.display_name })}</h2>
          <p className="muted small">{t('prefWelcomeSub')}</p>
        </div>
      )}

      <div className="card onboard-card">
        <PreferenceFields step={step} value={value} onChange={setValue} />
      </div>

      {error && <p className="error">{tError(error)}</p>}
      <div className="onboard-actions">
        {index > 0 && (
          <button type="button" className="skip" onClick={() => setIndex(index - 1)} disabled={busy}>
            {t('prefPrev')}
          </button>
        )}
        <button type="button" className="primary" disabled={busy} onClick={() => (last ? finish() : setIndex(index + 1))}>
          {last ? t('prefFinish') : t('prefNext')}
        </button>
      </div>
    </section>
  )
}
