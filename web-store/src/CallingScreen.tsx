import { useEffect, useState } from 'react'
import { formatNumber, getCalling, type CallingBoard } from './api'
import Settings from './Settings'
import { useI18n } from './i18n'

interface Props {
  storeId: number
  onExit: () => void
}

// 叫號螢幕：左邊「製作中」、右邊「請取餐」，大字適合投影或放在櫃台旁的螢幕。每 3 秒更新。
export default function CallingScreen({ storeId, onExit }: Props) {
  const { t, tError } = useI18n()
  const [board, setBoard] = useState<CallingBoard | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    const load = () =>
      getCalling(storeId)
        .then((data) => {
          setBoard(data)
          setError('')
        })
        .catch((e: Error) => setError(e.message))
    load()
    const timer = setInterval(load, 3_000)
    return () => clearInterval(timer)
  }, [storeId])

  return (
    <div className="calling">
      <div className="calling-head">
        <button className="calling-exit" onClick={onExit}>
          {t('exitCalling')}
        </button>
        <h1>{board?.store_name ?? ''}</h1>
        <Settings />
      </div>
      {error && <p className="error">{tError(error)}</p>}
      {board && (
        <div className="calling-body">
          <div className="calling-col">
            <h2>{t('callingPreparing')}</h2>
            <div className="calling-nums small-nums">
              {board.preparing_numbers.length === 0 && <span className="none">{t('callingNone')}</span>}
              {board.preparing_numbers.map((n) => (
                <span key={n}>{formatNumber(n)}</span>
              ))}
            </div>
          </div>
          <div className="calling-col ready">
            <h2>{t('callingReady')}</h2>
            <div className="calling-nums">
              {board.ready_numbers.length === 0 && <span className="none">{t('callingNone')}</span>}
              {board.ready_numbers.map((n) => (
                <span key={n}>{formatNumber(n)}</span>
              ))}
            </div>
          </div>
        </div>
      )}
      {board && (
        <div className="calling-foot">
          {t('callingFooter', { n: board.estimated_wait_minutes })}・{t('callingFooterActual', { n: board.actual_avg_wait_minutes })}
        </div>
      )}
    </div>
  )
}
