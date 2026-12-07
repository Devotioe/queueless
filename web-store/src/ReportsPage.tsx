import { useEffect, useMemo, useState } from 'react'
import { getReport, type ReportItem, type ReportPeriod, type ReportPoint, type StoreAdmin, type StoreReport } from './api'
import { useI18n } from './i18n'

interface Props {
  store: StoreAdmin
  onGoCosts: () => void
}

const money = (n: number) => `NT$${n.toLocaleString()}`

// 營業報表：營收 / 成本 / 盈餘 / 各品項銷售 / 圖表 / CSV。
// 所有資料都只從「自己的」後端取得（見 api.ts），這個畫面沒有任何對外網路呼叫。
export default function ReportsPage({ store, onGoCosts }: Props) {
  const { t, tError } = useI18n()
  const [period, setPeriod] = useState<ReportPeriod>('day')
  const [dateOverride, setDateOverride] = useState<string | null>(null) // null = 目前（今天 / 本月 / 本年）
  const [report, setReport] = useState<StoreReport | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    let cancelled = false
    const load = () =>
      getReport(store.id, period, dateOverride)
        .then((r) => {
          if (!cancelled) {
            setReport(r)
            setError('')
          }
        })
        .catch((e: Error) => !cancelled && setError(e.message))
    load()
    // 看「目前」的時候，每 10 秒更新一次，剛取餐的訂單會馬上進報表
    const timer = dateOverride === null ? setInterval(load, 10_000) : undefined
    return () => {
      cancelled = true
      if (timer) clearInterval(timer)
    }
  }, [store.id, period, dateOverride])

  const changePeriod = (next: ReportPeriod) => {
    setPeriod(next)
    setDateOverride(null)
  }

  const current = report && report.period === period ? report : null
  const pickerValue = dateOverride ?? current?.date ?? ''

  return (
    <section className="report">
      <div className="privacy-note" role="note">
        {t('privacyNote')}
      </div>
      <div className="row report-head">
        <h2 className="section-title">{t('reportTitle')}</h2>
        {current && (
          <button className="csv-btn" onClick={() => downloadCsv(current, store.name, t)}>
            {t('exportCsv')}
          </button>
        )}
      </div>

      <div className="period-bar">
        {(['day', 'month', 'year'] as ReportPeriod[]).map((p) => (
          <button key={p} className={period === p && dateOverride === null ? 'tab active' : period === p ? 'tab semi' : 'tab'} onClick={() => changePeriod(p)}>
            {p === 'day' ? t('periodDay') : p === 'month' ? t('periodMonth') : t('periodYear')}
          </button>
        ))}
        <label className="picker">
          <span className="muted">{period === 'day' ? t('pickDay') : period === 'month' ? t('pickMonth') : t('pickYear')}</span>
          {period === 'day' && (
            <input type="date" value={pickerValue} onChange={(e) => setDateOverride(e.target.value || null)} />
          )}
          {period === 'month' && (
            <input type="month" value={pickerValue} onChange={(e) => setDateOverride(e.target.value || null)} />
          )}
          {period === 'year' && (
            <input
              type="number"
              min={2000}
              max={2100}
              value={pickerValue}
              onChange={(e) => setDateOverride(/^\d{4}$/.test(e.target.value) ? e.target.value : null)}
            />
          )}
        </label>
        {dateOverride !== null && (
          <button className="link-btn" onClick={() => setDateOverride(null)}>
            {t('jumpCurrent')}
          </button>
        )}
      </div>

      {error && <p className="error-inline">{tError(error)}</p>}
      {current && (
        <>
          <p className="muted">{t('reportRange', { start: current.start_date, end: current.end_date })}</p>

          <div className="cards">
            <Stat label={t('cardOrders')} value={current.totals.order_count.toLocaleString()} />
            <Stat label={t('cardRevenue')} value={money(current.totals.revenue)} />
            <Stat label={t('cardCost')} value={current.totals.costed_revenue > 0 ? money(current.totals.cost) : '—'} />
            <Stat
              label={t('cardProfit')}
              value={current.totals.costed_revenue > 0 ? money(current.totals.profit) : '—'}
              tone={current.totals.profit < 0 ? 'bad' : 'good'}
              hint={t('cardProfitHint')}
            />
            <Stat
              label={t('cardMargin')}
              value={current.totals.margin_pct === null ? '—' : `${current.totals.margin_pct}%`}
              tone="good"
            />
          </div>

          {current.totals.costed_revenue === 0 && current.totals.revenue > 0 && (
            <p className="note-warn">
              {t('noCostData')} <button className="link-btn" onClick={onGoCosts}>{t('setCostLink')}</button>
            </p>
          )}
          {current.uncosted_item_count > 0 && current.totals.costed_revenue > 0 && (
            <p className="note-warn">
              {t('uncostedNote', { n: current.uncosted_item_count, rev: money(current.totals.uncosted_revenue) })}{' '}
              <button className="link-btn" onClick={onGoCosts}>{t('setCostLink')}</button>
            </p>
          )}

          <div className="charts-row">
            <div className="panel">
              <h3>{period === 'day' ? t('chartTitleDay') : period === 'month' ? t('chartTitleMonth') : t('chartTitleYear')}</h3>
              <BarChart period={period} series={current.series} />
            </div>
            <div className="panel">
              <PieChart items={current.items} />
            </div>
          </div>

          <ItemsTable items={current.items} />
        </>
      )}
    </section>
  )
}

