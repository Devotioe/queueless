// theme.tsx —— 淺色 / 暗色 / 跟隨系統。選擇存在 localStorage；預設跟隨系統（prefers-color-scheme）。
import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'

export type ThemePref = 'light' | 'dark' | 'system'
export type ResolvedTheme = 'light' | 'dark'

const THEME_KEY = 'queueless.theme'

function systemDark(): boolean {
  return window.matchMedia('(prefers-color-scheme: dark)').matches
}

function validPref(value: string | null): ThemePref | null {
  return value === 'light' || value === 'dark' || value === 'system' ? value : null
}

export function resolveTheme(pref: ThemePref): ResolvedTheme {
  return pref === 'system' ? (systemDark() ? 'dark' : 'light') : pref
}

// 頁面背景色（跟 index.css 的 --bg 一致）；index.html 的防閃爍 script 也用同一組顏色
const PAGE_BG: Record<ResolvedTheme, string> = { light: '#f5f6f8', dark: '#121416' }

export function applyTheme(pref: ThemePref) {
  const resolved = resolveTheme(pref)
  const root = document.documentElement
  root.dataset.theme = resolved
  root.style.colorScheme = resolved
  // index.html 載入時會把背景寫成 inline style（避免閃白）；inline style 優先於 CSS，
  // 所以切換主題時要一起更新，不然 <html> 會一直停在載入時的顏色（短頁面底部會露出舊顏色）
  root.style.background = PAGE_BG[resolved]
  let meta = document.querySelector<HTMLMetaElement>('meta[name="theme-color"]')
  if (!meta) {
    meta = document.createElement('meta')
    meta.name = 'theme-color'
    document.head.appendChild(meta)
  }
  meta.content = PAGE_BG[resolved]
}

function initialPref(): ThemePref {
  return validPref(localStorage.getItem(THEME_KEY)) ?? 'system'
}

interface Theme {
  pref: ThemePref
  resolved: ResolvedTheme
  setPref: (pref: ThemePref) => void
}

const ThemeContext = createContext<Theme | null>(null)

export function ThemeProvider({ children }: { children: ReactNode }) {
  const [pref, setPref] = useState<ThemePref>(initialPref)
  const [systemIsDark, setSystemIsDark] = useState(systemDark)

  useEffect(() => {
    localStorage.setItem(THEME_KEY, pref)
    applyTheme(pref)
  }, [pref, systemIsDark])

  useEffect(() => {
    const mq = window.matchMedia('(prefers-color-scheme: dark)')
    const onChange = () => setSystemIsDark(mq.matches)
    onChange()
    mq.addEventListener('change', onChange)
    return () => mq.removeEventListener('change', onChange)
  }, [])

  const resolved: ResolvedTheme = pref === 'system' ? (systemIsDark ? 'dark' : 'light') : pref
  return <ThemeContext.Provider value={{ pref, resolved, setPref }}>{children}</ThemeContext.Provider>
}

export function useTheme(): Theme {
  const ctx = useContext(ThemeContext)
  if (!ctx) throw new Error('useTheme 必須在 <ThemeProvider> 裡面使用')
  return ctx
}
