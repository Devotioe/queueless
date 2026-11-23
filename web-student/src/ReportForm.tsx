import { useState } from 'react'
import { createReport } from './api'

interface Props {
  storeId: number
  studentId: string
  onStudentIdChange: (id: string) => void
  onReported: () => void
}

// 「10 秒回報」：填排隊人數或等待分鐘（擇一即可），號碼牌選填
export default function ReportForm({ storeId, studentId, onStudentIdChange, onReported }: Props) {
  const [queueLength, setQueueLength] = useState('')
  const [waitMinutes, setWaitMinutes] = useState('')
  const [ticket, setTicket] = useState('')
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  const canSubmit = studentId.trim() && (queueLength !== '' || waitMinutes !== '') && !submitting

  const submit = async () => {
    setError('')
    setMessage('')
    setSubmitting(true)
    try {
      const result = await createReport(storeId, {
        student_id: studentId.trim(),
        queue_length: queueLength === '' ? undefined : Number(queueLength),
        wait_minutes: waitMinutes === '' ? undefined : Number(waitMinutes),
        ticket_number: ticket.trim() || undefined,
      })
      setMessage(`${result.message}（目前 ${result.points_balance} 點）`)
      setQueueLength('')
      setWaitMinutes('')
      setTicket('')
      onReported() // 通知上一層重新抓資料，畫面上的等待時間會更新
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="card form">
      <h3>📣 回報排隊狀況（賺點數）</h3>
      <div className="grid2">
        <label>
          排隊人數
          <input type="number" min={0} inputMode="numeric" value={queueLength} onChange={(e) => setQueueLength(e.target.value)} placeholder="例如 12" />
        </label>
        <label>
          或還要等幾分鐘
          <input type="number" min={0} inputMode="numeric" value={waitMinutes} onChange={(e) => setWaitMinutes(e.target.value)} placeholder="例如 8" />
        </label>
        <label>
          號碼牌（選填）
          <input value={ticket} onChange={(e) => setTicket(e.target.value)} placeholder="例如 A23" maxLength={20} />
        </label>
        <label>
          學號
          <input value={studentId} onChange={(e) => onStudentIdChange(e.target.value)} placeholder="例如 114ZU1017" maxLength={30} />
        </label>
      </div>
      {message && <p className="success">{message}</p>}
      {error && <p className="error">{error}</p>}
      <button className="primary" disabled={!canSubmit} onClick={submit}>
        {submitting ? '送出中…' : '送出回報'}
      </button>
    </div>
  )
}
