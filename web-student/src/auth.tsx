// auth.tsx —— 登入狀態（React Context）。用法：const { account, login, logout } = useAuth()
// token 存在 localStorage；開啟時會用 /auth/me 確認 token 還有效，失效就自動登出。
import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from 'react'
import {
  AUTH_EXPIRED_EVENT,
  apiLogin,
  apiLogout,
  apiMe,
  clearAuth,
  loadAuth,
  saveAuth,
  type Account,
  type Role,
} from './api'

interface Auth {
  account: Account | null
  login: (login: string, password: string) => Promise<Account>
  logout: () => Promise<void>
  setSession: (token: string, account: Account) => void
  updateAccount: (account: Account) => void // 同一個 token、帳號資料有變（設手機、綁 Google）
}

const AuthContext = createContext<Auth | null>(null)

export function AuthProvider({ portal, children }: { portal: Role; children: ReactNode }) {
  const [account, setAccount] = useState<Account | null>(() => loadAuth()?.account ?? null)

  useEffect(() => {
    const saved = loadAuth()
    if (saved) {
      apiMe()
        .then((fresh) => {
          saveAuth(saved.token, fresh)
          setAccount(fresh)
        })
        .catch(() => {
          // 401 已經在 request() 裡清掉了；連不到後端就先沿用本機的資料
        })
    }
    const onExpired = () => setAccount(null)
    window.addEventListener(AUTH_EXPIRED_EVENT, onExpired)
    return () => window.removeEventListener(AUTH_EXPIRED_EVENT, onExpired)
  }, [])

  const setSession = useCallback((token: string, next: Account) => {
    saveAuth(token, next)
    setAccount(next)
  }, [])

  const updateAccount = useCallback((next: Account) => {
    const saved = loadAuth()
    if (saved) saveAuth(saved.token, next)
    setAccount(next)
  }, [])

  const login = useCallback(
    async (loginName: string, password: string) => {
      const result = await apiLogin(loginName, password, portal)
      setSession(result.token, result.account)
      return result.account
    },
    [portal, setSession],
  )

  const logout = useCallback(async () => {
    try {
      await apiLogout()
    } catch {
      // 後端連不到也照樣登出本機
    }
    clearAuth()
    setAccount(null)
  }, [])

  return <AuthContext.Provider value={{ account, login, logout, setSession, updateAccount }}>{children}</AuthContext.Provider>
}

export function useAuth(): Auth {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth 必須在 <AuthProvider> 裡面使用')
  return ctx
}
