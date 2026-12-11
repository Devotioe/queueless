import { formatNumber } from './api'
import { useI18n } from './i18n'
import { isFinishedOrder, type MyOrder } from './App'

interface Props {
  myOrders: MyOrder[]
  onSelectOrder: (orderId: number) => void
}

// 目前進行中的訂單（只在有單的時候才出現）。放在列表 / 地圖 / 為你推薦的最上面。
export default function ActiveOrders({ myOrders, onSelectOrder }: Props) {
  const { t } = useI18n()
  const active = myOrders.filter((o) => !isFinishedOrder(o))
  if (active.length === 0) return null
  return (
    <div className="card">
      <h3>{t('myOrders')}</h3>
      <div className="chips">
        {active.map((o) => (
          <button key={o.id} className="chip" onClick={() => onSelectOrder(o.id)}>
            {o.store} {formatNumber(o.number)}
          </button>
        ))}
      </div>
    </div>
  )
}
