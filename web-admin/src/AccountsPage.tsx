import { useEffect, useState, type FormEvent } from 'react'
import { createAccount, formatDate, getAccounts, getAdminStores, resetPassword, updateAccount, type Account, type AdminStore, type Role } from './api'
import { useI18n } from './i18n'

const ROLES: Role[] = ['student', 'store', 'admin']

// 帳號管理：依角色篩選、搜尋；新增帳號（店家帳號要綁店）；重設密碼；啟用 / 停用；改角色
export default function AccountsPage({ myId }: { myId: number }) {
  const { t, tError, lang } = useI18n()
  const [accounts, setAccounts] = useState<Account[]>([])
  const [stores, setStores] = useState<AdminStore[]>([])
  const [role, setRole] = useState<Role | ''>('')
  const [q, setQ] = useState('')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [creating, setCreating] = useState(false)
  const [resetting, setResetting] = useState<Account | null>(null)

  useEffect(() => {
    getAdminStores().then(setStores).catch(() => {})
  }, [])
  useEffect(() => {
    const timer = setTimeout(() => {
      getAccounts(role, q)
        .then((d) => {
          setAccounts(d)
          setError('')
        })
        .catch((e: Error) => setError(e.message))
    }, 200)
    return () => clearTimeout(timer)
  }, [role, q])

  const replace = (a: Account) => setAccounts((prev) => prev.map((x) => (x.id === a.id ? a : x)))
  const patch = async (a: Account, data: Parameters<typeof updateAccount>[1]) => {
    setNotice('')
    try {
      replace(await updateAccount(a.id, data))
      setError('')
    } catch (e) {
      setError((e as Error).message)
    }
  }
  const roleLabel = (r: Role) => t(`role_${r}` as 'role_student')

  return (
    <section>
      <div className="page-head">
        <h2>{t('accountsTitle')}</h2>
        <button type="button" className="btn primary" onClick={() => setCreating(true)}>
          {t('addAccount')}
        </button>
      </div>
      <div className="filters">
        <div className="segmented" role="radiogroup">
          {(['', ...ROLES] as (Role | '')[]).map((r) => (
            <button key={r || 'all'} type="button" className={role === r ? 'is-on' : ''} aria-checked={role === r} role="radio" onClick={() => setRole(r)}>
              {r ? roleLabel(r) : t('allRoles')}
            </button>
          ))}
        </div>
        <input className="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder={t('searchAccounts')} />
        <span className="muted small">{t('count', { n: accounts.length })}</span>
      </div>
      {error && <p className="error">{tError(error)}</p>}
      {notice && <p className="success">{notice}</p>}
      <div className="card table-card">
        <table className="table">
          <thead>
            <tr>
              <th>{t('colLogin')}</th>
              <th>{t('colName')}</th>
              <th>{t('colRole')}</th>
              <th>{t('colBoundStore')}</th>
              <th>{t('colStatus')}</th>
              <th>{t('colCreated')}</th>
              <th>{t('colActions')}</th>
            </tr>
          </thead>
          <tbody>
            {accounts.map((a) => {
              const me = a.id === myId
              return (
                <tr key={a.id} className={a.is_active ? '' : 'is-dim'}>
                  <td className="mono">{a.login}</td>
                  <td>
                    {a.display_name}
                    {me && <span className="muted">{t('you')}</span>}
                  </td>
                  <td>
                    <select
                      className={`role-select role-${a.role}`}
                      value={a.role}
                      disabled={me}
                      aria-label={t('changeRole')}
                      onChange={(e) => {
                        const next = e.target.value as Role
                        if (next === 'store') {
                          const sid = a.store_id ?? stores[0]?.id ?? null
                          patch(a, { role: next, store_id: sid })
                        } else patch(a, { role: next })
                      }}
                    >
                      {ROLES.map((r) => (
                        <option key={r} value={r}>
                          {roleLabel(r)}
                        </option>
                      ))}
                    </select>
                  </td>
                  <td>
                    {a.role === 'store' ? (
                      <select value={a.store_id ?? ''} onChange={(e) => patch(a, { store_id: Number(e.target.value) })}>
                        {stores.map((s) => (
                          <option key={s.id} value={s.id}>
                            {s.name}
                          </option>
                        ))}
                      </select>
                    ) : (
                      <span className="muted">—</span>
                    )}
                  </td>
                  <td>
                    <span className={`pill ${a.is_active ? 'pill-ok' : 'pill-off'}`}>{a.is_active ? t('active') : t('inactive')}</span>
                  </td>
                  <td className="muted">{formatDate(a.created_at, lang)}</td>
                  <td className="actions">
                    <button type="button" className="btn small" onClick={() => setResetting(a)}>
                      {t('resetPassword')}
                    </button>
                    <button
                      type="button"
                      className="btn small"
                      disabled={me}
                      onClick={() => {
                        if (a.is_active && !window.confirm(t('confirmDeactivate', { login: a.login }))) return
                        patch(a, { is_active: !a.is_active })
                      }}
                    >
                      {a.is_active ? t('deactivate') : t('activate')}
                    </button>
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
        {accounts.length === 0 && <p className="muted center">{t('noAccounts')}</p>}
      </div>
      {creating && (
        <CreateDialog
          stores={stores}
          onClose={() => setCreating(false)}
          onCreated={(a) => {
            setAccounts((prev) => [...prev, a])
            setCreating(false)
          }}
        />
      )}
      {resetting && (
        <ResetDialog
          account={resetting}
          onClose={() => setResetting(null)}
          onDone={() => {
            setNotice(t('passwordReset', { login: resetting.login }))
            setResetting(null)
          }}
        />
      )}
    </section>
  )
}

function CreateDialog({ stores, onClose, onCreated }: { stores: AdminStore[]; onClose: () => void; onCreated: (a: Account) => void }) {
  const { t, tError } = useI18n()
  const [role, setRole] = useState<Role>('store')
  const [login, setLogin] = useState('')
  const [name, setName] = useState('')
  const [password, setPassword] = useState('')
  const [storeId, setStoreId] = useState<number | ''>('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const submit = async (e: FormEvent) => {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      onCreated(await createAccount({ role, login, display_name: name, password, store_id: role === 'store' && storeId !== '' ? storeId : null }))
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }
  return (
    <div className="dialog-backdrop" onClick={onClose}>
      <form className="card dialog" onClick={(e) => e.stopPropagation()} onSubmit={submit}>
        <h3>{t('newAccount')}</h3>
        <label className="field">
          {t('fRole')}
          <select value={role} onChange={(e) => setRole(e.target.value as Role)}>
            {ROLES.map((r) => (
              <option key={r} value={r}>
                {t(`role_${r}` as 'role_student')}
              </option>
            ))}
          </select>
        </label>
        {role === 'store' && (
          <label className="field">
            {t('fStore')}
            <select
              value={storeId}
              onChange={(e) => {
                const id = e.target.value ? Number(e.target.value) : ''
                setStoreId(id)
                const s = stores.find((x) => x.id === id)
                if (s && !name) setName(s.name.slice(0, 30))
              }}
              required
            >
              <option value="">{t('pickStore')}</option>
              {stores.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.id}・{s.name}
                </option>
              ))}
            </select>
          </label>
        )}
        <label className="field">
          {t('fLogin')}
          <input value={login} onChange={(e) => setLogin(e.target.value)} autoCapitalize="none" required placeholder={role === 'student' ? '0912-345-678' : 'store20'} />
        </label>
        <label className="field">
          {t('fDisplayName')}
          <input value={name} onChange={(e) => setName(e.target.value)} maxLength={30} required />
        </label>
        <label className="field">
          {t('fPassword')}
          <input type="text" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="off" required />
        </label>
        {error && <p className="error">{tError(error)}</p>}
        <div className="dialog-actions">
          <button type="button" className="btn" onClick={onClose}>
            {t('cancel')}
          </button>
          <button type="submit" className="btn primary" disabled={busy || !login.trim() || !name.trim() || password.length < 6 || (role === 'store' && storeId === '')}>
            {t('save')}
          </button>
        </div>
      </form>
    </div>
  )
}

function ResetDialog({ account, onClose, onDone }: { account: Account; onClose: () => void; onDone: () => void }) {
  const { t, tError } = useI18n()
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const submit = async (e: FormEvent) => {
    e.preventDefault()
    try {
      await resetPassword(account.id, password)
      onDone()
    } catch (err) {
      setError((err as Error).message)
    }
  }
  return (
    <div className="dialog-backdrop" onClick={onClose}>
      <form className="card dialog narrow" onClick={(e) => e.stopPropagation()} onSubmit={submit}>
        <h3>{t('resetPassword')}</h3>
        <label className="field">
          {t('newPasswordFor', { login: account.login })}
          <input type="text" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="off" autoFocus />
        </label>
        {error && <p className="error">{tError(error)}</p>}
        <div className="dialog-actions">
          <button type="button" className="btn" onClick={onClose}>
            {t('cancel')}
          </button>
          <button type="submit" className="btn primary" disabled={password.length < 6}>
            {t('save')}
          </button>
        </div>
      </form>
    </div>
  )
}
