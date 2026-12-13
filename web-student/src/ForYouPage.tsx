import { useCallback, useEffect, useRef, useState } from 'react'
import PastAvg from './PastAvg'
import type { Lang } from './i18n'
import { getRecommendations, normalizePhone, type AiPick, type RecItem, type RecRowKey, type Recommendations } from './api'
import AiPicks, { Sparkle } from './AiPicks'
import { useAuth } from './auth'
import { useI18n } from './i18n'
import { hrefs, navigate } from './route'

interface Props {
  phone: string
  onSelectStore: (storeId: number) => void
}

// 為你推薦：最上面是「AI 幫你挑」（AiPicks：規則式候選 + OpenAI 重排 / 寫理由，沒有 key 時自動退回規則推薦），
// 下面幾排是規則式加權打分（沒有用 LLM）。分數在後端 backend/app/recommend.py 算，這裡只負責顯示。
// 測試用：網址加 ?hour=23 可以假裝現在是 23 點（看宵夜時段的推薦）。

// 位置只記在這次開啟的頁面裡，不上傳、不存起來（只當作 /recommendations 的 lat/lng 參數）
let sessionCoords: { lat: number; lng: number } | null = null

function demoHour(): number | undefined {
  const raw = new URLSearchParams(window.location.search).get('hour')
  const n = raw === null ? NaN : Number(raw)
  return Number.isInteger(n) && n >= 0 && n <= 23 ? n : undefined
}

