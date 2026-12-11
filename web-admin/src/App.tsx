import { useEffect, useState, type FormEvent } from 'react'
import AccountsPage from './AccountsPage'
import OverviewPage from './OverviewPage'
import StoresPage from './StoresPage'
import { useAuth } from './auth'
import { useI18n, type Lang } from './i18n'
import { useTheme, type ThemePref } from './theme'

// 畫面用網址的 # 切換：#overview / #stores / #accounts
type Tab = 'overview' | 'stores' | 'accounts'
const readTab = (): Tab => {
  const hash = window.location.hash.replace('#', '')
  return hash === 'stores' || hash === 'accounts' ? hash : 'overview'
}

function Prefs() {
  const { t, lang, setLang } = useI18n()
  const { pref, setPref } = useTheme()
  return (
    <div className="prefs">
      <select aria-label={t('language')} value={lang} onChange={(e) => setLang(e.target.value as Lang)}>
        <option value="zh-TW">繁中</option>
        <option value="en">EN</option>
      </select>
      <select aria-label={t('appearance')} value={pref} onChange={(e) => setPref(e.target.value as ThemePref)}>
        <option value="light">☀️ {t('themeLight')}</option>
        <option value="dark">🌙 {t('themeDark')}</option>
        <option value="system">🖥️ {t('themeSystem')}</option>
      </select>
    </div>
  )
}

function LoginScreen() {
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
    <div className="login-wrap">
      <div className="login-prefs">
        <Prefs />
      </div>
      <form className="card login-card" onSubmit={submit}>
        <div className="login-logo" aria-hidden="true">🛠️</div>
        <h1>{t('loginTitle')}</h1>
        <p className="muted">{t('loginHint')}</p>
        <label className="field">
          {t('username')}
          <input value={name} onChange={(e) => setName(e.target.value)} autoComplete="username" autoCapitalize="none" placeholder="admin" autoFocus />
        </label>
        <label className="field">
          {t('password')}
          <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" />
        </label>
        {error && <p className="error">{tError(error)}</p>}
        <button type="submit" className="btn primary block" disabled={busy || !name.trim() || !password}>
          {busy ? t('loggingIn') : t('login')}
        </button>
        <p className="muted small center">{t('demoLoginHint')}</p>
        <p className="muted small center">{t('classroomNote')}</p>
      </form>
    </div>
  )
}

export default function App() {
  const { account } = useAuth()
  if (!account) return <LoginScreen />
  return <AdminShell key={account.id} />
}

function AdminShell() {
  const { t } = useI18n()
  const { account, logout } = useAuth()
  const [tab, setTab] = useState<Tab>(readTab)
  useEffect(() => {
    const onHash = () => setTab(readTab())
    window.addEventListener('hashchange', onHash)
    return () => window.removeEventListener('hashchange', onHash)
  }, [])
  const tabs: { key: Tab; label: string; icon: string }[] = [
    { key: 'overview', label: t('tabOverview'), icon: '📊' },
    { key: 'stores', label: t('tabStores'), icon: '🏪' },
    { key: 'accounts', label: t('tabAccounts'), icon: '👥' },
  ]
  return (
    <div className="shell">
      <header className="topbar">
        <strong className="brand">{t('brand')}</strong>
        <nav className="nav">
          {tabs.map((x) => (
            <a key={x.key} href={`#${x.key}`} className={tab === x.key ? 'nav-item is-active' : 'nav-item'}>
              <span aria-hidden="true">{x.icon}</span> {x.label}
            </a>
          ))}
        </nav>
        <div className="topbar-right">
          <Prefs />
          <span className="who">👑 {account?.display_name}</span>
          <button type="button" className="btn ghost" onClick={() => logout()}>
            {t('logout')}
          </button>
        </div>
      </header>
      <main className="main">
        {tab === 'overview' && <OverviewPage />}
        {tab === 'stores' && <StoresPage />}
        {tab === 'accounts' && <AccountsPage myId={account?.id ?? 0} />}
      </main>
    </div>
  )
}
