import { useEffect, useRef, useState } from 'react'
import { useI18n } from './i18n'

interface Props {
  onAccount: () => void
  onPoints: () => void
  onOrders: () => void
}

// 右上角三橫選單：帳號、點數、訂單。點外面或按 Esc 會關掉。
export default function StudentMenu({ onAccount, onPoints, onOrders }: Props) {
  const { t } = useI18n()
  const [open, setOpen] = useState(false)
  const rootRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!open) return
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setOpen(false)
    }
    const onPointer = (e: PointerEvent) => {
      if (rootRef.current && !rootRef.current.contains(e.target as Node)) setOpen(false)
    }
    document.addEventListener('keydown', onKey)
    document.addEventListener('pointerdown', onPointer)
    return () => {
      document.removeEventListener('keydown', onKey)
      document.removeEventListener('pointerdown', onPointer)
    }
  }, [open])

  const go = (fn: () => void) => {
    setOpen(false)
    fn()
  }

  return (
    <div className="nav-menu" ref={rootRef}>
      <button
        type="button"
        className="menu-btn"
        aria-label={t('menu')}
        title={t('menu')}
        aria-expanded={open}
        aria-haspopup="menu"
        onClick={() => setOpen((v) => !v)}
      >
        ☰
      </button>
      {open && (
        <div className="nav-panel" role="menu" aria-label={t('menu')}>
          <button type="button" role="menuitem" className="nav-item" onClick={() => go(onAccount)}>
            {t('account')}
          </button>
          <button type="button" role="menuitem" className="nav-item" onClick={() => go(onPoints)}>
            {t('pointsMenu')}
          </button>
          <button type="button" role="menuitem" className="nav-item" onClick={() => go(onOrders)}>
            {t('ordersMenu')}
          </button>
        </div>
      )}
    </div>
  )
}