export default function ForYouPage({ phone, onSelectStore }: Props) {
  const { t, tError } = useI18n()
  const { account } = useAuth()
  const [data, setData] = useState<Recommendations | null>(null)
  const [error, setError] = useState('')
  const [coords, setCoords] = useState(sessionCoords)
  const [locating, setLocating] = useState(false)
  const [locateFailed, setLocateFailed] = useState(false)
  const normalized = normalizePhone(phone)
  const hour = demoHour()

  const locate = useCallback(() => {
    if (!navigator.geolocation) {
      setLocateFailed(true)
      return
    }
    setLocating(true)
    setLocateFailed(false)
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        sessionCoords = { lat: pos.coords.latitude, lng: pos.coords.longitude }
        setCoords(sessionCoords)
        setLocating(false)
      },
      () => {
        setLocating(false)
        setLocateFailed(true)
      },
      { enableHighAccuracy: false, timeout: 8000, maximumAge: 60_000 },
    )
  }, [])

  // 已經允許過定位就直接用，不會突然跳出詢問視窗
  const triedAuto = useRef(false)
  useEffect(() => {
    if (triedAuto.current || sessionCoords) return
    triedAuto.current = true
    navigator.permissions
      ?.query({ name: 'geolocation' })
      .then((p) => {
        if (p.state === 'granted') locate()
      })
      .catch(() => {})
  }, [locate])

  useEffect(() => {
    let cancelled = false
    const load = () =>
      getRecommendations({ phone: normalized, lat: coords?.lat, lng: coords?.lng, hour })
        .then((d) => {
          if (cancelled) return
          setData(d)
          setError('')
        })
        .catch((e: Error) => !cancelled && setError(e.message))
    load()
    const timer = setInterval(load, 10_000) // 等待時間會變，所以推薦也每 10 秒更新
    return () => {
      cancelled = true
      clearInterval(timer)
    }
  }, [normalized, coords, hour])

  const distance = (m: number) => (m < 1000 ? t('distM', { n: Math.max(10, Math.round(m / 10) * 10) }) : t('distKm', { n: (m / 1000).toFixed(1) }))

  // inLang：AI 卡片在學生用英文輸入時要用英文顯示 fallback 文字（其他地方不傳 = 畫面語言）
  const reasonOf = (reason: RecItem['reason'], storeName: string, inLang?: Lang) => {
    const { code, params } = reason
    const base = { ...params, store: storeName }
    if (code === 'no_wait' && params.meal)
      return t('rec.reason.no_wait_meal', { ...base, meal: t(`meal.${params.meal as 'morning'}`, undefined, inLang) }, inLang)
    return t(`rec.reason.${code}`, base, inLang)
  }
  const reasonText = (item: RecItem) => reasonOf(item.reason, item.store.name)
  // AI 不能用時（fallback）顯示規則式理由；自由文字放寬候選池時，有些店沒有規則式理由，就只說現在的等待
  const aiRuleReason = (p: AiPick, inLang?: Lang) =>
    p.reason
      ? reasonOf(p.reason, p.store.name, inLang)
      : p.store.estimated_wait_minutes === 0
        ? t('noWait', undefined, inLang)
        : t('ai.ruleWait', { n: p.store.estimated_wait_minutes }, inLang)

  const profile = data?.profile
  const likes = profile ? [...profile.top_items, ...profile.top_categories.slice(0, 1)].join('、') : ''

  return (
    <section>
      <h2 className="foryou-title">{t('forYouTitle')}</h2>
      <p className="muted small">{t('forYouSub')}</p>

      <div className="foryou-meta">
        {data && <span className="chip-static">{t(`meal.${data.meal}`)} · {String(data.hour).padStart(2, '0')}:00</span>}
        {data && <span className="chip-static">{data.reference === 'user' ? t('forYouRefUser') : t('forYouRefGate')}</span>}
        {!coords && (
          <button type="button" className="chip" onClick={locate} disabled={locating}>
            {locating ? t('forYouLocating') : t('forYouLocate')}
          </button>
        )}
      </div>
      {locateFailed && <p className="muted small">{t('forYouLocateFailed')}</p>}

      <AiPicks coords={coords} hour={hour} distance={distance} ruleReason={aiRuleReason} onSelectStore={onSelectStore} />

      {data?.prefs ? (
        <div className="foryou-meta pref-summary">
          <span className="chip-static">✨ {t('forYouPrefApplied')}</span>
          {data.prefs.categories.slice(0, 3).map((c) => (
            <span key={c} className="chip-static">{c}</span>
          ))}
          {data.prefs.budget && <span className="chip-static">{t(`budget.${data.prefs.budget}`)}</span>}
          {data.prefs.walk_minutes && <span className="chip-static">🚶 {t(`walk.${data.prefs.walk_minutes}`)}</span>}
          {data.prefs.diet.map((d) => (
            <span key={d} className="chip-static">{t(`diet.${d}`)}</span>
          ))}
          <button type="button" className="chip" onClick={() => navigate(hrefs.preferences)}>{t('forYouPrefEdit')}</button>
        </div>
      ) : (
        data && account?.role === 'student' && (
          <div className="card soft-note pref-prompt">
            <span>{t('forYouPrefPrompt')}</span>
            <button type="button" className="chip" onClick={() => navigate(hrefs.preferences)}>{t('forYouPrefPromptBtn')}</button>
          </div>
        )
      )}
      {data?.prefs && data.prefs.filtered_out.length > 0 && (
        <p className="muted small" title={data.prefs.filtered_out.join('、')}>{t('forYouPrefFiltered', { n: data.prefs.filtered_out.length })}</p>
      )}
      {data?.cold_start && <div className="card soft-note">{t('forYouColdNote')}</div>}
      {data && !data.cold_start && likes && <p className="muted small">{t('forYouProfile', { what: likes })}</p>}

      {error && <p className="error">{t('backendError', { msg: tError(error) })}</p>}
      {!data && !error && <p className="muted">{t('loading')}</p>}
      {data && data.rows.length === 0 && <p className="muted">{t('forYouEmpty')}</p>}

      {data && data.rows.length > 0 && <h3 className="ai-more-title">{t('ai.more')}</h3>}
      {data?.rows.map((row) => (
        <div key={row.key} className="rec-row" data-row={row.key}>
          <h3 className="rec-row-title">{t(`rec.row.${row.key as RecRowKey}`)}</h3>
          <p className="muted small rec-row-sub">{t(`rec.row.${row.key as RecRowKey}.sub`)}</p>
          {row.items.map((item) => {
            const s = item.store
            return (
              <button key={s.id} className="card store-card rec-card" onClick={() => onSelectStore(s.id)}>
                <div className="row">
                  <div className="name-line">
                    <span className={`dot dot-${s.crowd_level}`} />
                    <strong>{s.name}</strong>
                    <span className="tag">{s.category}</span>
                  </div>
                  <span className="wait-col">
                    <span className={`wait wait-${s.crowd_level}`}>
                      {s.estimated_wait_minutes === 0 ? t('noWait') : t('aboutMin', { n: s.estimated_wait_minutes })}
                    </span>
                    <PastAvg store={s} />
                  </span>
                </div>
                <div className="muted small">📍 {s.building} · {distance(item.distance_m)}</div>
                {item.badges.length > 0 && (
                  <div className="rec-badges">
                    {item.badges.map((b) => (
                      <span key={b} className={`rec-badge rec-badge-${b}`}>{t(`badge.${b}`)}</span>
                    ))}
                  </div>
                )}
                <div className="rec-reason">
                  <Sparkle />
                  <span>{reasonText(item)}</span>
                </div>
              </button>
            )
          })}
        </div>
      ))}

      <details className="foryou-how">
        <summary>{t('forYouHow')}</summary>
        <p className="muted small">{t('forYouFormula')}</p>
      </details>
    </section>
  )
}
