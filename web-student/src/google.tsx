// google.tsx —— 政大 Google 登入按鈕（Google Identity Services）。
// 後端的 GET /auth/google/config 說有沒有設 GOOGLE_CLIENT_ID；沒設就不顯示按鈕（手機 + 密碼登入照常）。
// Google 給的 ID token 會交給 onCredential，由呼叫的畫面 POST 給後端驗證（後端才是真正檢查的地方）。
import { useEffect, useRef, useState } from 'react'
import { getGoogleConfig, type GoogleConfig } from './api'
import { useI18n } from './i18n'

const GSI_SRC = 'https://accounts.google.com/gsi/client'

interface GsiId {
  initialize: (opts: { client_id: string; callback: (r: { credential?: string }) => void; hd?: string; auto_select?: boolean }) => void
  renderButton: (el: HTMLElement, opts: Record<string, unknown>) => void
}
declare global {
  interface Window {
    google?: { accounts: { id: GsiId } }
  }
}

let configPromise: Promise<GoogleConfig> | null = null
// 設定整個頁面只問一次；連不到後端就當作沒開（登入頁本來就需要後端，不用特別處理）
function loadConfig(): Promise<GoogleConfig> {
  configPromise ??= getGoogleConfig().catch(() => {
    configPromise = null
    return { enabled: false, client_id: null, allowed_domains: [] }
  })
  return configPromise
}

let scriptPromise: Promise<void> | null = null
function loadGsi(): Promise<void> {
  if (window.google?.accounts?.id) return Promise.resolve()
  scriptPromise ??= new Promise<void>((resolve, reject) => {
    const el = document.createElement('script')
    el.src = GSI_SRC
    el.async = true
    el.onload = () => resolve()
    el.onerror = () => {
      scriptPromise = null
      reject(new Error('gsi'))
    }
    document.head.appendChild(el)
  })
  return scriptPromise
}

export function useGoogleConfig(): GoogleConfig | null {
  const [config, setConfig] = useState<GoogleConfig | null>(null)
  useEffect(() => {
    let alive = true
    loadConfig().then((c) => alive && setConfig(c))
    return () => {
      alive = false
    }
  }, [])
  return config
}

interface Props {
  onCredential: (credential: string) => void
  text?: 'signin_with' | 'continue_with'
}

// 沒開 Google 登入（或 Google 的程式載不進來，例如沒網路）就什麼都不顯示
export default function GoogleButton({ onCredential, text = 'signin_with' }: Props) {
  const { lang } = useI18n()
  const config = useGoogleConfig()
  const box = useRef<HTMLDivElement>(null)
  const callback = useRef(onCredential)
  callback.current = onCredential
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    if (!config?.enabled || !config.client_id) return
    let alive = true
    loadGsi()
      .then(() => {
        if (!alive || !box.current || !window.google) return
        window.google.accounts.id.initialize({
          client_id: config.client_id!,
          callback: (r) => r.credential && callback.current(r.credential),
          hd: config.allowed_domains[0], // 只是讓 Google 的選帳號畫面偏向政大帳號；真正的檢查在後端
        })
        box.current.innerHTML = ''
        window.google.accounts.id.renderButton(box.current, {
          type: 'standard',
          theme: 'outline',
          size: 'large',
          shape: 'pill',
          text,
          width: Math.min(320, box.current.clientWidth || 320),
          locale: lang === 'en' ? 'en' : 'zh-TW',
        })
      })
      .catch(() => alive && setFailed(true))
    return () => {
      alive = false
    }
  }, [config, lang, text])

  if (!config?.enabled || failed) return null
  return <div className="google-btn" ref={box} data-testid="google-signin" />
}
