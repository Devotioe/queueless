import { useEffect, useState } from 'react'
import { getLeaderboard, type BoardKind, type Leaderboard, type LeaderboardEntry } from './api'
import { useI18n } from './i18n'
import { hrefs, navigate } from './route'

// 首頁（底部最左邊的分頁）：本週人氣午餐頒獎台，分「食物類」和「飲料類」。
// 排名用本週真實訂單的品項份數（後端 GET /leaderboard），不是投票。
// 沒有餐點照片，所以用圓形餐盤 + 大的分類 emoji + 柔和漸層代替。

const EMOJI: Record<string, string> = {
  便當: '🍱', 麵: '🍜', 簡餐: '🍛', 早午餐: '🥪', 飲料: '🧋', 水餃: '🥟', 炸物: '🍗', 小吃: '🌶️',
  韓式: '🍲', 火鍋: '🍲', 燒臘: '🍖', 日式: '🍛', 素食: '🥗', 速食: '🍔', 披薩: '🍕', 甜點: '🧇',
  拉麵: '🍜', 咖啡: '☕',
}

export function dishEmoji(entry: Pick<LeaderboardEntry, 'store_category' | 'item_name'>): string {
  const n = entry.item_name
  if (/雪花|刨冰|冰沙|愛玉/.test(n)) return '🍧'
  if (/豆花/.test(n)) return '🍮'
  if (/鬆餅/.test(n)) return '🧇'
  if (/蛋糕/.test(n)) return '🍰'
  if (/咖啡|拿鐵|美式/.test(n)) return '☕'
  if (/奶茶|珍奶/.test(n)) return '🧋'
  if (/飯糰/.test(n)) return '🍙'
  if (/披薩/.test(n)) return '🍕'
  if (/薯條/.test(n)) return '🍟'
  if (/堡/.test(n)) return '🍔'
  if (/水餃|鍋貼|抄手/.test(n)) return '🥟'
  if (/拉麵/.test(n)) return '🍜'
  if (/蛋餅|吐司/.test(n)) return '🥪'
  return EMOJI[entry.store_category] ?? '🍽️'
}

function hashCode(s: string): number {
  let h = 0
  for (const ch of s) h = (h * 31 + ch.charCodeAt(0)) | 0
  return h
}

export function DishPlate({ entry, size }: { entry: Pick<LeaderboardEntry, 'store_category' | 'item_name'>; size: 'lg' | 'md' | 'sm' }) {
  return (
    <span className={`plate plate-${size} plate-tone-${Math.abs(hashCode(entry.store_category)) % 4}`} aria-hidden="true">
      <span className="plate-emoji">{dishEmoji(entry)}</span>
    </span>
  )
}

function useBoard(kind: BoardKind, limit: number) {
  const [data, setData] = useState<Leaderboard | null>(null)
  const [error, setError] = useState(false)
  useEffect(() => {
    let cancelled = false
    setError(false)
    getLeaderboard(kind, limit)
      .then((d) => {
        if (!cancelled) setData(d)
      })
      .catch(() => {
        if (!cancelled) setError(true)
      })
    return () => {
      cancelled = true
    }
  }, [kind, limit])
  return { data, error, loading: !data || data.kind !== kind }
}

function KindSwitch({ kind, onChange }: { kind: BoardKind; onChange: (k: BoardKind) => void }) {
  const { t } = useI18n()
  return (
    <div className="board-switch segmented" role="tablist">
      {(['food', 'drink'] as BoardKind[]).map((k) => (
        <button
          key={k}
          type="button"
          role="tab"
          aria-selected={kind === k}
          className={kind === k ? 'is-on' : ''}
          onClick={() => onChange(k)}
        >
          {t(k === 'food' ? 'boardKindFood' : 'boardKindDrink')}
        </button>
      ))}
    </div>
  )
}

const RANK_KEY = { 1: 'boardRank1', 2: 'boardRank2', 3: 'boardRank3' } as const

