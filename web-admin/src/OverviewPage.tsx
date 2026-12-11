import { useEffect, useState } from 'react'
import { getOverview, type Overview } from './api'
import { useI18n } from './i18n'

// 總覽：今天訂單、營收、進行中訂單、營業中店家、註冊學生、今天最熱門的店。每 10 秒更新。
export default function OverviewPage() {
  const { t, tError, lang } = useI18n()
  const [data, setData] = useState<Overview | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    const load = () =>
      getOverview()
        .then((d) => {
          setData(d)
          setError('')
        })
        .catch((e: Error) => setError(e.message))
    load()
    const timer = setInterval(load, 10_000)
    return () => clearInterval(timer)
  }, [])

  const money = (n: number) => `NT$${n.toLocaleString(lang)}`
  const max = Math.max(1, ...(data?.top_stores.map((s) => s.orders) ?? [1]))

  return (
    <section>
      <div className="page-head">
        <h2>{t('overviewTitle')}</h2>
        {data && <span className="muted">{t('overviewDate', { d: data.business_date })}</span>}
      </div>
      {error && <p className="error">{tError(error)}</p>}
      {data && (
        <>
          <div className="stats">
            <Stat icon="🧾" label={t('statTodayOrders')} value={data.today_orders.toLocaleString(lang)} sub={t('statTodayOrdersSub', { n: data.today_online_orders })} />
            <Stat icon="💰" label={t('statRevenue')} value={money(data.today_revenue)} sub={t('statRevenueSub')} />
            <Stat icon="⏳" label={t('statActive')} value={String(data.active_orders)} sub={t('statActiveSub')} />
            <Stat icon="🏪" label={t('statStoresOpen')} value={`${data.stores_open} / ${data.stores_total}`} sub={t('statStoresOpenSub', { total: data.stores_total, hidden: data.stores_hidden })} />
            <Stat icon="🎓" label={t('statStudents')} value={String(data.students_registered)} sub={t('statStudentsSub', { n: data.store_accounts })} />
          </div>
          <div className="card">
            <h3>{t('topStores')}</h3>
            {data.top_stores.length === 0 ? (
              <p className="muted">{t('noOrdersToday')}</p>
            ) : (
              <table className="table">
                <thead>
                  <tr>
                    <th className="num">{t('colRank')}</th>
                    <th>{t('colStore')}</th>
                    <th className="bar-col" />
                    <th className="num">{t('colOrders')}</th>
                    <th className="num">{t('colRevenue')}</th>
                  </tr>
                </thead>
                <tbody>
                  {data.top_stores.map((s, i) => (
                    <tr key={s.store_id}>
                      <td className="num">{i + 1}</td>
                      <td>{s.name}</td>
                      <td className="bar-col">
                        <div className="bar" style={{ width: `${(s.orders / max) * 100}%` }} />
                      </td>
                      <td className="num">{s.orders}</td>
                      <td className="num">{money(s.revenue)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </>
      )}
    </section>
  )
}

function Stat({ icon, label, value, sub }: { icon: string; label: string; value: string; sub: string }) {
  return (
    <div className="card stat">
      <div className="stat-label">
        <span aria-hidden="true">{icon}</span> {label}
      </div>
      <div className="stat-value">{value}</div>
      <div className="muted small">{sub}</div>
    </div>
  )
}
