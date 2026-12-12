import { useEffect, useState } from 'react'
import { setStoreHours, type StoreAdmin } from './api'
import { useI18n } from './i18n'

const DAYS = ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun'] as const
type Day = (typeof DAYS)[number]
type Week = Record<Day, [string, string][]>

// <input type="time"> 沒有 24:00，所以「到午夜」用 00:00 表示（後端「結束比開始早 = 到隔天」，17:00–00:00 就是營業到午夜）
const toInput = (hm: string) => (hm === '24:00' ? '00:00' : hm)

function toWeek(hours: Record<string, string[][]> | null): Week {
  const week = {} as Week
  for (const day of DAYS) week[day] = (hours?.[day] ?? []).map(([a, b]) => [toInput(a), toInput(b)] as [string, string])
  return week
}

// 店家的營業時間：看 / 改每週的時間表。學生端的「營業中 / 休息中」、能不能下單、推薦都用這份時間。
// 管理員只能看（輸入框鎖住）。「暫停接單」是另一個臨時開關，在訂單看板右上角。
export default function HoursPage({ store, readOnly, onSaved }: { store: StoreAdmin; readOnly: boolean; onSaved: (s: StoreAdmin) => void }) {
  const { t, tError } = useI18n()
  const [week, setWeek] = useState<Week>(() => toWeek(store.opening_hours))
  const [note, setNote] = useState(store.hours_note)
  const [dirty, setDirty] = useState(false)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [saved, setSaved] = useState(false)

  // 沒有在編輯時，跟著後端最新的資料（例如換店家）
  useEffect(() => {
    if (!dirty) {
      setWeek(toWeek(store.opening_hours))
      setNote(store.hours_note)
    }
  }, [store.opening_hours, store.hours_note, store.id, dirty])

  const edit = (next: Week) => {
    setWeek(next)
    setDirty(true)
    setSaved(false)
  }
  const setRange = (day: Day, index: number, side: 0 | 1, value: string) =>
    edit({ ...week, [day]: week[day].map((r, i) => (i === index ? (side === 0 ? [value, r[1]] : [r[0], value]) : r)) })
  const addRange = (day: Day) => {
    const last = week[day][week[day].length - 1]
    // 新增的時段接在最後一段後面、預設 2 小時；不會產生空時段
    const start = last ? (last[1] === '00:00' ? '18:00' : last[1]) : '11:00'
    const [sh, sm] = start.split(':').map(Number)
    const endMin = Math.min(sh * 60 + sm + 120, 23 * 60 + 59)
    const end = last || endMin > sh * 60 + sm ? `${String(Math.floor(endMin / 60)).padStart(2, '0')}:${String(endMin % 60).padStart(2, '0')}` : '14:00'
    edit({ ...week, [day]: [...week[day], last ? [start, end] : ['11:00', '14:00']] })
  }
  const removeRange = (day: Day, index: number) => edit({ ...week, [day]: week[day].filter((_, i) => i !== index) })
  const copyFrom = (from: Day, to: Day[]) => {
    const next = { ...week }
    for (const day of to) next[day] = week[from].map((r) => [...r] as [string, string])
    edit(next)
  }

  const save = async (clear = false) => {
    setSaving(true)
    setError('')
    try {
      const saved = await setStoreHours(store.id, clear ? null : week, note)
      onSaved(saved)
      setDirty(false)
      setSaved(true)
      if (clear) setWeek(toWeek(null))
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setSaving(false)
    }
  }

  const status = store.open_now
    ? t('hoursStatusOpen')
    : store.closed_reason === 'paused'
      ? t('hoursStatusPaused')
      : t('hoursStatusClosed')

  return (
    <section className="hours-page">
      <h3 className="section-title">{t('hoursTitle')}</h3>
      <p className="muted">{readOnly ? t('hoursAdminHint') : t('hoursHint')}</p>
      <div className={`hours-status ${store.open_now ? 'is-open' : 'is-closed'}`}>
        <strong>{status}</strong>
        {!store.has_hours && <span> · {t('hoursNone')}</span>}
        <span className={`hours-badge ${store.hours_verified ? 'ok' : 'est'}`}>
          {store.hours_verified ? t('hoursVerified') : t('hoursEstimated')}
        </span>
      </div>
      {store.hours_source && <p className="muted small hours-src">{t('hoursSource')}：{store.hours_source}</p>}

      <table className="hours-editor">
        <tbody>
          {DAYS.map((day) => (
            <tr key={day}>
              <th>{t(`day.${day}`)}</th>
              <td>
                {week[day].length === 0 && <span className="muted">{t('hoursClosedDay')}</span>}
                {week[day].map(([a, b], i) => (
                  <span key={i} className="hours-range">
                    <input type="time" value={a} disabled={readOnly} onChange={(e) => setRange(day, i, 0, e.target.value)} />
                    <span>–</span>
                    <input type="time" value={b} disabled={readOnly} onChange={(e) => setRange(day, i, 1, e.target.value)} />
                    {a && b && b <= a && <span className="muted small" title={t('hoursOvernightHint')}>{b === '00:00' ? t('hoursToMidnight') : t('hoursNextDay')}</span>}
                    {!readOnly && (
                      <button type="button" className="icon-btn" aria-label={t('hoursRemove')} onClick={() => removeRange(day, i)}>
                        ✕
                      </button>
                    )}
                  </span>
                ))}
              </td>
              <td className="hours-actions">
                {!readOnly && (
                  <>
                    {week[day].length < 4 && (
                      <button type="button" className="link-btn" onClick={() => addRange(day)}>
                        ＋ {t('hoursAddRange')}
                      </button>
                    )}
                    {day === 'mon' && (
                      <button type="button" className="link-btn" onClick={() => copyFrom('mon', ['tue', 'wed', 'thu', 'fri'])}>
                        {t('hoursCopyWeekdays')}
                      </button>
                    )}
                  </>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>

      <label className="hours-note">
        <span className="muted">{t('hoursNote')}</span>
        <input type="text" value={note} maxLength={100} disabled={readOnly} onChange={(e) => { setNote(e.target.value); setDirty(true); setSaved(false) }} />
      </label>

      {error && <p className="error hours-error">{tError(error)}</p>}
      {!readOnly && (
        <div className="hours-buttons">
          <button className="primary" disabled={saving || !dirty} onClick={() => save(false)}>
            {saving ? t('saving') : t('hoursSave')}
          </button>
          <button type="button" className="secondary" disabled={saving} onClick={() => save(true)} title={t('hoursClearHint')}>
            {t('hoursClear')}
          </button>
          {saved && <span className="hours-saved">✓ {t('hoursSaved')}</span>}
        </div>
      )}
    </section>
  )
}
