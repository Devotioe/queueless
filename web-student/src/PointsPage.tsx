import { useEffect, useState } from 'react'
import { formatTime, getPoints, type PointsSummary } from './api'

interface Props {
  studentId: string
  onStudentIdChange: (id: string) => void
  onBack: () => void
}

const REASON_LABEL: Record<string, string> = { queue_report: '回報排隊' }

export default function PointsPage({ studentId, onStudentIdChange, onBack }: Props) {
  const [summary, setSummary] = useState<PointsSummary | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    const id = studentId.trim()
    if (!id) {
      setSummary(null)
      return
    }
    const timer = setTimeout(() => {
      getPoints(id)
        .then((data) => {
          setSummary(data)
          setError('')
        })
        .catch((e: Error) => setError(e.message))
    }, 300)
    return () => clearTimeout(timer)
  }, [studentId])

  return (
    <section>
      <button className="link" onClick={onBack}>
        ← 回店家列表
      </button>
      <h2>⭐ 我的點數</h2>
      <label className="field">
        學號
        <input value={studentId} onChange={(e) => onStudentIdChange(e.target.value)} placeholder="例如 114ZU1017" maxLength={30} />
      </label>
      <p className="muted small">之後會改成用學校 Google 帳號登入。</p>
      {error && <p className="error">{error}</p>}
      {summary && (
        <>
          <div className="card status-card status-green">
            <div className="big">{summary.balance} 點</div>
            <div>
              可折抵 NT${summary.discount_ntd}（每 {summary.points_per_discount} 點折 NT${summary.discount_unit_ntd}）
            </div>
          </div>
          <div className="card">
            <h3>最近紀錄</h3>
            {summary.history.length === 0 && <p className="muted">還沒有點數，去回報排隊狀況吧！</p>}
            <ul className="reports">
              {summary.history.map((h, i) => (
                <li key={i} className="row">
                  <span>{REASON_LABEL[h.reason] ?? h.reason}</span>
                  <span>
                    {h.delta > 0 ? `+${h.delta}` : h.delta}　<span className="muted">{formatTime(h.created_at)}</span>
                  </span>
                </li>
              ))}
            </ul>
          </div>
        </>
      )}
    </section>
  )
}
