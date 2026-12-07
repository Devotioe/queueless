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

export function applyTheme(pref: ThemePref) {
  const resolved = resolveTheme(pref)
  document.documentElement.dataset.theme = resolved
  document.documentElement.style.colorScheme = resolved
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
