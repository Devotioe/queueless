import { useState } from 'react'
import { useI18n, type Lang } from './i18n'

// 右上角的齒輪：打開一個小面板，目前只有「語言」設定
export default function Settings() {
  const { lang, setLang, t } = useI18n()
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
          <button className="settings-close" onClick={() => setOpen(false)}>
            {t('close')}
          </button>
        </div>
      )}
    </div>
  )
}
