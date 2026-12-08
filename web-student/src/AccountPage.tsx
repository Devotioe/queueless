import { normalizePhone } from './api'
import { AUTH_ENABLED, signIn, signOut, useUser } from './auth'
import { useI18n } from './i18n'

interface Props {
  name: string
  phone: string
  onNameChange: (name: string) => void
  onPhoneChange: (phone: string) => void
  onClear: () => void
  onBack: () => void
}

// 帳號：點餐和查點數用的姓名、手機。可以改，也可以整筆清除。
// 啟用登入時改成顯示登入的政大帳號，並可登入 / 登出。
export default function AccountPage({ name, phone, onNameChange, onPhoneChange, onClear, onBack }: Props) {
  const { t } = useI18n()
  const user = useUser()
  const hasAnything = Boolean(name.trim() || phone.trim())
  if (AUTH_ENABLED) {
    return (
      <section>
        <button className="link" onClick={onBack}>
          {t('back')}
        </button>
        <h2>{t('accountTitle')}</h2>
        {user ? (
          <>
            <div className="card">
              <strong>{user.name}</strong>
              <div className="muted">{user.email}</div>
            </div>
            <p className="muted small">{t('accountSignedInHint')}</p>
            <button type="button" className="skip" onClick={() => signOut()}>
              {t('signOut')}
            </button>
          </>
        ) : (
          <>
            <p className="muted small">{t('signInForAccount')}</p>
            <button type="button" className="primary" onClick={() => signIn()}>
              {t('signIn')}
            </button>
          </>
        )}
        <p className="muted small">{t('settingsHint')}</p>
      </section>
    )
  }
  return (
    <section>
      <button className="link" onClick={onBack}>
        {t('back')}
      </button>
      <h2>{t('accountTitle')}</h2>
      <p className="muted small">{t('accountHint')}</p>
      <div className="grid2">
        <label className="field">
          {t('name')}
          <input value={name} onChange={(e) => onNameChange(e.target.value)} placeholder={t('namePlaceholder')} maxLength={30} />
        </label>
        <label className="field">
          {t('phone')}
          <input
            value={phone}
            onChange={(e) => onPhoneChange(e.target.value)}
            placeholder={t('phonePlaceholder')}
            inputMode="tel"
            autoComplete="tel"
            maxLength={20}
          />
        </label>
      </div>
      {phone.trim() && !normalizePhone(phone) && <p className="error">{t('phoneInvalid')}</p>}
      <p className="muted small">{t('settingsHint')}</p>
      <button type="button" className="skip" disabled={!hasAnything} onClick={onClear}>
        {t('clearAccount')}
      </button>
    </section>
  )
}
