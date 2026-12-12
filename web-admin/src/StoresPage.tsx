import { useEffect, useState, type FormEvent } from 'react'
import { createStore, getAdminStores, updateStore, type AdminStore, type StoreWrite } from './api'
import { useI18n } from './i18n'

// 店家管理：列表、新增、編輯（名稱 / 類別 / 標籤 / 位置 / 座標 / 簡介）、營業 / 休息、對學生隱藏
export default function StoresPage() {
  const { t, tError } = useI18n()
  const [stores, setStores] = useState<AdminStore[]>([])
  const [q, setQ] = useState('')
  const [editing, setEditing] = useState<AdminStore | 'new' | null>(null)
  const [viewHours, setViewHours] = useState<AdminStore | null>(null)
  const [error, setError] = useState('')

  const load = () =>
    getAdminStores()
      .then((d) => {
        setStores(d)
        setError('')
      })
      .catch((e: Error) => setError(e.message))
  useEffect(() => {
    load()
  }, [])

  const patch = async (s: AdminStore, data: StoreWrite) => {
    try {
      const updated = await updateStore(s.id, data)
      setStores((prev) => prev.map((x) => (x.id === updated.id ? updated : x)))
    } catch (e) {
      setError((e as Error).message)
    }
  }

  const keyword = q.trim().toLowerCase()
  const shown = keyword
    ? stores.filter((s) => `${s.name} ${s.category} ${s.tags.join(' ')} ${s.building}`.toLowerCase().includes(keyword))
    : stores

  return (
    <section>
      <div className="page-head">
        <h2>{t('storesTitle')}</h2>
        <button type="button" className="btn primary" onClick={() => setEditing('new')}>
          {t('addStore')}
        </button>
      </div>
      <p className="muted small">{t('hiddenHint')}</p>
      <input className="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder={t('searchStores')} />
      {error && <p className="error">{tError(error)}</p>}
      <div className="card table-card">
        <table className="table">
          <thead>
            <tr>
              <th className="num">ID</th>
              <th>{t('colStore')}</th>
              <th>{t('colCategory')}</th>
              <th>{t('colBuilding')}</th>
              <th className="num">{t('colWait')}</th>
              <th className="num">{t('colToday')}</th>
              <th className="num">{t('colMenu')}</th>
              <th>{t('colHours')}</th>
              <th>{t('colStatus')}</th>
              <th>{t('colActions')}</th>
            </tr>
          </thead>
          <tbody>
            {shown.map((s) => (
              <tr key={s.id} className={s.is_hidden ? 'is-dim' : ''}>
                <td className="num muted">{s.id}</td>
                <td>
                  <strong>{s.name}</strong>
                  {s.tags.length > 0 && <div className="tags">{s.tags.map((tag) => <span key={tag} className="tag">{tag}</span>)}</div>}
                </td>
                <td>{s.category}</td>
                <td className="muted">{s.building || '—'}</td>
                <td className="num">
                  <span className={`dot dot-${s.open_now ? s.crowd_level : 'closed'}`} />
                  {t('minutes', { n: s.estimated_wait_minutes })}
                </td>
                <td className="num">{s.today_order_count}</td>
                <td className="num">{t('items', { n: s.menu_item_count })}</td>
                <td className="hours-cell">
                  {s.has_hours ? (
                    <>
                      <div>{t('hoursToday', { h: rangesText(s.today_ranges, t) })}</div>
                      <span className={`pill ${s.hours_verified ? 'pill-ok' : 'pill-warn'}`}>
                        {s.hours_verified ? t('hoursVerified') : t('hoursEstimated')}
                      </span>
                      <button type="button" className="btn small" onClick={() => setViewHours(s)}>
                        {t('hoursView')}
                      </button>
                    </>
                  ) : (
                    <span className="muted">{t('hoursNone')}</span>
                  )}
                </td>
                <td>
                  <span className={`pill ${s.open_now ? 'pill-ok' : 'pill-off'}`}>
                    {s.open_now ? t('open') : s.closed_reason === 'paused' ? t('paused') : t('closed')}
                  </span>
                  {s.is_hidden && <span className="pill pill-warn">{t('hidden')}</span>}
                </td>
                <td className="actions">
                  <button type="button" className="btn small" onClick={() => setEditing(s)}>
                    {t('edit')}
                  </button>
                  <button type="button" className="btn small" onClick={() => patch(s, { is_open: !s.is_open })}>
                    {s.is_open ? t('setClosed') : t('setOpen')}
                  </button>
                  <button type="button" className="btn small" onClick={() => patch(s, { is_hidden: !s.is_hidden })}>
                    {s.is_hidden ? t('unhide') : t('hide')}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {viewHours && <HoursDialog store={viewHours} onClose={() => setViewHours(null)} />}
      {editing && (
        <StoreDialog
          store={editing === 'new' ? null : editing}
          onClose={() => setEditing(null)}
          onSaved={(saved) => {
            setStores((prev) => (prev.some((x) => x.id === saved.id) ? prev.map((x) => (x.id === saved.id ? saved : x)) : [...prev, saved]))
            setEditing(null)
          }}
        />
      )}
    </section>
  )
}

type TFn = ReturnType<typeof useI18n>['t']
const DAYS = ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun'] as const
const rangesText = (ranges: string[][], t: TFn) =>
  ranges.length === 0 ? t('hoursClosedDay') : ranges.map(([a, b]) => `${a}–${b}`).join(t('hoursSep'))

// 營業時間（唯讀）：每週時間表 + 查證狀態與來源。管理員不能改，店家自己在店家端改。
function HoursDialog({ store, onClose }: { store: AdminStore; onClose: () => void }) {
  const { t } = useI18n()
  return (
    <div className="dialog-backdrop" onClick={onClose}>
      <div className="card dialog" onClick={(e) => e.stopPropagation()}>
        <h3>
          {t('hoursTitle')}・{store.name}{' '}
          <span className={`pill ${store.hours_verified ? 'pill-ok' : 'pill-warn'}`}>
            {store.hours_verified ? t('hoursVerified') : t('hoursEstimated')}
          </span>
        </h3>
        <table className="table hours-table">
          <tbody>
            {DAYS.map((day) => (
              <tr key={day}>
                <th>{t(`day.${day}`)}</th>
                <td>{rangesText(store.opening_hours?.[day] ?? [], t)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {store.hours_note && <p className="muted small">{t('hoursNote')}：{store.hours_note}</p>}
        {store.hours_source && <p className="muted small hours-src">{t('hoursSource')}：{store.hours_source}</p>}
        <p className="muted small">{t('hoursReadOnly')}</p>
        <div className="dialog-actions">
          <button type="button" className="btn" onClick={onClose}>
            {t('close')}
          </button>
        </div>
      </div>
    </div>
  )
}

function StoreDialog({ store, onClose, onSaved }: { store: AdminStore | null; onClose: () => void; onSaved: (s: AdminStore) => void }) {
  const { t, tError } = useI18n()
  const [name, setName] = useState(store?.name ?? '')
  const [category, setCategory] = useState(store?.category ?? '')
  const [tags, setTags] = useState(store?.tags.join(', ') ?? '')
  const [building, setBuilding] = useState(store?.building ?? '')
  const [lat, setLat] = useState(store?.latitude?.toString() ?? '')
  const [lng, setLng] = useState(store?.longitude?.toString() ?? '')
  const [description, setDescription] = useState(store?.description ?? '')
  const [isOpen, setIsOpen] = useState(store?.is_open ?? true)
  const [isHidden, setIsHidden] = useState(store?.is_hidden ?? false)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const num = (v: string) => (v.trim() === '' ? null : Number(v))
  const coordsOk = [lat, lng].every((v) => v.trim() === '' || Number.isFinite(Number(v)))

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    setBusy(true)
    setError('')
    const data: StoreWrite = {
      name: name.trim(),
      category: category.trim(),
      tags: tags.split(/[,，]/).map((x) => x.trim()).filter(Boolean),
      building: building.trim(),
      latitude: num(lat),
      longitude: num(lng),
      description: description.trim(),
      is_open: isOpen,
      is_hidden: isHidden,
    }
    try {
      onSaved(store ? await updateStore(store.id, data) : await createStore(data))
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="dialog-backdrop" onClick={onClose}>
      <form className="card dialog" onClick={(e) => e.stopPropagation()} onSubmit={submit}>
        <h3>{store ? `${t('editStore')}・${store.name}` : t('newStore')}</h3>
        <div className="grid2">
          <label className="field">
            {t('fName')}
            <input value={name} onChange={(e) => setName(e.target.value)} maxLength={40} required />
          </label>
          <label className="field">
            {t('fCategory')}
            <input value={category} onChange={(e) => setCategory(e.target.value)} maxLength={20} required />
          </label>
          <label className="field span2">
            {t('fTags')}
            <input value={tags} onChange={(e) => setTags(e.target.value)} />
          </label>
          <label className="field span2">
            {t('fBuilding')}
            <input value={building} onChange={(e) => setBuilding(e.target.value)} maxLength={40} />
          </label>
          <label className="field">
            {t('fLat')}
            <input value={lat} onChange={(e) => setLat(e.target.value)} inputMode="decimal" placeholder="24.98" />
          </label>
          <label className="field">
            {t('fLng')}
            <input value={lng} onChange={(e) => setLng(e.target.value)} inputMode="decimal" placeholder="121.57" />
          </label>
          <label className="field span2">
            {t('fDescription')}
            <textarea value={description} onChange={(e) => setDescription(e.target.value)} maxLength={200} rows={2} />
          </label>
        </div>
        <label className="check">
          <input type="checkbox" checked={isOpen} onChange={(e) => setIsOpen(e.target.checked)} /> {t('fOpen')}
        </label>
        <label className="check">
          <input type="checkbox" checked={isHidden} onChange={(e) => setIsHidden(e.target.checked)} /> {t('fHidden')}
        </label>
        {!store && <p className="muted small">{t('newStoreMenuNote')}</p>}
        {error && <p className="error">{tError(error)}</p>}
        <div className="dialog-actions">
          <button type="button" className="btn" onClick={onClose}>
            {t('cancel')}
          </button>
          <button type="submit" className="btn primary" disabled={busy || !name.trim() || !category.trim() || !coordsOk}>
            {t('save')}
          </button>
        </div>
      </form>
    </div>
  )
}
