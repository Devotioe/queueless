import { useState, type FormEvent } from 'react'
import { apiSetPhone, getPreferences, normalizePhone } from './api'
import { useAuth } from './auth'
import { useI18n } from './i18n'
import { hrefs, navigate } from './route'

interface Props {
  next: string // 設完手機後要去的畫面（hash，不含 #）
}

// 用 Google 登入的學生：訂單和點數都靠手機，所以第一次登入要先設一支手機。
// 設完後如果還沒填過口味問卷，就接著跑問卷（和手機註冊的新帳號一樣）。
export default function PhonePage({ next }: Props) {
  const { t, tError } = useI18n()
  const { account, updateAccount, logout } = useAuth()
  const [phone, setPhone] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const phoneOk = Boolean(normalizePhone(phone))
  const dest = next && !next.startsWith('phone') ? next : 'me'

  if (!account) {
    window.location.hash = '#login?next=me'
    return null
  }
  if (account.phone) {
    // 已經有手機了（例如重新整理）就不用停在這
    window.location.hash = dest
    return null
  }

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    if (!phoneOk || busy) return
    setBusy(true)
    setError('')
    try {
      const updated = await apiSetPhone(phone)
      updateAccount(updated)
      let answered = true
      try {
        answered = (await getPreferences()).is_set
      } catch {
        // 查不到就當作填過，不要卡住
      }
      navigate(answered ? dest : hrefs.onboarding(dest))
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="auth-page">
      <div className="auth-hero">
        <div className="auth-logo" aria-hidden="true">📱</div>
        <h2>{t('phoneSetupTitle', { name: account.display_name })}</h2>
        <p className="muted small">{t('phoneSetupHint')}</p>
      </div>
      <form className="card auth-card" onSubmit={submit}>
        {account.email && (
          <p className="muted small">
            {t('googleAccount')}：{account.email}
          </p>
        )}
        <label className="field">
          {t('phone')}
          <input value={phone} onChange={(e) => setPhone(e.target.value)} placeholder={t('phonePlaceholder')} inputMode="tel" autoComplete="tel" maxLength={20} autoFocus />
        </label>
        {phone.trim() && !phoneOk && <p className="error small">{t('phoneInvalid')}</p>}
        {error && <p className="error">{tError(error)}</p>}
        <button type="submit" className="primary" disabled={!phoneOk || busy}>
          {busy ? t('submitting') : t('phoneSetupSave')}
        </button>
      </form>
      <button
        type="button"
        className="skip"
        onClick={async () => {
          await logout()
          navigate(hrefs.tab('home'))
        }}
      >
        {t('logout')}
      </button>
    </section>
  )
}
