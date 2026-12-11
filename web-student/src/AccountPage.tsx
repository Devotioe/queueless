import { useState, type FormEvent } from 'react'
import { apiChangePassword, formatPhone } from './api'
import { useAuth } from './auth'
import { useI18n } from './i18n'
import { hrefs, navigate } from './route'

interface Props {
  onBack: () => void
  onLoggedOut: () => void
}

// 帳號：目前登入的學生帳號、改密碼、登出。沒登入就引導去登入 / 註冊。
export default function AccountPage({ onBack, onLoggedOut }: Props) {
  const { t, tError } = useI18n()
  const { account, logout } = useAuth()
  const [oldPw, setOldPw] = useState('')
  const [newPw, setNewPw] = useState('')
  const [msg, setMsg] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const changePassword = async (e: FormEvent) => {
    e.preventDefault()
    setBusy(true)
    setMsg('')
    setError('')
    try {
      await apiChangePassword(oldPw, newPw)
      setOldPw('')
      setNewPw('')
      setMsg(t('passwordChanged'))
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <section>
      <button className="link" onClick={onBack}>
        {t('backToMe')}
      </button>
      <h2>{t('accountTitle')}</h2>
      {!account ? (
        <>
          <p className="muted">{t('needLogin')}</p>
          <button type="button" className="primary" onClick={() => navigate(hrefs.login('me/account'))}>
            {t('loginOrRegister')}
          </button>
        </>
      ) : (
        <>
          <div className="card">
            <div className="kv">
              <span className="muted">{t('name')}</span>
              <strong>{account.display_name}</strong>
            </div>
            <div className="kv">
              <span className="muted">{t('phone')}</span>
              <strong>{account.phone ? formatPhone(account.phone) : account.login}</strong>
            </div>
            <p className="muted small">{t('accountHint')}</p>
          </div>

          <form className="card" onSubmit={changePassword}>
            <h3>{t('changePassword')}</h3>
            <label className="field">
              {t('oldPassword')}
              <input type="password" value={oldPw} onChange={(e) => setOldPw(e.target.value)} autoComplete="current-password" maxLength={128} />
            </label>
            <label className="field">
              {t('newPassword')}
              <input type="password" value={newPw} onChange={(e) => setNewPw(e.target.value)} placeholder={t('passwordPlaceholder')} autoComplete="new-password" maxLength={128} />
            </label>
            {error && <p className="error">{tError(error)}</p>}
            {msg && <p className="success">{msg}</p>}
            <button type="submit" className="primary" disabled={busy || !oldPw || newPw.length < 6}>
              {t('changePassword')}
            </button>
          </form>

          <button
            type="button"
            className="skip"
            onClick={async () => {
              await logout()
              onLoggedOut()
            }}
          >
            {t('logout')}
          </button>
        </>
      )}
    </section>
  )
}
