import PastAvg from './PastAvg'
import RatingBadge from './RatingBadge'
import { lazy, Suspense, useEffect, useState } from 'react'
import { getCategories, getStores, type CrowdLevel, type Store } from './api'
import { hoursLine, stateLabel } from './hours'
import { useI18n } from './i18n'

// 地圖用到 Leaflet + MapLibre，比較大，所以切到「地圖」分頁時才載入（lazy）
const StoreMap = lazy(() => import('./StoreMap'))

interface Props {
  view: 'list' | 'map' // 底部分頁：列表 或 地圖（共用同一組搜尋 / 篩選條件）
  onSelectStore: (storeId: number) => void
}

export default function StoreList({ view: homeView, onSelectStore }: Props) {
  const { t, tError } = useI18n()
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
    // 條件一改就重新查詢；另外每 5 秒自動更新，讓等待時間保持最新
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
    <section className={homeView === 'map' ? 'map-tab' : undefined}>
      {homeView === 'list' && <h2>{t('whereLess')}</h2>}
      <p className="legend muted">
        <span><i className="dot dot-green" /> {t('legendGreen')}</span>
        <span><i className="dot dot-yellow" /> {t('legendYellow')}</span>
        <span><i className="dot dot-red" /> {t('legendRed')}</span>
        {homeView === 'map' && <span><i className="dot dot-closed" /> {t('legendClosed')}</span>}
      </p>
      {homeView === 'list' && <p className="muted small explain">{t('queueExplain')}</p>}
      <div className="filters">
        <input className="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder={t('searchPlaceholder')} />
        <div className="filter-row">
          <select value={category} onChange={(e) => setCategory(e.target.value)}>
            <option value="">{t('allCategories')}</option>
            {categories.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
          <select value={crowd} onChange={(e) => setCrowd(e.target.value as CrowdLevel | '')}>
            <option value="">{t('allCrowd')}</option>
            <option value="green">{t('crowdGreen')}</option>
            <option value="yellow">{t('crowdYellow')}</option>
            <option value="red">{t('crowdRed')}</option>
          </select>
          <select value={maxWait} onChange={(e) => setMaxWait(e.target.value ? Number(e.target.value) : '')}>
            <option value="">{t('anyWait')}</option>
            {[5, 10, 20].map((n) => (
              <option key={n} value={n}>
                {t('maxWait', { n })}
              </option>
            ))}
          </select>
        </div>
      </div>

      {loading && <p className="muted">{t('loading')}</p>}
      {error && <p className="error">{t('backendError', { msg: tError(error) })}</p>}
      {!loading && !error && stores.length === 0 && <p className="muted">{t('noMatch')}</p>}

      {homeView === 'map' && !loading && !error && (
        <Suspense fallback={<p className="muted">{t('loading')}</p>}>
          <StoreMap stores={stores} onSelectStore={onSelectStore} />
        </Suspense>
      )}

      {homeView === 'list' && stores.map((store) => (
        <button key={store.id} className="card store-card" onClick={() => onSelectStore(store.id)}>
          <div className="row">
            <div className="name-line">
              <span className={`dot dot-${store.open_now ? store.crowd_level : 'closed'}`} />
              <strong>{store.name}</strong>
              <span className="tag">{store.category}</span>
              <RatingBadge store={store} />
            </div>
            {store.open_now ? (
              <span className="wait-col">
                <span className={`wait wait-${store.crowd_level}`}>
                  {store.estimated_wait_minutes === 0 ? t('noWait') : t('aboutMin', { n: store.estimated_wait_minutes })}
                </span>
                <PastAvg store={store} />
              </span>
            ) : (
              <span className="badge closed">{stateLabel(store, t)}</span>
            )}
          </div>
          <div className="muted">📍 {store.building}</div>
          {store.has_hours && <div className="muted small hours-line">🕒 {hoursLine(store, t)}</div>}
          {store.open_now && (
            <div className="muted small">
              {t(`crowd.${store.crowd_level}`)}・
              {store.active_order_count > 0 ? t('queueLine', { n: store.active_order_count }) : t('queueEmpty')}
            </div>
          )}
        </button>
      ))}
    </section>
  )
}
