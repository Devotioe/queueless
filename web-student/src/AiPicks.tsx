import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react'
import PastAvg from './PastAvg'
import { AI_QUERY_MAX, getAiRecommendations, type AiPick, type AiRecommendations } from './api'
import { useAuth } from './auth'
import { useI18n, type Lang } from './i18n'

// 「AI 幫你挑」：後端先用規則式打分選出候選店家，再請 OpenAI 重排並寫理由（見 backend/app/ai_recommend.py）。
// 沒有 key、逾時或出錯時，後端會回規則式結果（ai_used = false），這裡就顯示「規則推薦」標籤和一般的規則理由，不會壞掉。

interface Props {
  coords: { lat: number; lng: number } | null
  hour: number | undefined
  distance: (m: number) => string
  ruleReason: (pick: AiPick, inLang?: Lang) => string
  onSelectStore: (storeId: number) => void
}

const POLL_MS = 30_000 // 後端有 2 分鐘快取，所以這裡定期重抓大多不會真的呼叫 OpenAI，只是讓等待時間保持新鮮

export function Sparkle({ size = 22 }: { size?: number }) {
  return (
    <svg viewBox="0 0 24 24" width={size} height={size} aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <path d="M10.5 3.5c.7 4.6 2.9 6.8 7.5 7.5-4.6.7-6.8 2.9-7.5 7.5-.7-4.6-2.9-6.8-7.5-7.5 4.6-.7 6.8-2.9 7.5-7.5z" />
      <path d="M18.6 3.2c.25 1.5.9 2.15 2.4 2.4-1.5.25-2.15.9-2.4 2.4-.25-1.5-.9-2.15-2.4-2.4 1.5-.25 2.15-.9 2.4-2.4z" />
    </svg>
  )
}