function Stat({ label, value, hint, tone }: { label: string; value: string; hint?: string; tone?: 'good' | 'bad' }) {
  return (
    <div className={`stat ${tone ? `stat-${tone}` : ''}`} title={hint}>
      <div className="stat-label">{label}</div>
      <div className="stat-value">{value}</div>
    </div>
  )
}

// ---------- 輕量長條圖（純 SVG，沒有外部套件）----------
function niceMax(v: number): number {
  if (v <= 0) return 100
  const pow = 10 ** Math.floor(Math.log10(v))
  for (const m of [1, 2, 2.5, 5, 10]) if (v <= m * pow) return m * pow
  return 10 * pow
}

function BarChart({ period, series }: { period: ReportPeriod; series: ReportPoint[] }) {
  const { t } = useI18n()
  let points = series
  if (period === 'day') {
    // 小時圖只顯示營業時段：至少 8–20 點，有資料就往外擴
    const used = series.map((p, i) => (p.revenue > 0 ? i : -1)).filter((i) => i >= 0)
    const from = Math.min(8, used[0] ?? 8)
    const to = Math.max(20, used[used.length - 1] ?? 20)
    points = series.slice(from, to + 1)
  }
  const hasData = points.some((p) => p.revenue > 0)
  const hasProfit = points.some((p) => p.profit > 0)

  const W = 760
  const H = 250
  const pad = { l: 56, r: 10, t: 12, b: 34 }
  const iw = W - pad.l - pad.r
  const ih = H - pad.t - pad.b
  const max = niceMax(Math.max(...points.map((p) => p.revenue), 0))
  const slot = iw / points.length
  const barW = Math.min(slot * 0.72, 46)
  const step = Math.ceil(points.length / 16)
  const y = (v: number) => pad.t + ih - (v / max) * ih
  const unit = period === 'day' ? 'h' : ''
  const fmt = (n: number) => (n >= 10000 ? `${Math.round(n / 1000)}k` : n.toLocaleString())

  return (
    <div className="chart-wrap">
      <svg viewBox={`0 0 ${W} ${H}`} className="chart" role="img" aria-label={t('chartTitleDay')}>
        {[0, 0.25, 0.5, 0.75, 1].map((f) => (
          <g key={f}>
            <line className="grid" x1={pad.l} x2={W - pad.r} y1={y(max * f)} y2={y(max * f)} />
            <text className="axis" x={pad.l - 6} y={y(max * f) + 4} textAnchor="end">
              {fmt(Math.round(max * f))}
            </text>
          </g>
        ))}
        {points.map((p, i) => {
          const cx = pad.l + slot * i + slot / 2
          return (
            <g key={p.label}>
              <title>{`${p.label}${unit} — ${t('legendRevenue')} ${money(p.revenue)} · ${t('legendProfit')} ${money(p.profit)} · ${p.orders}`}</title>
              {p.revenue > 0 && (
                <rect className="bar-rev" x={cx - barW / 2} y={y(p.revenue)} width={barW} height={pad.t + ih - y(p.revenue)} rx={3} />
              )}
              {p.profit > 0 && (
                <rect className="bar-profit" x={cx - barW * 0.28} y={y(p.profit)} width={barW * 0.56} height={pad.t + ih - y(p.profit)} rx={2} />
              )}
              {i % step === 0 && (
                <text className="axis" x={cx} y={H - pad.b + 16} textAnchor="middle">
                  {Number(p.label)}
                </text>
              )}
            </g>
          )
        })}
        <text className="axis axis-cap" x={pad.l + iw / 2} y={H - 4} textAnchor="middle">
          {period === 'day' ? t('axisDay') : period === 'month' ? t('axisMonth') : t('axisYear')}
        </text>
      </svg>
      <div className="legend">
        <span><i className="sw sw-rev" /> {t('legendRevenue')}</span>
        {hasProfit && <span><i className="sw sw-profit" /> {t('legendProfit')}</span>}
      </div>
      {!hasData && <div className="chart-empty">{t('chartEmpty')}</div>}
    </div>
  )
}

