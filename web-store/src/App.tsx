import { useCallback, useEffect, useState } from 'react'
import CallingScreen from './CallingScreen'
import CostsPage from './CostsPage'
import CounterPage from './CounterPage'
import OrderBoard from './OrderBoard'
import ReportsPage from './ReportsPage'
import Settings from './Settings'
import StorePanel from './StorePanel'
import { getMyStores, getStoreAdmin, getStores, type Store, type StoreAdmin } from './api'
import { AUTH_ENABLED, signIn, useUser } from './auth'
import { useI18n } from './i18n'

// 店家從下拉選單選「我是哪一家店」，選擇會記在瀏覽器裡。
// 沒啟用登入時可以選任何一家；啟用登入時只列出自己是店長的店（叫號螢幕不用登入，方便投影）
const STORE_KEY = 'queueless.storeId'

// 畫面用網址的 # 切換（#counter / #board / #calling / #reports / #costs），重新整理也會留在同一個畫面，
// 叫號螢幕可以直接在另一個視窗開 http://localhost:5174/#calling 投影出來
type Tab = 'counter' | 'board' | 'calling' | 'reports' | 'costs'
const readTab = (): Tab => {
  const hash = window.location.hash.replace('#', '')
  return hash === 'counter' || hash === 'calling' || hash === 'reports' || hash === 'costs' ? hash : 'board'
}

export default function App() {
  const { t, tError } = useI18n()
  const user = useUser()
  const userEmail = user?.email
  const [stores, setStores] = useState<Store[] | null>(null) // null = 還在載入
  const [storeId, setStoreId] = useState<number | null>(() => {
    // 網址可以直接指定店家，例如 http://localhost:5174/?store=6#calling（投影叫號螢幕時很方便）
    const fromUrl = new URLSearchParams(window.location.search).get('store')
    if (fromUrl && /^\d+$/.test(fromUrl)) {
      localStorage.setItem(STORE_KEY, fromUrl)
      return Number(fromUrl)
    }
    const saved = localStorage.getItem(STORE_KEY)
    return saved ? Number(saved) : null
  })
  const [admin, setAdmin] = useState<StoreAdmin | null>(null)
  const [tab, setTab] = useState<Tab>(readTab)
  const [error, setError] = useState('')

  useEffect(() => {
    const onHash = () => setTab(readTab())
    window.addEventListener('hashchange', onHash)
    return () => window.removeEventListener('hashchange', onHash)
  }, [])

  useEffect(() => {
    if (AUTH_ENABLED && !userEmail) {
      setStores(null)
      return
    }
    ;(AUTH_ENABLED ? getMyStores() : getStores())
      .then((list) => {
        setStores(list)
        // 啟用登入時，之前記住的店如果不是自己的，就改選自己的第一家店
        if (AUTH_ENABLED) setStoreId((id) => (list.some((s) => s.id === id) ? id : (list[0]?.id ?? null)))
      })
      .catch((e: Error) => setError(e.message))
  }, [userEmail])

  // 每 5 秒更新一次店家狀態（等待時間、佇列、回饋統計）
  // 啟用登入時，等「我是哪幾家店的店長」載入後，只載入自己的店（不然會先拿瀏覽器記住的別家店去問，被拒絕）
  const canLoad = storeId !== null && (!AUTH_ENABLED || (stores ?? []).some((s) => s.id === storeId))
  const loadAdmin = useCallback(() => {
    if (!canLoad || storeId === null) return
    getStoreAdmin(storeId)
      .then((data) => {
        setAdmin(data)
        setError('')
      })
      .catch((e: Error) => setError(e.message))
  }, [storeId, canLoad])

  useEffect(() => {
    setAdmin(null)
    loadAdmin()
    const timer = setInterval(loadAdmin, 5_000)
    return () => clearInterval(timer)
  }, [loadAdmin])

  const selectStore = (id: number | null) => {
    setStoreId(id)
    if (id === null) localStorage.removeItem(STORE_KEY)
    else localStorage.setItem(STORE_KEY, String(id))
  }

  const go = (next: Tab) => {
    window.location.hash = next
    setTab(next)
  }

  const store = admin && admin.id === storeId ? admin : null

  // 叫號螢幕：全螢幕大字，適合投影，不顯示後台的其他東西
  if (tab === 'calling' && storeId !== null) {
    return <CallingScreen storeId={storeId} onExit={() => go('board')} />
  }

  return (
    <div className="app">
      <header className="topbar">
        <strong>{t('brand')}</strong>
        <div className="topbar-right">
          <select value={storeId ?? ''} onChange={(e) => selectStore(e.target.value ? Number(e.target.value) : null)}>
            <option value="">{t('pickStore')}</option>
            {(stores ?? []).map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
              </option>
            ))}
          </select>
          <Settings />
        </div>
      </header>

      {error && <p className="error">{t('backendError', { msg: tError(error) })}</p>}
      {AUTH_ENABLED && !user ? (
        <div className="hint">
          <p>{t('signInHint')}</p>
          <button className="preset" onClick={() => signIn()}>
            {t('signIn')}
          </button>
        </div>
      ) : AUTH_ENABLED && stores?.length === 0 ? (
        <p className="hint">{t('noOwnedStores', { email: user?.email ?? '' })}</p>
      ) : (
        storeId === null && !error && <p className="hint">{t('pickStoreHint')}</p>
      )}
      {store && (
        <>
          <nav className="tabs">
            {(['counter', 'board', 'calling', 'reports', 'costs'] as Tab[]).map((name) => (
              <button key={name} className={tab === name ? 'tab active' : 'tab'} onClick={() => go(name)}>
                {name === 'counter'
                  ? t('tabCounter')
                  : name === 'board'
                    ? t('tabBoard')
                    : name === 'calling'
                      ? t('tabCalling')
                      : name === 'reports'
                        ? t('tabReports')
                        : t('tabCosts')}
              </button>
            ))}
          </nav>
          <StorePanel store={store} onChange={setAdmin} />
          {tab === 'counter' && <CounterPage key={store.id} store={store} onOrdered={loadAdmin} />}
          {tab === 'board' && <OrderBoard key={store.id} store={store} onChanged={loadAdmin} />}
          {tab === 'reports' && <ReportsPage key={store.id} store={store} onGoCosts={() => go('costs')} />}
          {tab === 'costs' && <CostsPage key={store.id} store={store} />}
        </>
      )}
    </div>
  )
}
