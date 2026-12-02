import { useState } from 'react'
import { CROWD_LABEL, setStoreCrowd, SOURCE_LABEL, type Store } from './api'

interface Props {
  store: Store
  onStoreChange: (store: Store) => void
}

// 店家手動設定「現在大約要等幾分鐘」。設定後 30 分鐘內，學生端會優先看到店家的數字。
const PRESETS = [0, 5, 10, 15, 20, 30]

export default function CrowdControl({ store, onStoreChange }: Props) {
  const [custom, setCustom] = useState('')
  const [error, setError] = useState('')

  const save = async (minutes: number | null) => {
    setError('')
    try {
      onStoreChange(await setStoreCrowd(store.id, minutes))
      setCustom('')
    } catch (e) {
      setError((e as Error).message)
    }
  }

  return (
    <div className={`crowd-panel crowd-${store.crowd_level}`}>
      <div>
        <div className="crowd-now">
          學生看到：{store.wait_source === 'none' ? '尚無資料' : `約 ${store.estimated_wait_minutes} 分鐘・${CROWD_LABEL[store.crowd_level]}`}
        </div>
        <div className="muted">
          來源：{SOURCE_LABEL[store.wait_source]}・近期 {store.recent_report_count} 筆學生回報
        </div>
      </div>
      <div className="crowd-actions">
        <span>現場大約要等：</span>
        {PRESETS.map((m) => (
          <button key={m} className="preset" onClick={() => save(m)}>
            {m} 分
          </button>
        ))}
        <input type="number" min={0} max={180} value={custom} onChange={(e) => setCustom(e.target.value)} placeholder="自訂" />
        <button className="preset" disabled={custom === ''} onClick={() => save(Number(custom))}>
          設定
        </button>
        <button className="preset clear" onClick={() => save(null)}>
          清除（改用學生回報）
        </button>
      </div>
      {error && <p className="error">{error}</p>}
    </div>
  )
}
