import { useState } from 'react'
import { useI18n, type Lang } from './i18n'
import { useTheme, type ThemePref } from './theme'

// 右上角的齒輪：打開一個小面板，可設定語言和外觀（淺色 / 暗色 / 跟隨系統）
export default function Settings() {
  const { lang, setLang, t } = useI18n()
  const { pref, setPref } = useTheme()
  const [open, setOpen] = useState(false)
  const languages: { value: Lang; label: string }[] = [
    { value: 'zh-TW', label: '繁體中文' },
    { value: 'en', label: 'English' },
  ]
  const themes: { value: ThemePref; label: string }[] = [
    { value: 'light', label: t('themeLight') },
    { value: 'dark', label: t('themeDark') },
    { value: 'system', label: t('themeSystem') },
  ]
  return (
    <div className="settings">
      <button className="gear" aria-label={t('settings')} title={t('settings')} onClick={() => setOpen(!open)}>
        ⚙️
      </button>
      {open && (
        <div className="settings-panel" role="dialog" aria-label={t('settings')}>
          <div className="settings-title">{t('language')}</div>
          {languages.map((o) => (
            <label key={o.value} className="settings-option">
              <input type="radio" name="lang" checked={lang === o.value} onChange={() => setLang(o.value)} />
              {o.label}
            </label>
          ))}
          <div className="settings-title settings-title-gap">{t('appearance')}</div>
          {themes.map((o) => (
            <label key={o.value} className="settings-option">
              <input type="radio" name="theme" checked={pref === o.value} onChange={() => setPref(o.value)} />
              {o.label}
            </label>
          ))}
          <button className="settings-close" onClick={() => setOpen(false)}>
            {t('close')}
          </button>
        </div>
      )}
    </div>
  )
}