// ---------- 各品項佔比圓餅圖（純 SVG，沒有外部套件）----------
export type PieMetric = 'revenue' | 'quantity' | 'profit'

const PIE_COLORS = ['#1d5fb4', '#1e8a5a', '#c0392b', '#8e44ad', '#d35400', '#16a085', '#2c3e50', '#b8860b']
const OTHER_COLOR = '#7f8c8d'
const PIE_TOP_N = 8
const PIE_MIN_SHARE = 0.03 // 小於約 3% 的片併進「其他」

export interface PieSlice {
  key: string
  name: string
  value: number
  color: string
}

export function buildPieSlices(items: ReportItem[], metric: PieMetric, otherLabel: string): PieSlice[] {
  const raw = items
    .map((it) => {
      if (metric === 'revenue') return { key: String(it.menu_item_id), name: it.name, value: it.revenue }
      if (metric === 'quantity') return { key: String(it.menu_item_id), name: it.name, value: it.quantity }
      // 盈餘：只算有設定成本、且盈餘 > 0 的品項（圓餅不能畫負的）
      return { key: String(it.menu_item_id), name: it.name, value: it.profit !== null && it.profit > 0 ? it.profit : 0 }
    })
    .filter((s) => s.value > 0)
    .sort((a, b) => b.value - a.value)
  const total = raw.reduce((n, s) => n + s.value, 0)
  if (total <= 0) return []

  const kept: PieSlice[] = []
  let other = 0
  raw.forEach((s, i) => {
    if (i < PIE_TOP_N && s.value / total >= PIE_MIN_SHARE) {
      kept.push({ ...s, color: PIE_COLORS[kept.length % PIE_COLORS.length] })
    } else {
      other += s.value
    }
  })
  if (other > 0) kept.push({ key: 'other', name: otherLabel, value: other, color: OTHER_COLOR })
  return kept
}

function polar(cx: number, cy: number, r: number, deg: number): [number, number] {
  const a = ((deg - 90) * Math.PI) / 180
  return [cx + r * Math.cos(a), cy + r * Math.sin(a)]
}

// 環形切片；100% 時改畫兩個半圓，避免 SVG 弧度起訖相同畫不出來
function donutSlice(cx: number, cy: number, r0: number, r1: number, start: number, end: number): string {
  const sweep = end - start
  if (sweep <= 0) return ''
  if (sweep >= 359.99) {
    const mid = start + 180
    return `${donutSlice(cx, cy, r0, r1, start, mid)} ${donutSlice(cx, cy, r0, r1, mid, start + 360)}`
  }
  const large = sweep > 180 ? 1 : 0
  const [x0, y0] = polar(cx, cy, r1, start)
  const [x1, y1] = polar(cx, cy, r1, end)
  const [x2, y2] = polar(cx, cy, r0, end)
  const [x3, y3] = polar(cx, cy, r0, start)
  return `M ${x0} ${y0} A ${r1} ${r1} 0 ${large} 1 ${x1} ${y1} L ${x2} ${y2} A ${r0} ${r0} 0 ${large} 0 ${x3} ${y3} Z`
}

function formatPieValue(metric: PieMetric, n: number): string {
  return metric === 'quantity' ? n.toLocaleString() : money(n)
}

