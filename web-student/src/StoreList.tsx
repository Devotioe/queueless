import { lazy, Suspense, useEffect, useState } from 'react'
import { formatNumber, getCategories, getStores, type CrowdLevel, type Store } from './api'
import { useI18n } from './i18n'
import { isFinishedOrder, type MyOrder } from './App'

// 地圖用到 Leaflet，比較大，所以切到「地圖」時才載入（lazy）
const StoreMap = lazy(() => import('./StoreMap'))

type HomeView = 'list' | 'map'
const HOME_VIEW_KEY = 'queueless.studentHomeView'

function initialHomeView(): HomeView {
  if (window.location.hash === '#map') return 'map'
  try {
    return sessionStorage.getItem(HOME_VIEW_KEY) === 'map' ? 'map' : 'list'
  } catch {
    return 'list'
  }
}

interface Props {
  myOrders: MyOrder[]
  onSelectStore: (storeId: number) => void
  onSelectOrder: (orderId: number) => void
}

export default function StoreList({ myOrders, onSelectStore, onSelectOrder }: Props) {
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
  // 列表 / 地圖 切換（記在 sessionStorage；網址 #map 也會直接開地圖）
  const [homeView, setHomeView] = useState<HomeView>(initialHomeView)
  const changeHomeView = (v: HomeView) => {
    setHomeView(v)
    try {
      sessionStorage.setItem(HOME_VIEW_KEY, v)
    } catch {
      // 無痕模式等情況不能寫入也沒關係
    }
    const url = window.location.pathname + window.location.search + (v === 'map' ? '#map' : '')
    window.history.replaceState(null, '', url)
  }

  const activeOrders = myOrders.filter((o) => !isFinishedOrder(o))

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
    <section>
      {activeOrders.length > 0 && (
        <div className="card">
          <h3>{t('myOrders')}</h3>
          <div className="chips">
            {activeOrders.map((o) => (
              <button key={o.id} className="chip" onClick={() => onSelectOrder(o.id)}>
                {o.store} {formatNumber(o.number)}
              </button>
            ))}
          </div>
        </div>
      )}

      <h2>{t('whereLess')}</h2>
      <p className="legend muted">
        <span><i className="dot dot-green" /> {t('legendGreen')}</span>
        <span><i className="dot dot-yellow" /> {t('legendYellow')}</span>
        <span><i className="dot dot-red" /> {t('legendRed')}</span>
        {homeView === 'map' && <span><i className="dot dot-closed" /> {t('legendClosed')}</span>}
      </p>
      <p className="muted small explain">{t('queueExplain')}</p>
      <div className="view-toggle" role="tablist" aria-label={t('mapLabel')}>
        <button type="button" role="tab" aria-selected={homeView === 'list'} className={homeView === 'list' ? 'is-on' : ''} onClick={() => changeHomeView('list')}>
          {t('viewList')}
        </button>
        <button type="button" role="tab" aria-selected={homeView === 'map'} className={homeView === 'map' ? 'is-on' : ''} onClick={() => changeHomeView('map')}>
          {t('viewMap')}
        </button>
      </div>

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
              <span className={`dot dot-${store.is_open ? store.crowd_level : 'closed'}`} />
              <strong>{store.name}</strong>
              <span className="tag">{store.category}</span>
            </div>
            {store.is_open ? (
              <span className={`wait wait-${store.crowd_level}`}>
                {store.estimated_wait_minutes === 0 ? t('noWait') : t('aboutMin', { n: store.estimated_wait_minutes })}
              </span>
            ) : (
              <span className="badge closed">{t('closed')}</span>
            )}
          </div>
          <div className="muted">📍 {store.building}</div>
          {store.is_open && (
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
