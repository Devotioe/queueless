import { useCallback, useEffect, useState } from 'react'
import CallingScreen from './CallingScreen'
import CostsPage from './CostsPage'
import HoursPage from './HoursPage'
import CounterPage from './CounterPage'
import OrderBoard from './OrderBoard'
import ReportsPage from './ReportsPage'
import Settings from './Settings'
import StorePanel from './StorePanel'
import LoginScreen from './LoginScreen'
import { useAuth } from './auth'
import { getStoreAdmin, getStores, type Store, type StoreAdmin } from './api'
import { useI18n } from './i18n'

// 登入後：店家帳號直接進自己的店；管理員可以用右上角的下拉選單切換任何一家店（選擇記在瀏覽器裡）。
// 叫號螢幕 ?store=6#calling 不用登入（只顯示號碼，用的是公開 API），方便投影。
const STORE_KEY = 'queueless.storeId'
const urlStoreId = (): number | null => {
  const fromUrl = new URLSearchParams(window.location.search).get('store')
  return fromUrl && /^\d+$/.test(fromUrl) ? Number(fromUrl) : null
}

// 畫面用網址的 # 切換（#counter / #board / #calling / #reports / #costs），重新整理也會留在同一個畫面，
// 叫號螢幕可以直接在另一個視窗開 http://localhost:5761/#calling 投影出來
type Tab = 'counter' | 'board' | 'calling' | 'hours' | 'reports' | 'costs'
const readTab = (): Tab => {
  const hash = window.location.hash.replace('#', '')
  return hash === 'counter' || hash === 'calling' || hash === 'hours' || hash === 'reports' || hash === 'costs' ? hash : 'board'
}

export default function App() {
  const { account } = useAuth()
  const [tab, setTab] = useState<Tab>(readTab)

  useEffect(() => {
    const onHash = () => setTab(readTab())
    window.addEventListener('hashchange', onHash)
    return () => window.removeEventListener('hashchange', onHash)
  }, [])

  // 叫號螢幕：公開、唯讀，不用登入（網址指定店家，或登入帳號的店）
  const callingStore = urlStoreId() ?? (account?.role === 'store' ? account.store_id : null)
  if (tab === 'calling' && callingStore !== null && !account) {
    return <CallingScreen storeId={callingStore} onExit={() => (window.location.hash = 'board')} />
  }
  if (!account) return <LoginScreen />
  return <StoreApp key={account.id} />
}

function StoreApp() {
  const { t, tError } = useI18n()
  const { account, logout } = useAuth()
  const isAdmin = account?.role === 'admin'
  const [stores, setStores] = useState<Store[]>([])
  const [storeId, setStoreId] = useState<number | null>(() => {
    // 店家帳號：固定是自己的店（網址的 ?store= 對店家帳號沒有作用）
    if (!isAdmin) return account?.store_id ?? null
    // 管理員：網址可以直接指定店家，例如 ?store=6#board，否則用上次選的
    const fromUrl = urlStoreId()
    if (fromUrl !== null) {
      localStorage.setItem(STORE_KEY, String(fromUrl))
      return fromUrl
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
    if (!isAdmin) return
    getStores()
      .then(setStores)
      .catch((e: Error) => setError(e.message))
  }, [isAdmin])

  // 每 5 秒更新一次店家狀態（等待時間、佇列、回饋統計）
  const loadAdmin = useCallback(() => {
    if (storeId === null) return
    getStoreAdmin(storeId)
      .then((data) => {
        setAdmin(data)
        setError('')
      })
      .catch((e: Error) => setError(e.message))
  }, [storeId])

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
  // 店家的營收、成本、盈餘是店家的隱私：管理員看不到「營業報表」「品項設定」，直接開 #reports / #costs 也只會回到看板
  const tabs: Tab[] = isAdmin ? ['counter', 'board', 'calling', 'hours'] : ['counter', 'board', 'calling', 'hours', 'reports', 'costs']
  const shownTab: Tab = isAdmin && (tab === 'reports' || tab === 'costs') ? 'board' : tab

  // 叫號螢幕：全螢幕大字，適合投影，不顯示後台的其他東西
  if (tab === 'calling' && storeId !== null) {
    return <CallingScreen storeId={storeId} onExit={() => go('board')} />
  }

  return (
    <div className="app">
      <header className="topbar">
        <strong>{t('brand')}</strong>
        <div className="topbar-right">
          {isAdmin ? (
            <select value={storeId ?? ''} onChange={(e) => selectStore(e.target.value ? Number(e.target.value) : null)}>
              <option value="">{t('pickStore')}</option>
              {stores.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name}
                </option>
              ))}
            </select>
          ) : (
            <span className="store-badge">🏪 {account?.store_name ?? ''}</span>
          )}
          <span className="who" title={account?.login}>
            {isAdmin ? t('adminBadge') : account?.login}
          </span>
          <button type="button" className="logout-btn" onClick={() => logout()}>
            {t('logout')}
          </button>
          <Settings />
        </div>
      </header>

      {error && <p className="error">{t('backendError', { msg: tError(error) })}</p>}
      {storeId === null && !error && <p className="hint">{t('pickStoreHint')}</p>}
      {store && (
        <>
          <nav className="tabs">
            {tabs.map((name) => (
              <button key={name} className={shownTab === name ? 'tab active' : 'tab'} onClick={() => go(name)}>
                {name === 'counter'
                  ? t('tabCounter')
                  : name === 'board'
                    ? t('tabBoard')
                    : name === 'calling'
                      ? t('tabCalling')
                      : name === 'hours'
                        ? t('tabHours')
                        : name === 'reports'
                          ? t('tabReports')
                          : t('tabCosts')}
              </button>
            ))}
          </nav>
          <StorePanel store={store} onChange={setAdmin} />
          {shownTab === 'counter' && <CounterPage key={store.id} store={store} onOrdered={loadAdmin} />}
          {shownTab === 'board' && <OrderBoard key={store.id} store={store} onChanged={loadAdmin} />}
          {shownTab === 'hours' && <HoursPage key={store.id} store={store} readOnly={isAdmin} onSaved={setAdmin} />}
          {shownTab === 'reports' && <ReportsPage key={store.id} store={store} onGoCosts={() => go('costs')} />}
          {shownTab === 'costs' && <CostsPage key={store.id} store={store} />}
        </>
      )}
    </div>
  )
}
