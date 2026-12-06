// auth.ts —— 政大 Google 帳號登入（透過 Supabase）。
// 沒設定 VITE_SUPABASE_URL / VITE_SUPABASE_ANON_KEY 時 AUTH_ENABLED = false，完全不需要登入（本機 demo）。
import { createClient, type Session } from '@supabase/supabase-js'
import { useEffect, useState } from 'react'

const url = import.meta.env.VITE_SUPABASE_URL
const anonKey = import.meta.env.VITE_SUPABASE_ANON_KEY
// pkce：登入完回來時資料放在 ?code=，不會蓋掉網址的 #（店家端用 # 切換畫面）
const supabase = url && anonKey ? createClient(url, anonKey, { auth: { flowType: 'pkce' } }) : null

export const AUTH_ENABLED = supabase !== null

export interface User {
  email: string
  name: string
}

export function signIn() {
  return supabase?.auth.signInWithOAuth({
    provider: 'google',
    options: {
      redirectTo: window.location.origin + window.location.pathname,
      // 只限政大帳號由 Google（OAuth 設定成 Internal）和後端負責；這裡只讓使用者每次都能選帳號
      queryParams: { prompt: 'select_account' },
    },
  })
}

export const signOut = () => supabase?.auth.signOut()

// 給 api.ts 用：每個請求帶上登入通行證（沒登入就不帶）
export async function authHeaders(): Promise<Record<string, string>> {
  if (!supabase) return {}
  const { data } = await supabase.auth.getSession()
  const token = data.session?.access_token
  return token ? { Authorization: `Bearer ${token}` } : {}
}

// 目前登入的人；沒登入（或沒啟用登入）就是 null
export function useUser(): User | null {
  const [session, setSession] = useState<Session | null>(null)
  useEffect(() => {
    if (!supabase) return
    supabase.auth.getSession().then(({ data }) => setSession(data.session))
    const { data } = supabase.auth.onAuthStateChange((_event, next) => setSession(next))
    return () => data.subscription.unsubscribe()
  }, [])
  const email = session?.user.email
  if (!email) return null
  const meta = session.user.user_metadata
  return { email, name: meta.full_name ?? meta.name ?? email.split('@')[0] }
}
