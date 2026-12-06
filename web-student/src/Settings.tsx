import { useState } from 'react'
import { AUTH_ENABLED, signIn, signOut, useUser } from './auth'
import { useI18n, type Lang } from './i18n'

// 右上角的齒輪：打開一個小面板，有「語言」設定；啟用登入時還有「帳號」（登入 / 登出）
export default function Settings() {
  const { lang, setLang, t } = useI18n()
  const user = useUser()
  const [open, setOpen] = useState(false)
  const options: { value: Lang; label: string }[] = [
    { value: 'zh-TW', label: '繁體中文' },
    { value: 'en', label: 'English' },
  ]
  return (
    <div className="settings">
      <button className="gear" aria-label={t('settings')} title={t('settings')} onClick={() => setOpen(!open)}>
        ⚙️
      </button>
      {open && (
        <div className="settings-panel" role="dialog" aria-label={t('settings')}>
          <div className="settings-title">{t('language')}</div>
          {options.map((o) => (
            <label key={o.value} className="settings-option">
              <input type="radio" name="lang" checked={lang === o.value} onChange={() => setLang(o.value)} />
              {o.label}
            </label>
          ))}
          {AUTH_ENABLED && (
            <>
              <div className="settings-title">{t('account')}</div>
              {user && <div className="settings-option">{user.email}</div>}
              <button className="settings-close" onClick={() => (user ? signOut() : signIn())}>
                {user ? t('signOut') : t('signIn')}
              </button>
            </>
          )}
          <button className="settings-close" onClick={() => setOpen(false)}>
            {t('close')}
          </button>
        </div>
      )}
    </div>
  )
}
