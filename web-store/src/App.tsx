import { useEffect, useState } from 'react'
import OrderBoard from './OrderBoard'
import { getStores, type Store } from './api'

// 目前沒有登入：店家先從下拉選單選「我是哪一家店」，選擇會記在瀏覽器裡
const STORE_KEY = 'queueless.storeId'

export default function App() {
  const [stores, setStores] = useState<Store[]>([])
  const [storeId, setStoreId] = useState<number | null>(() => {
    const saved = localStorage.getItem(STORE_KEY)
    return saved ? Number(saved) : null
  })
  const [error, setError] = useState('')

  useEffect(() => {
    // 每 5 秒更新一次店家資料：學生剛回報 / 預購後，「學生看到：約 N 分鐘」才會跟著變
    const load = () =>
      getStores()
        .then((data) => {
          setStores(data)
          setError('')
        })
        .catch((e: Error) => setError(e.message))
    load()
    const timer = setInterval(load, 5_000)
    return () => clearInterval(timer)
  }, [])

  const selectStore = (id: number | null) => {
    setStoreId(id)
    if (id === null) localStorage.removeItem(STORE_KEY)
    else localStorage.setItem(STORE_KEY, String(id))
  }

  const store = stores.find((s) => s.id === storeId)

  return (
    <div className="app">
      <header className="topbar">
        <strong>🍱 Queueless 店家後台</strong>
        <select value={storeId ?? ''} onChange={(e) => selectStore(e.target.value ? Number(e.target.value) : null)}>
          <option value="">— 選擇店家 —</option>
          {stores.map((s) => (
            <option key={s.id} value={s.id}>
              {s.name}
            </option>
          ))}
        </select>
      </header>

      {error && <p className="error">無法連到後端：{error}</p>}
      {!store && !error && <p className="hint">請先在右上角選擇你的店家。</p>}
      {store && (
        <OrderBoard
          key={store.id}
          store={store}
          onStoreChange={(updated) => setStores((prev) => prev.map((s) => (s.id === updated.id ? updated : s)))}
        />
      )}
    </div>
  )
}