export default function HomePage() {
  const { t } = useI18n()
  const [kind, setKind] = useState<BoardKind>('food')
  const { data, error, loading } = useBoard(kind, 3)
  const [toast, setToast] = useState('')

  useEffect(() => {
    if (!toast) return
    const id = setTimeout(() => setToast(''), 2400)
    return () => clearTimeout(id)
  }, [toast])

  const share = async () => {
    if (!data) return
    const kindLabel = t(data.kind === 'food' ? 'boardKindFoodShort' : 'boardKindDrinkShort')
    const lines = data.entries
      .slice(0, 3)
      .map((e) => t('boardShareLine', { rank: e.rank, store: e.store_name, item: e.item_name, n: e.servings }))
    const text = [`🏆 ${t('boardShareTitle')}｜${kindLabel}`, ...lines].join('\n')
    const url = `${window.location.origin}${window.location.pathname}#home`
    if (navigator.share) {
      try {
        await navigator.share({ title: t('boardShareTitle'), text, url })
        return
      } catch (e) {
        if ((e as Error)?.name === 'AbortError') return // 使用者自己取消
      }
    }
    try {
      await navigator.clipboard.writeText(`${text}\n${url}`)
      setToast(t('boardShareCopied'))
    } catch {
      setToast(t('boardShareFailed'))
    }
  }

  const top = data?.entries ?? []
  const byRank = (rank: number) => top.find((e) => e.rank === rank)

  return (
    <section className="board-page">
      <KindSwitch kind={kind} onChange={setKind} />
      <div className="board-heading">
        <h2>🏆 {t('boardTitle')}</h2>
        <p className="muted">{t('boardSubtitle')}</p>
      </div>

      {error && <p className="error">{t('boardLoadFailed')}</p>}
      {!data && !error && <p className="muted">{t('boardLoading')}</p>}

      {data && (
        <>
          {/* key = kind：切換食物 / 飲料時重新播放頒獎台動畫 */}
          <div className={`podium${loading ? ' is-loading' : ''}`} key={data.kind}>
            {[2, 1, 3].map((rank) => {
              const e = byRank(rank)
              return (
                <button
                  key={rank}
                  type="button"
                  className={`podium-slot podium-${rank}`}
                  disabled={!e}
                  onClick={() => e && navigate(hrefs.store(e.store_id, 'home'))}
                >
                  <span className="podium-plate-wrap">
                    {rank === 1 && e && (
                      <span className="podium-crown" aria-hidden="true">
                        👑
                      </span>
                    )}
                    {e ? (
                      <DishPlate entry={e} size={rank === 1 ? 'lg' : 'md'} />
                    ) : (
                      <span className="plate plate-md plate-empty">?</span>
                    )}
                  </span>
                  <span className={`podium-block podium-block-${rank}`} aria-hidden="true">
                    <span className="podium-num">{rank}</span>
                  </span>
                  <span className={`podium-rank podium-rank-${rank}`}>{t(RANK_KEY[rank as 1 | 2 | 3])}</span>
                  {e ? (
                    <>
                      <span className="podium-store">{e.store_name}</span>
                      <span className="podium-item">{e.item_name}</span>
                      <span className="podium-count">{t('boardServings', { n: e.servings })}</span>
                    </>
                  ) : (
                    <span className="podium-store muted">{t('boardEmptySlot')}</span>
                  )}
                </button>
              )
            })}
          </div>
          {top.length === 0 && <p className="muted board-empty">{t('boardEmpty')}</p>}

          <div className="card board-summary">
            <div className="board-summary-row">
              <span className="board-summary-icon" aria-hidden="true">
                <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M4 20h16" />
                  <rect x="5.5" y="11" width="3.6" height="6.5" rx="1" />
                  <rect x="10.2" y="6" width="3.6" height="11.5" rx="1" />
                  <rect x="14.9" y="9" width="3.6" height="8.5" rx="1" />
                </svg>
              </span>
              <div>
                <div className="board-summary-text">
                  {/* 每個數字連同單位不換行，換行只會發生在「・」後面 */}
                  {t('boardSummary', { servings: data.total_servings, orders: data.total_orders, students: data.distinct_students })
                    .split('・')
                    .map((part, i, arr) => (
                      <span key={i} className="board-nowrap">
                        {part}
                        {i < arr.length - 1 ? '・' : ''}
                      </span>
                    ))}
                </div>
                <div className="muted board-reset">🗓️ {t('boardReset')}</div>
              </div>
            </div>
            <button type="button" className="primary" onClick={() => navigate(hrefs.top10(kind))}>
              {t('boardViewTop10')}
            </button>
            <button type="button" className="skip board-share" onClick={share} disabled={top.length === 0}>
              <svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <circle cx="18" cy="5.5" r="2.5" />
                <circle cx="6" cy="12" r="2.5" />
                <circle cx="18" cy="18.5" r="2.5" />
                <path d="M8.2 10.8 15.8 6.7M8.2 13.2l7.6 4.1" />
              </svg>
              {t('boardShare')}
            </button>
          </div>
        </>
      )}
      {toast && (
        <div className="board-toast" role="status">
          {toast}
        </div>
      )}
    </section>
  )
}

export function Top10Page({ kind: initialKind }: { kind: BoardKind }) {
  const { t } = useI18n()
  const [kind, setKind] = useState<BoardKind>(initialKind)
  const { data, error } = useBoard(kind, 10)
  const max = data?.entries[0]?.servings ?? 1
  const changeKind = (k: BoardKind) => {
    setKind(k)
    window.history.replaceState(null, '', hrefs.top10(k))
  }
  return (
    <section className="board-page">
      <button type="button" className="link" onClick={() => navigate(hrefs.tab('home'))}>
        {t('boardBackHome')}
      </button>
      <h2 className="top10-title">🏆 {t('boardTop10Title', { kind: t(kind === 'food' ? 'boardKindFoodShort' : 'boardKindDrinkShort') })}</h2>
      <KindSwitch kind={kind} onChange={changeKind} />
      <p className="muted small">{t('boardTop10Note')}</p>
      {error && <p className="error">{t('boardLoadFailed')}</p>}
      {data && data.entries.length === 0 && <p className="muted">{t('boardEmpty')}</p>}
      {data && data.entries.length > 0 && (
        <ol className="top10-list">
          {data.entries.map((e) => (
            <li key={`${e.store_id}-${e.item_name}`}>
              <button type="button" className="top10-row" onClick={() => navigate(hrefs.store(e.store_id, 'home'))}>
                <span className={`top10-rank${e.rank <= 3 ? ` top10-rank-${e.rank}` : ''}`}>{e.rank}</span>
                <DishPlate entry={e} size="sm" />
                <span className="top10-main">
                  <span className="top10-item">{e.item_name}</span>
                  <span className="muted top10-store">{e.store_name}</span>
                  <span className="top10-bar">
                    <span style={{ width: `${Math.max(6, (e.servings / max) * 100)}%` }} />
                  </span>
                </span>
                <span className="top10-count">{t('boardServings', { n: e.servings })}</span>
              </button>
            </li>
          ))}
        </ol>
      )}
      {data && <p className="muted small board-reset">🗓️ {t('boardReset')}</p>}
    </section>
  )
}
