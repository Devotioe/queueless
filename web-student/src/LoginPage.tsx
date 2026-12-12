import { useState, type FormEvent } from 'react'
import { apiGoogleLogin, apiRegister, normalizePhone } from './api'
import GoogleButton, { useGoogleConfig } from './google'
import { useAuth } from './auth'
import { useI18n } from './i18n'
import { hrefs, navigate } from './route'

interface Props {
  mode: 'login' | 'register'
  next: string // 成功後回到哪個畫面（hash，不含 #）
}

// 學生登入 / 註冊：手機 + 密碼。註冊多一個姓名，成功後直接登入並回到原本的畫面。
export default function LoginPage({ mode, next }: Props) {
  const { t, tError } = useI18n()
  const { login, setSession } = useAuth()
  const [phone, setPhone] = useState('')
  const [name, setName] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const googleOn = useGoogleConfig()?.enabled === true
  const isRegister = mode === 'register'
  const phoneOk = Boolean(normalizePhone(phone))
  const canSubmit = phoneOk && password.length >= 6 && (!isRegister || name.trim().length > 0) && !busy

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    if (!canSubmit) return
    setBusy(true)
    setError('')
    try {
      if (isRegister) {
        const result = await apiRegister(phone, name.trim(), password)
        setSession(result.token, result.account)
        // 新帳號先跳出口味小問卷（可以略過），結束後才回到原本要去的畫面
        window.location.hash = hrefs.onboarding(next || 'me')
        return
      }
      await login(phone, password)
      window.location.hash = next || 'me'
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  // 政大 Google 登入：後端驗證 Google 的 ID token 後發我們自己的 token。
  // 第一次登入（或還沒設手機）→ 先設手機，之後會接著跑問卷；已經設好手機的人直接回到原本的畫面。
  const googleSignIn = async (credential: string) => {
    setBusy(true)
    setError('')
    try {
      const result = await apiGoogleLogin(credential)
      setSession(result.token, result.account)
      window.location.hash = result.needs_phone ? hrefs.phone(next || 'me') : next || 'me'
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="auth-page">
      <div className="auth-hero">
        <div className="auth-logo" aria-hidden="true">🍱</div>
        <h2>{isRegister ? t('registerTitle') : t('loginTitle')}</h2>
        <p className="muted small">{isRegister ? t('registerHint') : t('loginHint')}</p>
      </div>
      <div className="segmented auth-switch" role="tablist">
        <button type="button" role="tab" aria-selected={!isRegister} className={!isRegister ? 'is-on' : ''} onClick={() => navigate(hrefs.login(next, 'login'))}>
          {t('login')}
        </button>
        <button type="button" role="tab" aria-selected={isRegister} className={isRegister ? 'is-on' : ''} onClick={() => navigate(hrefs.login(next, 'register'))}>
          {t('register')}
        </button>
      </div>
      <form className="card auth-card" onSubmit={submit}>
        <label className="field">
          {t('phone')}
          <input value={phone} onChange={(e) => setPhone(e.target.value)} placeholder={t('phonePlaceholder')} inputMode="tel" autoComplete="tel" maxLength={20} autoFocus />
        </label>
        {phone.trim() && !phoneOk && <p className="error small">{t('phoneInvalid')}</p>}
        {isRegister && (
          <label className="field">
            {t('name')}
            <input value={name} onChange={(e) => setName(e.target.value)} placeholder={t('namePlaceholder')} autoComplete="name" maxLength={30} />
          </label>
        )}
        <label className="field">
          {t('password')}
          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder={t('passwordPlaceholder')}
            autoComplete={isRegister ? 'new-password' : 'current-password'}
            maxLength={128}
          />
        </label>
        {error && <p className="error">{tError(error)}</p>}
        <button type="submit" className="primary" disabled={!canSubmit}>
          {busy ? t('submitting') : isRegister ? t('registerAndLogin') : t('login')}
        </button>
      </form>
      {googleOn && (
        <div className="card auth-google">
          <p className="auth-or muted small">{t('orGoogle')}</p>
          <GoogleButton onCredential={googleSignIn} text={isRegister ? 'continue_with' : 'signin_with'} />
          <p className="muted small">{t('googleHint')}</p>
        </div>
      )}
      <p className="muted small auth-demo">{t('demoLoginHint')}</p>
    </section>
  )
}
