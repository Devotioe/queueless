import type { Store } from './api'
import { DAY_KEYS, hoursLine, rangesText, stateLabel, todayIndex } from './hours'
import { useI18n } from './i18n'

// 把來源文字裡的網址變成連結（來源欄可能是「政大總務處… https://…」這種混合字串）
function linkify(text: string) {
  return text.split(/(https?:\/\/[^\s、，（）]+)/g).map((part, i) =>
    /^https?:\/\//.test(part) ? (
      <a key={i} href={part} target="_blank" rel="noreferrer">
        {part.replace(/^https?:\/\/(www\.)?/, '').slice(0, 42)}
      </a>
    ) : (
      <span key={i}>{part}</span>
    ),
  )
}

// 店家頁的「營業時間」卡片：預設收合，只顯示一行摘要（營業中 / 休息中 + 今天的營業時間）；
// 點「▸ 營業時間」才展開每週時間表（今天標起來）+ 查證狀態與來源
export default function HoursCard({ store }: { store: Store }) {
  const { t } = useI18n()
  if (!store.has_hours || !store.opening_hours) return null
  const today = todayIndex(store)
  const summary = store.open_now
    ? `${stateLabel(store, t)}・${hoursLine(store, t)}`
    : `${stateLabel(store, t)}${hoursLine(store, t) ? '・' + hoursLine(store, t) : ''}`
  return (
    <details key={store.id} className="card hours-card hours-collapse">
      <summary className="hours-summary">
        <span className="hours-summary-title">{t('weeklyHours')}</span>
        <span className="muted small hours-summary-line">{summary}</span>
      </summary>
      <div className="row hours-detail-head">
        <span />
        <span className={`badge ${store.hours_verified ? 'hours-ok' : 'hours-est'}`}>
          {store.hours_verified ? t('hoursVerified') : t('hoursEstimated')}
        </span>
      </div>
      <table className="hours-table">
        <tbody>
          {DAY_KEYS.map((day, index) => {
            const ranges = store.opening_hours?.[day] ?? []
            return (
              <tr key={day} className={`${index === today ? 'hours-today' : ''} ${ranges.length === 0 ? 'hours-off' : ''}`}>
                <th>{t(`day.${day}`)}</th>
                <td>{rangesText(ranges, t)}</td>
              </tr>
            )
          })}
        </tbody>
      </table>
      {store.hours_note && <p className="muted small">{store.hours_note}</p>}
      {store.hours_source && (
        <details className="muted small hours-source">
          <summary>{t('hoursSource')}</summary>
          <p>{linkify(store.hours_source)}</p>
        </details>
      )}
    </details>
  )
}
