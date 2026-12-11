import { formatPhone, normalizePhone } from './api'
import { useI18n, type Lang } from './i18n'
import { hrefs, navigate } from './route'
import { useTheme, type ThemePref } from './theme'

interface Props {
  name: string
  phone: string
  activeOrderCount: number
}

function Chevron() {
  return (
    <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="m9 6 6 6-6 6" />
    </svg>
  )
}

// 「我的」：帳號、點數、訂單，加上設定（語言、外觀）。原本在頂部的 ☰ 和 ⚙️ 都收在這裡。
export default function ProfilePage({ name, phone, activeOrderCount }: Props) {
  const { t, lang, setLang } = useI18n()
  const { pref, setPref } = useTheme()
  const normalized = normalizePhone(phone)
  const hasAccount = Boolean(name.trim() || normalized)
  const languages: { value: Lang; label: string }[] = [
    { value: 'zh-TW', label: '繁體中文' },
    { value: 'en', label: 'English' },
  ]
  const themes: { value: ThemePref; label: string }[] = [
    { value: 'light', label: t('themeLight') },
    { value: 'dark', label: t('themeDark') },
    { value: 'system', label: t('themeSystem') },
  ]
  const initial = name.trim().slice(0, 1)

  return (
    <section>
      <div className="card profile-head">
        <span className="avatar" aria-hidden="true">
          {initial || (
            <svg viewBox="0 0 24 24" width="26" height="26" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
              <circle cx="12" cy="8.2" r="3.7" />
              <path d="M4.6 20.2c.9-3.8 3.8-5.7 7.4-5.7s6.5 1.9 7.4 5.7" />
            </svg>
          )}
        </span>
        <div>
          <strong className="profile-name">{hasAccount ? name.trim() || t('account') : t('meGuest')}</strong>
          <div className="muted small">{normalized ? formatPhone(normalized) : t('meGuestHint')}</div>
        </div>
        {!hasAccount && (
          <button type="button" className="primary profile-login" onClick={() => navigate(hrefs.login('me'))}>
            {t('loginOrRegister')}
          </button>
        )}
      </div>

      <div className="card list-card">
        <button type="button" className="list-row" onClick={() => navigate(hrefs.account)}>
          <span>{t('account')}</span>
          <Chevron />
        </button>
        <button type="button" className="list-row" onClick={() => navigate(hrefs.preferences)}>
          <span>{t('prefMenu')}</span>
          <Chevron />
        </button>
        <button type="button" className="list-row" onClick={() => navigate(hrefs.points)}>
          <span>{t('pointsMenu')}</span>
          <Chevron />
        </button>
        <button type="button" className="list-row" onClick={() => navigate(hrefs.orders)}>
          <span>
            {t('ordersMenu')}
            {activeOrderCount > 0 && <span className="row-badge">{t('meActiveOrders', { n: activeOrderCount })}</span>}
          </span>
          <Chevron />
        </button>
      </div>

      <h3 className="profile-section">{t('meSettings')}</h3>
      <div className="card">
        <div className="settings-title">{t('language')}</div>
        <div className="segmented" role="radiogroup" aria-label={t('language')}>
          {languages.map((o) => (
            <button key={o.value} type="button" role="radio" aria-checked={lang === o.value} className={lang === o.value ? 'is-on' : ''} onClick={() => setLang(o.value)}>
              {o.label}
            </button>
          ))}
        </div>
        <div className="settings-title settings-title-gap">{t('appearance')}</div>
        <div className="segmented" role="radiogroup" aria-label={t('appearance')}>
          {themes.map((o) => (
            <button key={o.value} type="button" role="radio" aria-checked={pref === o.value} className={pref === o.value ? 'is-on' : ''} onClick={() => setPref(o.value)}>
              {o.label}
            </button>
          ))}
        </div>
      </div>
    </section>
  )
}
