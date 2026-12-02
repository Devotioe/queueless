import { useCallback, useEffect, useState } from 'react'
import ReportForm from './ReportForm'
import PreorderSection from './PreorderSection'
import { CROWD_LABEL, getStore, minutesAgo, SOURCE_LABEL, type StoreDetail } from './api'

interface Props {
  storeId: number
  studentId: string
  onStudentIdChange: (id: string) => void
  onBack: () => void
  onOrdered: (orderId: number) => void
}

export default function StoreDetailPage({ storeId, studentId, onStudentIdChange, onBack, onOrdered }: Props) {
  const [store, setStore] = useState<StoreDetail | null>(null)
  const [error, setError] = useState('')

  const load = useCallback(
    () =>
      getStore(storeId)
        .then((data) => {
          setStore(data)
          setError('')
        })
        .catch((e: Error) => setError(e.message)),
    [storeId],
  )

  useEffect(() => {
    load()
    const timer = setInterval(load, 5_000)
    return () => clearInterval(timer)
  }, [load])

  return (
    <section>
      <button className="link" onClick={onBack}>
        ← 回店家列表
      </button>
      {error && <p className="error">{error}</p>}
      {store && (
        <>
          <h2>{store.name}</h2>
          <p className="muted">
            📍 {store.building}・{store.category}
            {store.tags.length > 0 && `・${store.tags.join('、')}`}
          </p>

          <div className={`card status-card status-${store.is_open ? (store.wait_source === 'none' ? 'unknown' : store.crowd_level) : 'closed'}`}>
            {store.is_open && store.wait_source === 'none' ? (
              <>
                <div className="big">尚無資料</div>
                <div>還沒有人回報，你可以當第一個！</div>
              </>
            ) : store.is_open ? (
              <>
                <div className="big">約 {store.estimated_wait_minutes} 分鐘</div>
                <div>
                  {CROWD_LABEL[store.crowd_level]}・{SOURCE_LABEL[store.wait_source]}
                  {store.pending_order_count > 0 && `・${store.pending_order_count} 張預購單製作中`}
                </div>
              </>
            ) : (
              <div className="big">休息中</div>
            )}
          </div>

          <ReportForm storeId={store.id} studentId={studentId} onStudentIdChange={onStudentIdChange} onReported={load} />

          <div className="card">
            <h3>同學最近的回報</h3>
            {store.recent_reports.length === 0 && <p className="muted">還沒有人回報，當第一個吧！（上面的表單，10 秒就好）</p>}
            <ul className="reports">
              {store.recent_reports.map((r) => (
                <li key={r.id} className="row">
                  <span>
                    {r.queue_length !== null && `排 ${r.queue_length} 人`}
                    {r.queue_length !== null && r.wait_minutes !== null && '・'}
                    {r.wait_minutes !== null && `等 ${r.wait_minutes} 分`}
                    {r.ticket_number && `・號碼 ${r.ticket_number}`}
                  </span>
                  <span className="muted">{minutesAgo(r.created_at)}</span>
                </li>
              ))}
            </ul>
          </div>

          <PreorderSection store={store} studentId={studentId} onStudentIdChange={onStudentIdChange} onOrdered={onOrdered} />
        </>
      )}
    </section>
  )
}
