import { useI18n } from './i18n'
import { hrefs, navigate, type Tab } from './route'

interface Props {
  active: Tab
  activeOrderCount: number
}

const stroke = { fill: 'none', stroke: 'currentColor', strokeWidth: 1.8, strokeLinecap: 'round', strokeLinejoin: 'round' } as const

// 五個線條風格的 SVG 圖示（24×24）。AI 推薦用自己畫的四角星芒，不是 Google Gemini 的商標。
export function TabIcon({ tab }: { tab: Tab }) {
  return (
    <svg className="tab-icon" viewBox="0 0 24 24" width="24" height="24" aria-hidden="true" focusable="false" {...stroke}>
      {tab === 'home' && (
        <>
          <path d="M4 10.6 12 4l8 6.6" />
          <path d="M6 9.4V19a1 1 0 0 0 1 1h10a1 1 0 0 0 1-1V9.4" />
          <path d="M10 20v-5.2h4V20" />
        </>
      )}
      {tab === 'list' && (
        <>
          <path d="M9 6.5h11M9 12h11M9 17.5h11" />
          <circle cx="4.6" cy="6.5" r="0.9" />
          <circle cx="4.6" cy="12" r="0.9" />
          <circle cx="4.6" cy="17.5" r="0.9" />
        </>
      )}
      {tab === 'map' && (
        <>
          <path d="M12 21s-6.5-5.6-6.5-11a6.5 6.5 0 0 1 13 0c0 5.4-6.5 11-6.5 11z" />
          <circle cx="12" cy="10" r="2.3" />
        </>
      )}
      {tab === 'foryou' && (
        <>
          <path d="M10.5 3.5c.7 4.6 2.9 6.8 7.5 7.5-4.6.7-6.8 2.9-7.5 7.5-.7-4.6-2.9-6.8-7.5-7.5 4.6-.7 6.8-2.9 7.5-7.5z" />
          <path d="M18.6 3.2c.25 1.5.9 2.15 2.4 2.4-1.5.25-2.15.9-2.4 2.4-.25-1.5-.9-2.15-2.4-2.4 1.5-.25 2.15-.9 2.4-2.4z" />
        </>
      )}
      {tab === 'me' && (
        <>
          <circle cx="12" cy="8.2" r="3.7" />
          <path d="M4.6 20.2c.9-3.8 3.8-5.7 7.4-5.7s6.5 1.9 7.4 5.7" />
        </>
      )}
    </svg>
  )
}

const LABEL = { home: 'tabHome', list: 'tabList', map: 'tabMap', foryou: 'tabForYou', me: 'tabMe' } as const

// 固定在畫面底部的五個分頁；底下留 safe-area，iPhone 的 Home 橫條不會壓到。
export default function TabBar({ active, activeOrderCount }: Props) {
  const { t } = useI18n()
  return (
    <nav className="tabbar" aria-label={t('tabsLabel')}>
      {(['home', 'list', 'map', 'foryou', 'me'] as Tab[]).map((tab) => (
        <button
          key={tab}
          type="button"
          className={`tab${active === tab ? ' is-active' : ''}`}
          aria-current={active === tab ? 'page' : undefined}
          onClick={() => navigate(hrefs.tab(tab))}
        >
          <span className="tab-pill">
            <TabIcon tab={tab} />
            {tab === 'me' && activeOrderCount > 0 && <span className="tab-badge" aria-label={t('meActiveOrders', { n: activeOrderCount })} />}
          </span>
          <span className="tab-label">{t(LABEL[tab])}</span>
        </button>
      ))}
    </nav>
  )
}