export default function AiPicks({ coords, hour, distance, ruleReason, onSelectStore }: Props) {
  const { t, lang } = useI18n()
  const { account } = useAuth()
  const [draft, setDraft] = useState('')
  const [query, setQuery] = useState('') // 已送出的需求；空字串 = 預設推薦
  const [data, setData] = useState<AiRecommendations | null>(null)
  const [loading, setLoading] = useState(true)
  const [failed, setFailed] = useState(false)
  const seq = useRef(0)

  const load = useCallback(
    (silent: boolean) => {
      const mine = ++seq.current
      if (!silent) setLoading(true)
      getAiRecommendations({ query: query || undefined, lat: coords?.lat, lng: coords?.lng, hour, lang })
        .then((d) => {
          if (seq.current !== mine) return
          setData(d)
          setFailed(false)
          setLoading(false)
        })
        .catch(() => {
          if (seq.current !== mine) return
          setFailed(true)
          setLoading(false)
        })
    },
    [query, coords, hour, lang],
  )

  // 需求、位置、語言、登入身分改變 → 重新挑（顯示骨架）；之後每 30 秒悄悄更新（只在頁面看得到時）
  const accountId = account?.id
  useEffect(() => {
    load(false)
    const timer = setInterval(() => {
      if (document.visibilityState === 'visible') load(true)
    }, POLL_MS)
    return () => {
      clearInterval(timer)
      seq.current++
    }
  }, [load, accountId])

  const submit = (e?: FormEvent, text?: string) => {
    e?.preventDefault()
    const q = (text ?? draft).trim().slice(0, AI_QUERY_MAX)
    setDraft(q)
    setQuery(q)
  }
  const clear = () => {
    setDraft('')
    setQuery('')
  }

  const chips = [t('ai.chip1'), t('ai.chip2'), t('ai.chip3'), t('ai.chip4')]
  const aiUsed = data?.ai_used === true
  // 回答語言：後端依輸入文字判斷（英文輸入 → 英文回答）。fallback 的規則式文字也跟著這個語言。
  const replyLang: Lang | undefined = data?.reply_lang === 'en' || data?.reply_lang === 'zh-TW' ? data.reply_lang : undefined
  const tr = (key: Parameters<typeof t>[0], vars?: Record<string, string | number>) => t(key, vars, replyLang)

  return (
    <section className="ai-card" data-ai-used={data ? String(aiUsed) : 'pending'}>
      <div className="ai-head">
        <span className="ai-spark"><Sparkle size={20} /></span>
        <strong className="ai-title">{t('ai.title')}</strong>
        {data && !loading && (
          <span className={aiUsed ? 'ai-badge' : 'ai-badge ai-badge-rule'} title={aiUsed ? undefined : t('ai.ruleHint')}>
            {aiUsed ? t('ai.badge') : t('ai.ruleBadge')}
          </span>
        )}
      </div>
      <p className="muted small ai-sub">{t('ai.sub')}</p>

      <form className="ai-form" onSubmit={submit}>
        <input
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          maxLength={AI_QUERY_MAX}
          placeholder={t('ai.placeholder')}
          aria-label={t('ai.placeholder')}
          enterKeyHint="send"
        />
        <button type="submit" className="ai-send" aria-label={t('ai.send')}>
          <Sparkle size={18} />
        </button>
      </form>
      <div className="ai-chips">
        {chips.map((c) => (
          <button key={c} type="button" className="chip ai-chip" onClick={() => submit(undefined, c)}>{c}</button>
        ))}
      </div>

      {query && (
        <div className="ai-asked">
          <span>{t('ai.asked', { q: query })}</span>
          <button type="button" className="ai-clear" onClick={clear}>{t('ai.clear')}</button>
        </div>
      )}

      {loading && (
        <div className="ai-skeleton" aria-busy="true" aria-label={t('ai.thinking')}>
          <p className="muted small ai-thinking">{t('ai.thinking')}</p>
          {[0, 1, 2].map((i) => (
            <div key={i} className="ai-skel-card">
              <div className="ai-skel-line w60" />
              <div className="ai-skel-line w90" />
              <div className="ai-skel-line w40" />
            </div>
          ))}
        </div>
      )}

      {!loading && failed && <p className="muted small">{t('ai.failed')}</p>}

      {!loading && data && (
        <>
          {aiUsed && data.summary && <p className="ai-summary">{data.summary}</p>}
          {!aiUsed && data.query && data.picks.length > 0 && <p className="muted small">{tr('ai.fallbackQuery')}</p>}
          {data.picks.length === 0 && <p className="muted small">{tr('ai.none')}</p>}
          {data.picks.map((p) => {
            const s = p.store
            return (
              <button key={s.id} type="button" className="card store-card rec-card ai-pick" onClick={() => onSelectStore(s.id)}>
                <div className="row">
                  <div className="name-line">
                    <span className={'dot dot-' + s.crowd_level} />
                    <strong>{s.name}</strong>
                    <span className="tag">{s.category}</span>
                  </div>
                  <span className="wait-col">
                    <span className={'wait wait-' + s.crowd_level}>
                      {s.estimated_wait_minutes === 0 ? t('noWait') : t('aboutMin', { n: s.estimated_wait_minutes })}
                    </span>
                    <PastAvg store={s} />
                  </span>
                </div>
                <div className="muted small">📍 {s.building} · {distance(p.distance_m)}</div>
                {p.badges.length > 0 && (
                  <div className="rec-badges">
                    {p.badges.map((b) => (
                      <span key={b} className={'rec-badge rec-badge-' + b}>{t(('badge.' + b) as 'badge.in_budget')}</span>
                    ))}
                  </div>
                )}
                <div className={aiUsed ? 'rec-reason ai-reason' : 'rec-reason'}>
                  <Sparkle />
                  <span>{aiUsed && p.ai_reason ? p.ai_reason : ruleReason(p, replyLang)}</span>
                </div>
              </button>
            )
          })}
          {aiUsed && <p className="muted small ai-foot">{t('ai.foot')}</p>}
        </>
      )}
    </section>
  )
}
