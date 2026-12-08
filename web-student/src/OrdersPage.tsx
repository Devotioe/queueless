import { formatDateTime, formatNumber, normalizePhone } from './api'
import { AUTH_ENABLED, signIn, useUser } from './auth'
import { useI18n } from './i18n'
import { isFinishedOrder, type MyOrder } from './App'

interface Props {
  phone: string
  myOrders: MyOrder[]
  onSelectOrder: (orderId: number) => void
  onGoAccount: () => void
  onBack: () => void
}

function OrderRow({ order, onClick, history }: { order: MyOrder; onClick: () => void; history?: boolean }) {
  const { t, lang } = useI18n()
  return (
    <button type="button" className={`card store-card order-entry${history ? ' order-entry-history' : ''}`} onClick={onClick}>
      <div className="row">
        <div>
          <strong>{order.store}</strong>
          <div className="muted">
            {t('yourNumber')} {formatNumber(order.number)}
            {order.status ? ` · ${t(`status.${order.status}`)}` : ''}
          </div>
        </div>
        {order.total_price != null && <strong>${order.total_price}</strong>}
      </div>
      {order.created_at && <div className="muted small">{t('orderedAt', { time: formatDateTime(order.created_at, lang) })}</div>}
    </button>
  )
}

// 完整「我的訂單」：上面是進行中的單，下面是點餐紀錄（已取餐且已回報／略過／超過寬限期）
export default function OrdersPage({ phone, myOrders, onSelectOrder, onGoAccount, onBack }: Props) {
  const { t } = useI18n()
  const active = myOrders.filter((o) => !isFinishedOrder(o))
  const history = myOrders.filter((o) => isFinishedOrder(o))
  const user = useUser()
  // 啟用登入時以登入的帳號為準；沒啟用時用手機號碼
  const hasAccount = AUTH_ENABLED ? Boolean(user) : Boolean(normalizePhone(phone))

  return (
    <section>
      <button className="link" onClick={onBack}>
        {t('back')}
      </button>
      <h2>{t('myOrders')}</h2>
      {!hasAccount && myOrders.length === 0 && (
        <>
          <p className="muted">{t(AUTH_ENABLED ? 'signInForOrders' : 'enterPhoneForOrders')}</p>
          <button type="button" className="primary" onClick={AUTH_ENABLED ? () => signIn() : onGoAccount}>
            {t(AUTH_ENABLED ? 'signIn' : 'goAccount')}
          </button>
        </>
      )}
      {(hasAccount || myOrders.length > 0) && (
        <>
          {active.length > 0 ? (
            active.map((o) => <OrderRow key={o.id} order={o} onClick={() => onSelectOrder(o.id)} />)
          ) : (
            <p className="muted">{t('noActiveOrders')}</p>
          )}
          <h3 className="order-log-title">{t('orderLog')}</h3>
          {history.length > 0 ? (
            history.map((o) => <OrderRow key={o.id} order={o} history onClick={() => onSelectOrder(o.id)} />)
          ) : (
            <p className="muted">{t('noOrderLog')}</p>
          )}
        </>
      )}
    </section>
  )
}
