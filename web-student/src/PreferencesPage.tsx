import { useEffect, useState } from 'react'
import { deletePreferences, getPreferences, putPreferences, type Preferences } from './api'
import { useAuth } from './auth'
import { useI18n } from './i18n'
import { hrefs, navigate } from './route'
import PreferenceFields, { EMPTY_PREFS, PREF_STEPS } from './PreferenceFields'

interface Props {
  onBack: () => void
}

// 「我的 → 口味偏好」：四個問題排在同一頁，改完按儲存。
export default function PreferencesPage({ onBack }: Props) {
  const { t, tError } = useI18n()
  const { account } = useAuth()
  const [value, setValue] = useState<Preferences>(EMPTY_PREFS)
  const [loaded, setLoaded] = useState(false)
  const [msg, setMsg] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    if (!account) return
    getPreferences()
      .then((p) => {
        setValue({ categories: p.categories, budget: p.budget, walk_minutes: p.walk_minutes, diet: p.diet })
        setLoaded(true)
      })
      .catch((e: Error) => setError(e.message))
  }, [account])

  const change = (next: Preferences) => {
    setValue(next)
    setMsg('')
  }

  const run = async (fn: () => Promise<void>) => {
    setBusy(true)
    setMsg('')
    setError('')
    try {
      await fn()
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <section>
      <button className="link" onClick={onBack}>
        {t('backToMe')}
      </button>
      <h2>{t('prefTitle')}</h2>
      {!account ? (
        <>
          <p className="muted">{t('needLogin')}</p>
          <button type="button" className="primary" onClick={() => navigate(hrefs.login('me/preferences'))}>
            {t('loginOrRegister')}
          </button>
        </>
      ) : (
        <>
          <p className="muted small">{t('prefIntro')}</p>
          {loaded &&
            PREF_STEPS.map((step) => (
              <div key={step} className="card">
                <PreferenceFields step={step} value={value} onChange={change} />
              </div>
            ))}
          {error && <p className="error">{tError(error)}</p>}
          {msg && <p className="success">{msg}</p>}
          <button
            type="button"
            className="primary"
            disabled={busy || !loaded}
            onClick={() =>
              run(async () => {
                await putPreferences(value)
                setMsg(t('prefSaved'))
              })
            }
          >
            {t('prefSave')}
          </button>
          <button
            type="button"
            className="skip"
            disabled={busy || !loaded}
            onClick={() =>
              run(async () => {
                await deletePreferences()
                setValue(EMPTY_PREFS)
                setMsg(t('prefCleared'))
              })
            }
          >
            {t('prefClear')}
          </button>
        </>
      )}
    </section>
  )
}
