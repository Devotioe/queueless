import { useState, type FormEvent } from 'react'
import { useAuth } from './auth'
import { useI18n } from './i18n'
import Settings from './Settings'

// 店家端登入：店家帳號（綁一家店）或管理員帳號（可以看任何一家店）
export default function LoginScreen() {
  const { t, tError } = useI18n()
  const { login } = useAuth()
  const [name, setName] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      await login(name, password)
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="app">
      <header className="topbar">
        <strong>{t('brand')}</strong>
        <div className="topbar-right">
          <Settings />
        </div>
      </header>
      <form className="login-card" onSubmit={submit}>
        <h2>{t('loginTitle')}</h2>
        <p className="muted">{t('loginHint')}</p>
        <label className="login-field">
          {t('username')}
          <input value={name} onChange={(e) => setName(e.target.value)} autoComplete="username" autoCapitalize="none" placeholder="store6" autoFocus />
        </label>
        <label className="login-field">
          {t('password')}
          <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" />
        </label>
        {error && <p className="login-error">{tError(error)}</p>}
        <button type="submit" className="login-btn" disabled={busy || !name.trim() || !password}>
          {busy ? t('loggingIn') : t('login')}
        </button>
        <p className="muted login-demo">{t('demoLoginHint')}</p>
        <p className="muted login-demo">{t('callingPublicHint')}</p>
      </form>
    </div>
  )
}
