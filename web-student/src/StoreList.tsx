import { useEffect, useState } from 'react'
import { CROWD_LABEL, getCategories, getStores, minutesAgo, SOURCE_LABEL, type CrowdLevel, type Store } from './api'

interface Props {
  myOrders: number[]
  onSelectStore: (storeId: number) => void
  onSelectOrder: (orderId: number) => void
}

export default function StoreList({ myOrders, onSelectStore, onSelectOrder }: Props) {
  const [stores, setStores] = useState<Store[]>([])
  const [categories, setCategories] = useState<string[]>([])
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)

  // 搜尋與篩選條件
  const [q, setQ] = useState('')
  const [category, setCategory] = useState('')
  const [crowd, setCrowd] = useState<CrowdLevel | ''>('')
  const [maxWait, setMaxWait] = useState<number | ''>('')

  useEffect(() => {
    getCategories().then(setCategories).catch(() => {})
  }, [])

  useEffect(() => {
    // 條件一改就重新查詢；另外每 5 秒自動更新，讓擁擠程度保持最新
    const load = () =>
      getStores({ q, category, crowd, max_wait: maxWait })
        .then((data) => {
          setStores(data)
          setError('')
        })
        .catch((e: Error) => setError(e.message))
        .finally(() => setLoading(false))
    const debounce = setTimeout(load, 250) // 打字時等 0.25 秒再查，避免每打一個字就送一次請求
    const timer = setInterval(load, 5_000)
    return () => {
      clearTimeout(debounce)
      clearInterval(timer) // 離開畫面或條件改變時，清掉舊的計時器
    }
  }, [q, category, crowd, maxWait])

  return (
    <section>
      {myOrders.length > 0 && (
        <div className="card">
          <h3>我的預購單</h3>
          <div className="chips">
            {myOrders.map((id) => (
              <button key={id} className="chip" onClick={() => onSelectOrder(id)}>
                #{id}
              </button>
            ))}
          </div>
        </div>
      )}

      <h2>現在哪裡人少？</h2>
      <p className="legend muted">
        <span><i className="dot dot-green" /> 少於 10 分</span>
        <span><i className="dot dot-yellow" /> 10–20 分</span>
        <span><i className="dot dot-red" /> 超過 20 分</span>
      </p>
      <div className="filters">
        <input className="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="🔍 搜尋店名、類別、建築…" />
        <div className="filter-row">
          <select value={category} onChange={(e) => setCategory(e.target.value)}>
            <option value="">全部類別</option>
            {categories.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
          <select value={crowd} onChange={(e) => setCrowd(e.target.value as CrowdLevel | '')}>
            <option value="">全部擁擠度</option>
            <option value="green">🟢 人少</option>
            <option value="yellow">🟡 普通</option>
            <option value="red">🔴 很擠</option>
          </select>
          <select value={maxWait} onChange={(e) => setMaxWait(e.target.value ? Number(e.target.value) : '')}>
            <option value="">不限等待</option>
            <option value="5">≤ 5 分</option>
            <option value="10">≤ 10 分</option>
            <option value="20">≤ 20 分</option>
          </select>
        </div>
      </div>

      {loading && <p className="muted">載入中…</p>}
      {error && <p className="error">無法連到後端：{error}</p>}
      {!loading && !error && stores.length === 0 && <p className="muted">沒有符合條件的店家</p>}

      {stores.map((store) => (
        <button key={store.id} className="card store-card" onClick={() => onSelectStore(store.id)}>
          <div className="row">
            <div className="name-line">
              <span className={`dot dot-${store.is_open ? (store.wait_source === 'none' ? 'unknown' : store.crowd_level) : 'closed'}`} />
              <strong>{store.name}</strong>
              <span className="tag">{store.category}</span>
            </div>
            {store.is_open ? (
              store.wait_source === 'none' ? (
                <span className="wait wait-none">尚無資料</span>
              ) : (
                <span className={`wait wait-${store.crowd_level}`}>約 {store.estimated_wait_minutes} 分</span>
              )
            ) : (
              <span className="badge closed">休息中</span>
            )}
          </div>
          <div className="muted">📍 {store.building}</div>
          {store.is_open && store.wait_source === 'none' && (
            <div className="muted small">還沒有人回報，點進來當第一個回報的人 ➜</div>
          )}
          {store.is_open && store.wait_source !== 'none' && (
            <div className="muted small">
              {CROWD_LABEL[store.crowd_level]}・{SOURCE_LABEL[store.wait_source]}
              {store.recent_report_count > 0 && `（${store.recent_report_count} 筆回報`}
              {store.last_report_at && store.recent_report_count > 0 && `，最新 ${minutesAgo(store.last_report_at)}`}
              {store.recent_report_count > 0 && '）'}
            </div>
          )}
        </button>
      ))}
    </section>
  )
}
