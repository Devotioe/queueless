import { useCallback, useEffect, useState } from 'react'
import { getMenuAdmin, setItemCost, type MenuItemAdmin, type StoreAdmin } from './api'
import { useI18n } from './i18n'

interface Props {
  store: StoreAdmin
}

// 品項成本設定：每個品項賣一份的成本。只存在這家店自己的資料庫，不會傳給 Queueless，學生端 API 也看不到。
export default function CostsPage({ store }: Props) {
  const { t, tError } = useI18n()
  const [items, setItems] = useState<MenuItemAdmin[]>([])
  const [drafts, setDrafts] = useState<Record<number, string>>({})
  const [rowError, setRowError] = useState<Record<number, string>>({})
  const [savedId, setSavedId] = useState<number | null>(null)
  const [error, setError] = useState('')

  const load = useCallback(() => {
    getMenuAdmin(store.id)
      .then((list) => {
        setItems(list)
        setDrafts(Object.fromEntries(list.map((i) => [i.id, i.unit_cost === null ? '' : String(i.unit_cost)])))
        setError('')
      })
      .catch((e: Error) => setError(e.message))
  }, [store.id])

  useEffect(load, [load])

  const save = async (item: MenuItemAdmin) => {
    const raw = (drafts[item.id] ?? '').trim()
    let value: number | null = null
    if (raw !== '') {
      if (!/^\d+$/.test(raw) || Number(raw) > 100000) {
        setRowError((e) => ({ ...e, [item.id]: t('costInvalid') }))
        return
      }
      value = Number(raw)
    }
    setRowError((e) => ({ ...e, [item.id]: '' }))
    try {
      const updated = await setItemCost(store.id, item.id, value)
      setItems((list) => list.map((i) => (i.id === updated.id ? updated : i)))
      setSavedId(item.id)
      setTimeout(() => setSavedId((cur) => (cur === item.id ? null : cur)), 2000)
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
      {error && <p className="error-inline">{tError(error)}</p>}
      {items.length > 0 && (
        <p className={missing > 0 ? 'note-warn' : 'note-ok'}>
          {missing > 0 ? t('costsMissing', { n: missing }) : t('costsAllSet')}
        </p>
      )}
      <div className="panel">
        <table className="items-table">
          <thead>
            <tr>
              <th>{t('colItem')}</th>
              <th className="num">{t('colPrice')}</th>
              <th className="num">{t('colUnitCost')}</th>
              <th className="num">{t('colUnitProfit')}</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {items.map((item) => {
              const draft = drafts[item.id] ?? ''
              const dirty = draft.trim() !== (item.unit_cost === null ? '' : String(item.unit_cost))
              const unitProfit = item.unit_cost === null ? null : item.price - item.unit_cost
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
                        value={draft}
                        placeholder={t('costUnset')}
                        aria-label={`${item.name} ${t('colUnitCost')}`}
                        onChange={(e) => setDrafts((d) => ({ ...d, [item.id]: e.target.value }))}
                        onKeyDown={(e) => e.key === 'Enter' && save(item)}
                      />
                    </span>
                    {rowError[item.id] && <div className="error-inline">{rowError[item.id]}</div>}
                  </td>
                  <td className={`num ${unitProfit !== null && unitProfit < 0 ? 'neg' : ''}`}>
                    {unitProfit === null ? <span className="unset">{t('costUnset')}</span> : `NT$${unitProfit}`}
                  </td>
                  <td className="num">
                    {savedId === item.id && !dirty ? (
                      <span className="saved">{t('saved')}</span>
                    ) : (
                      <button className="csv-btn" disabled={!dirty} onClick={() => save(item)}>
                        {t('save')}
                      </button>
                    )}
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
