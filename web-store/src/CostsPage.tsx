import { useCallback, useEffect, useState } from 'react'
import { getMenuAdmin, setItemCost, setItemPrep, type MenuItemAdmin, type StoreAdmin } from './api'
import { useI18n } from './i18n'

interface Props {
  store: StoreAdmin
}

const costText = (i: MenuItemAdmin) => (i.unit_cost === null ? '' : String(i.unit_cost))
const prepText = (i: MenuItemAdmin) => (i.default_prep_minutes === null ? '' : String(i.default_prep_minutes))
// 「套用平均」：平均是一位小數，預設製餐時間是整數分鐘 → 四捨五入，最少 1 分
const roundedAverage = (i: MenuItemAdmin) =>
  i.avg_prep_minutes_30d === null ? null : Math.max(1, Math.min(120, Math.round(i.avg_prep_minutes_30d)))

// 品項設定：每個品項的單位成本（報表算盈餘）與預設製餐時間（預估等待 / 預計完成時間的依據），
// 以及近 30 天實際平均出餐時間。「套用平均」把平均四捨五入後填進預設製餐時間。
// 只存在這家店自己的資料庫，不會傳給 Queueless，學生端 API 也看不到。
export default function CostsPage({ store }: Props) {
  const { t, tError } = useI18n()
  const [items, setItems] = useState<MenuItemAdmin[]>([])
  const [costDrafts, setCostDrafts] = useState<Record<number, string>>({})
  const [prepDrafts, setPrepDrafts] = useState<Record<number, string>>({})
  const [rowError, setRowError] = useState<Record<number, string>>({})
  const [savedId, setSavedId] = useState<number | null>(null)
  const [error, setError] = useState('')

  const syncDrafts = (list: MenuItemAdmin[]) => {
    setCostDrafts(Object.fromEntries(list.map((i) => [i.id, costText(i)])))
    setPrepDrafts(Object.fromEntries(list.map((i) => [i.id, prepText(i)])))
  }

  const load = useCallback(() => {
    getMenuAdmin(store.id)
      .then((list) => {
        setItems(list)
        syncDrafts(list)
        setError('')
      })
      .catch((e: Error) => setError(e.message))
  }, [store.id])

  useEffect(load, [load])

  const replaceItem = (updated: MenuItemAdmin) => {
    setItems((list) => list.map((i) => (i.id === updated.id ? updated : i)))
    setCostDrafts((d) => ({ ...d, [updated.id]: costText(updated) }))
    setPrepDrafts((d) => ({ ...d, [updated.id]: prepText(updated) }))
  }

  const flashSaved = (id: number) => {
    setSavedId(id)
    setTimeout(() => setSavedId((cur) => (cur === id ? null : cur)), 2000)
  }

  // 解析輸入：空字串 = 清除（null）；不合法回傳 undefined
  const parseIntOrNull = (raw: string, min: number, max: number): number | null | undefined => {
    const s = raw.trim()
    if (s === '') return null
    if (!/^\d+$/.test(s) || Number(s) < min || Number(s) > max) return undefined
    return Number(s)
  }

  const save = async (item: MenuItemAdmin) => {
    const costDirty = (costDrafts[item.id] ?? '').trim() !== costText(item)
    const prepDirty = (prepDrafts[item.id] ?? '').trim() !== prepText(item)
    const cost = parseIntOrNull(costDrafts[item.id] ?? '', 0, 100000)
    const prep = parseIntOrNull(prepDrafts[item.id] ?? '', 1, 120)
    if (costDirty && cost === undefined) {
      setRowError((e) => ({ ...e, [item.id]: t('costInvalid') }))
      return
    }
    if (prepDirty && prep === undefined) {
      setRowError((e) => ({ ...e, [item.id]: t('prepInvalid') }))
      return
    }
    setRowError((e) => ({ ...e, [item.id]: '' }))
    try {
      let updated = item
      if (costDirty) updated = await setItemCost(store.id, item.id, cost ?? null)
      if (prepDirty) updated = await setItemPrep(store.id, item.id, prep ?? null)
      replaceItem(updated)
      flashSaved(item.id)
    } catch (e) {
      setRowError((r) => ({ ...r, [item.id]: tError((e as Error).message) }))
    }
  }

  const applyAverage = async (item: MenuItemAdmin) => {
    const avg = roundedAverage(item)
    if (avg === null) return
    setRowError((e) => ({ ...e, [item.id]: '' }))
    try {
      replaceItem(await setItemPrep(store.id, item.id, avg))
      flashSaved(item.id)
    } catch (e) {
      setRowError((r) => ({ ...r, [item.id]: tError((e as Error).message) }))
    }
  }

  const missing = items.filter((i) => i.unit_cost === null).length

  return (
    <section className="costs">
      <div className="privacy-note" role="note">
        {t('privacyNote')}
      </div>
      <h2 className="section-title">{t('costsTitle')}</h2>
      <p className="muted">{t('costsHint')}</p>
      <p className="muted">{t('prepHint')}</p>
      {error && <p className="error-inline">{tError(error)}</p>}
      {items.length > 0 && (
        <p className={missing > 0 ? 'note-warn' : 'note-ok'}>
          {missing > 0 ? t('costsMissing', { n: missing }) : t('costsAllSet')}
        </p>
      )}
      <div className="panel table-scroll">
        <table className="items-table">
          <thead>
            <tr>
              <th>{t('colItem')}</th>
              <th className="num">{t('colPrice')}</th>
              <th className="num">{t('colUnitCost')}</th>
              <th className="num">{t('colUnitProfit')}</th>
              <th className="num">{t('colDefaultPrep')}</th>
              <th className="num">{t('colAvgPrep30d')}</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {items.map((item) => {
              const costDraft = costDrafts[item.id] ?? ''
              const prepDraft = prepDrafts[item.id] ?? ''
              const dirty = costDraft.trim() !== costText(item) || prepDraft.trim() !== prepText(item)
              const unitProfit = item.unit_cost === null ? null : item.price - item.unit_cost
              const avg = roundedAverage(item)
              const avgApplied = avg !== null && item.default_prep_minutes === avg && !dirty
              return (
                <tr key={item.id}>
                  <td>{item.name}</td>
                  <td className="num">NT${item.price}</td>
                  <td className="num">
                    <span className="cost-input">
                      NT$
                      <input
                        type="text"
                        inputMode="numeric"
                        value={costDraft}
                        placeholder={t('costUnset')}
                        aria-label={`${item.name} ${t('colUnitCost')}`}
                        onChange={(e) => setCostDrafts((d) => ({ ...d, [item.id]: e.target.value }))}
                        onKeyDown={(e) => e.key === 'Enter' && save(item)}
                      />
                    </span>
                  </td>
                  <td className={`num ${unitProfit !== null && unitProfit < 0 ? 'neg' : ''}`}>
                    {unitProfit === null ? <span className="unset">{t('costUnset')}</span> : `NT$${unitProfit}`}
                  </td>
                  <td className="num">
                    <span className="cost-input prep-input">
                      <input
                        type="text"
                        inputMode="numeric"
                        value={prepDraft}
                        placeholder={t('prepUnset', { m: store.prep_minutes_setting })}
                        aria-label={`${item.name} ${t('colDefaultPrep')}`}
                        onChange={(e) => setPrepDrafts((d) => ({ ...d, [item.id]: e.target.value }))}
                        onKeyDown={(e) => e.key === 'Enter' && save(item)}
                      />
                      {t('prepUnit')}
                    </span>
                  </td>
                  <td className="num avg-prep">
                    {item.avg_prep_minutes_30d === null ? (
                      <span className="unset">{t('avgPrepNone')}</span>
                    ) : (
                      <>
                        <div>
                          {item.avg_prep_minutes_30d.toFixed(1)} {t('prepUnit')}
                          <span className="muted small"> （{t('sampleCount', { n: item.prep_sample_count })}）</span>
                        </div>
                        <button
                          className="link-btn apply-avg"
                          disabled={avgApplied}
                          onClick={() => applyAverage(item)}
                          title={t('applyAverageTitle', { m: avg ?? 0 })}
                        >
                          {avgApplied ? t('averageApplied') : t('applyAverage')}
                        </button>
                      </>
                    )}
                  </td>
                  <td className="num">
                    {savedId === item.id && !dirty ? (
                      <span className="saved">{t('saved')}</span>
                    ) : (
                      <button className="csv-btn" disabled={!dirty} onClick={() => save(item)}>
                        {t('save')}
                      </button>
                    )}
                    {rowError[item.id] && <div className="error-inline">{rowError[item.id]}</div>}
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
    </section>
  )
}
