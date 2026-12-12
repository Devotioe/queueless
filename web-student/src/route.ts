// route.ts —— 很小的「網址 hash 路由」（沒有用 react-router）。
// 網址 hash 就是畫面：
//   #home  #list  #map  #foryou  #me          底部五個分頁（空白 hash = #home 首頁）
//   #home/top10?kind=food|drink               首頁的完整 Top 10 榜單
//   #me/account  #me/points  #me/orders  #me/preferences   「我的」底下的子頁
//   #phone?next=me                             用 Google 登入後設定手機（訂單和點數靠手機），完成後去問卷 / next
//   #onboarding?next=me                        註冊成功後的口味小問卷（可略過），結束後回到 next
//   #login?next=store/6                        登入 / 註冊，成功後回到 next
//   #store/6?from=foryou                       店家頁，from = 返回時要回到哪個分頁
//   #order/12?from=orders                      訂單頁，from = 分頁，或 orders（從「我的 → 訂單」進來）
// 這樣重新整理、貼連結、瀏覽器的上一頁都會回到正確的畫面。
import { useEffect, useState } from 'react'

export type Tab = 'home' | 'list' | 'map' | 'foryou' | 'me'
export const TABS: Tab[] = ['home', 'list', 'map', 'foryou', 'me']

export type BoardKind = 'food' | 'drink'

export type Route =
  | { name: 'tab'; tab: Tab }
  | { name: 'top10'; kind: BoardKind }
  | { name: 'account' }
  | { name: 'login'; next: string; mode: 'login' | 'register' }
  | { name: 'points' }
  | { name: 'orders' }
  | { name: 'preferences' }
  | { name: 'onboarding'; next: string }
  | { name: 'phone'; next: string }
  | { name: 'store'; storeId: number; from: Tab }
  | { name: 'order'; orderId: number; from: Tab | 'orders' }

const isTab = (v: string | null): v is Tab => TABS.includes(v as Tab)

export function parseHash(hash: string): Route {
  const [path, query = ''] = hash.replace(/^#/, '').split('?')
  const from = new URLSearchParams(query).get('from')
  const [head, rest] = path.split('/')
  const id = Number(rest)
  if (head === 'store' && Number.isInteger(id) && id > 0) return { name: 'store', storeId: id, from: isTab(from) ? from : 'list' }
  if (head === 'order' && Number.isInteger(id) && id > 0) {
    return { name: 'order', orderId: id, from: from === 'orders' ? 'orders' : isTab(from) ? from : 'list' }
  }
  if (head === 'login' || head === 'register') {
    const next = new URLSearchParams(query).get('next') ?? 'me'
    return { name: 'login', next: next.replace(/^#/, ''), mode: head }
  }
  if (head === 'phone') {
    const next = new URLSearchParams(query).get('next') ?? 'me'
    return { name: 'phone', next: next.replace(/^#/, '') }
  }
  if (head === 'onboarding') {
    const next = new URLSearchParams(query).get('next') ?? 'me'
    return { name: 'onboarding', next: next.replace(/^#/, '') }
  }
  if (head === 'home' && rest === 'top10') {
    const kind = new URLSearchParams(query).get('kind')
    return { name: 'top10', kind: kind === 'drink' ? 'drink' : 'food' }
  }
  if (head === 'me') {
    if (rest === 'account') return { name: 'account' }
    if (rest === 'points') return { name: 'points' }
    if (rest === 'orders') return { name: 'orders' }
    if (rest === 'preferences') return { name: 'preferences' }
    return { name: 'tab', tab: 'me' }
  }
  if (isTab(head)) return { name: 'tab', tab: head }
  return { name: 'tab', tab: 'home' }
}

export const hrefs = {
  tab: (tab: Tab) => `#${tab}`,
  top10: (kind: BoardKind = 'food') => `#home/top10?kind=${kind}`,
  account: '#me/account',
  // 登入 / 註冊；next = 成功後要回去的畫面（不含 #）
  login: (next = 'me', mode: 'login' | 'register' = 'login') => `#${mode}?next=${encodeURIComponent(next)}`,
  points: '#me/points',
  orders: '#me/orders',
  preferences: '#me/preferences',
  phone: (next = 'me') => '#phone?next=' + encodeURIComponent(next),
  onboarding: (next = 'me') => `#onboarding?next=${encodeURIComponent(next)}`,
  store: (id: number, from: Tab) => `#store/${id}?from=${from}`,
  order: (id: number, from: Tab | 'orders') => `#order/${id}?from=${from}`,
}

// 目前這個畫面「屬於」哪個底部分頁（用來亮起分頁、以及返回）
export function tabOf(route: Route): Tab {
  switch (route.name) {
    case 'tab':
      return route.tab
    case 'top10':
      return 'home'
    case 'store':
      return route.from
    case 'order':
      return route.from === 'orders' ? 'me' : route.from
    default:
      return 'me'
  }
}

export function navigate(href: string) {
  if (window.location.hash === href) return
  window.location.hash = href
}

export function useRoute(): Route {
  const [route, setRoute] = useState<Route>(() => parseHash(window.location.hash))
  useEffect(() => {
    const onChange = () => {
      setRoute(parseHash(window.location.hash))
      window.scrollTo(0, 0)
    }
    window.addEventListener('hashchange', onChange)
    return () => window.removeEventListener('hashchange', onChange)
  }, [])
  return route
}