function PieChart({ items }: { items: ReportItem[] }) {
  const { t } = useI18n()
  const [metric, setMetric] = useState<PieMetric>('revenue')
  const [hovered, setHovered] = useState<string | null>(null)
  const [pinned, setPinned] = useState<string | null>(null)

  const slices = useMemo(() => buildPieSlices(items, metric, t('pieOther')), [items, metric, t])
  const total = slices.reduce((n, s) => n + s.value, 0)
  const activeKey = pinned ?? hovered

  let angle = 0
  const arcs = slices.map((s) => {
    const start = angle
    const sweep = (s.value / total) * 360
    angle += sweep
    return { ...s, start, end: angle, pct: (100 * s.value) / total }
  })
  // 最後一片接到 360，避免小數誤差留下縫
  if (arcs.length) arcs[arcs.length - 1].end = 360
  const active = arcs.find((s) => s.key === activeKey) ?? null

  const cx = 100
  const cy = 100
  const r1 = 92
  const r0 = 56

  return (
    <div className="pie-panel">
      <div className="pie-head">
        <h3>{t('pieTitle')}</h3>
        <div className="pie-metrics" role="group" aria-label={t('pieTitle')}>
          {(['revenue', 'quantity', 'profit'] as PieMetric[]).map((m) => (
            <button
              key={m}
              type="button"
              className={metric === m ? 'tab active' : 'tab'}
              onClick={() => {
                setMetric(m)
                setPinned(null)
                setHovered(null)
              }}
            >
              {m === 'revenue' ? t('pieMetricRevenue') : m === 'quantity' ? t('pieMetricQty') : t('pieMetricProfit')}
            </button>
          ))}
        </div>
      </div>
      {metric === 'profit' && <p className="muted pie-note">{t('pieProfitNote')}</p>}
      {slices.length === 0 ? (
        <div className="pie-empty">{t('pieEmpty')}</div>
      ) : (
        <div className="pie-body" onMouseLeave={() => setHovered(null)}>
          <svg viewBox="0 0 200 200" className="pie" role="img" aria-label={t('pieTitle')}>
            {arcs.map((s) => (
              <path
                key={s.key}
                d={donutSlice(cx, cy, r0, r1, s.start, s.end)}
                fill={s.color}
                className={`pie-slice ${activeKey && activeKey !== s.key ? 'is-dim' : ''} ${activeKey === s.key ? 'is-on' : ''}`}
                onMouseEnter={() => setHovered(s.key)}
                onClick={() => setPinned((cur) => (cur === s.key ? null : s.key))}
              >
                <title>{`${s.name} — ${s.pct.toFixed(1)}% — ${formatPieValue(metric, s.value)}`}</title>
              </path>
            ))}
            <text className="pie-center-value" x={cx} y={active ? cy - 4 : cy + 2} textAnchor="middle">
              {active ? `${active.pct.toFixed(1)}%` : formatPieValue(metric, total)}
            </text>
            <text className="pie-center-label" x={cx} y={active ? cy + 14 : cy + 16} textAnchor="middle">
              {active ? (active.name.length > 8 ? active.name.slice(0, 7) + '…' : active.name) : metric === 'revenue' ? t('pieMetricRevenue') : metric === 'quantity' ? t('pieMetricQty') : t('pieMetricProfit')}
            </text>
          </svg>
          <ul className="pie-legend">
            {arcs.map((s) => (
              <li
                key={s.key}
                className={activeKey === s.key ? 'is-on' : ''}
                title={`${s.name} — ${s.pct.toFixed(1)}% — ${formatPieValue(metric, s.value)}`}
                onMouseEnter={() => setHovered(s.key)}
                onClick={() => setPinned((cur) => (cur === s.key ? null : s.key))}
              >
                <i className="pie-swatch" style={{ background: s.color }} />
                <span className="pie-legend-name">{s.name}</span>
                <span className="pie-legend-meta">
                  {s.pct.toFixed(1)}% · {formatPieValue(metric, s.value)}
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}

// ---------- 各品項表格（可排序）----------
type SortKey = 'name' | 'quantity' | 'revenue' | 'cost' | 'profit'

function ItemsTable({ items }: { items: ReportItem[] }) {
  const { t } = useI18n()
  const [sort, setSort] = useState<{ key: SortKey; dir: 'asc' | 'desc' }>({ key: 'revenue', dir: 'desc' })

  const sorted = useMemo(() => {
    const arr = [...items]
    const sign = sort.dir === 'asc' ? 1 : -1
    arr.sort((a, b) => {
      if (sort.key === 'name') return sign * a.name.localeCompare(b.name)
      const av = a[sort.key]
      const bv = b[sort.key]
      // 未設定成本（null）永遠排最後
      if (av === null && bv === null) return 0
      if (av === null) return 1
      if (bv === null) return -1
      return sign * (av - bv)
    })
    return arr
  }, [items, sort])

  const head = (key: SortKey, label: string, num = true) => (
    <th className={num ? 'num' : ''}>
      <button className="th-btn" onClick={() => setSort((s) => ({ key, dir: s.key === key && s.dir === 'desc' ? 'asc' : 'desc' }))}>
        {label}
        {sort.key === key ? (sort.dir === 'desc' ? ' ▼' : ' ▲') : ''}
      </button>
    </th>
  )

  return (
    <div className="panel">
      <div className="row">
        <h3>{t('itemsTitle')}</h3>
        <span className="muted">{t('sortHint')}</span>
      </div>
      <table className="items-table">
        <thead>
          <tr>
            {head('name', t('colItem'), false)}
            {head('quantity', t('colQty'))}
            {head('revenue', t('colRevenue'))}
            {head('cost', t('colCost'))}
            {head('profit', t('colProfit'))}
          </tr>
        </thead>
        <tbody>
          {sorted.length === 0 && (
            <tr>
              <td colSpan={5} className="muted">{t('chartEmpty')}</td>
            </tr>
          )}
          {sorted.map((it) => (
            <tr key={it.menu_item_id}>
              <td>{it.name}</td>
              <td className="num">{it.quantity.toLocaleString()}</td>
              <td className="num">{money(it.revenue)}</td>
              {it.cost === null ? (
                <td className="num unset" colSpan={2}>{t('costUnset')}</td>
              ) : (
                <>
                  <td className="num">{money(it.cost)}</td>
                  <td className={`num ${it.profit! < 0 ? 'neg' : ''}`}>{money(it.profit!)}</td>
                </>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

// ---------- CSV：在瀏覽器裡產生並下載，不經過任何伺服器 ----------
function csvCell(v: string | number | null): string {
  if (v === null) return ''
  let s = String(v)
  if (/^[=+\-@]/.test(s) && typeof v === 'string') s = `'${s}` // 避免 Excel 把品項名稱當成公式
  return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s
}

function downloadCsv(report: StoreReport, storeName: string, t: ReturnType<typeof useI18n>['t']) {
  const periodName = report.period === 'day' ? t('periodDay') : report.period === 'month' ? t('periodMonth') : t('periodYear')
  const rows: (string | number | null)[][] = [
    [t('csvStore'), storeName],
    [t('csvPeriod'), `${periodName} ${report.date}`],
    [t('csvRange'), `${report.start_date} ~ ${report.end_date}`],
    [],
    [t('cardOrders'), t('cardRevenue'), t('cardCost'), t('cardProfit'), t('cardMargin')],
    [
      report.totals.order_count,
      report.totals.revenue,
      report.totals.costed_revenue > 0 ? report.totals.cost : null,
      report.totals.costed_revenue > 0 ? report.totals.profit : null,
      report.totals.margin_pct === null ? null : `${report.totals.margin_pct}%`,
    ],
    [],
    [t('colItem'), t('colQty'), t('colRevenue'), t('colCost'), t('colProfit')],
    ...report.items.map((i) => [i.name, i.quantity, i.revenue, i.cost ?? t('costUnset'), i.profit]),
    [],
    [report.period === 'day' ? t('axisDay') : report.period === 'month' ? t('axisMonth') : t('axisYear'), t('cardOrders'), t('colRevenue'), t('colProfit')],
    ...report.series.map((p) => [p.label, p.orders, p.revenue, p.profit]),
  ]
  const csv = '\ufeff' + rows.map((r) => r.map(csvCell).join(',')).join('\r\n') + '\r\n' // BOM：Excel 開中文不亂碼
  const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }))
  const a = document.createElement('a')
  a.href = url
  a.download = `queueless-report-${storeName}-${report.period}-${report.date}.csv`
  document.body.appendChild(a)
  a.click()
  a.remove()
  URL.revokeObjectURL(url)
}
