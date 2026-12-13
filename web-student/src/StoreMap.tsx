// StoreMap.tsx —— 學生端「地圖」：Leaflet 負責標記與 popup，底圖是 OpenFreeMap 的向量地圖（MapLibre GL 繪製，免費、不用 API key）。
import { pastAvgHtml } from './PastAvg'
// 標記顏色 = 紅綠燈（綠 / 黃 / 紅），休息中是灰色。
// 同一棟樓、座標一樣的店（安九食堂 ×3、集英樓 ×2），或在目前縮放下會疊在一起的店，
// 會合成一個「多色標記」，點開的 popup 會列出每一家店，各自有「看菜單・點餐」按鈕。
import { useEffect, useMemo, useRef, useState } from 'react'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import * as maplibregl from 'maplibre-gl'
import 'maplibre-gl/dist/maplibre-gl.css'
import '@maplibre/maplibre-gl-leaflet'
import type { Store } from './api'
import { hoursLine, stateLabel } from './hours'
import { useI18n } from './i18n'
import { useTheme } from './theme'
import { loadBasemapStyle } from './mapStyle'
// Vite 打包後 MapLibre 找不到自己的 worker 檔，所以明確指定 worker 的網址（連同 worker 裡 import 的共用程式一起打包）
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url'
import { ratingText } from './RatingBadge'

maplibregl.setWorkerUrl(workerUrl)

interface Props {
  stores: Store[]
  onSelectStore: (storeId: number) => void
}

type LocatedStore = Store & { latitude: number; longitude: number }
type Status = 'green' | 'yellow' | 'red' | 'closed'

// 政大指南路一帶（指南路二段和校園中間），沒有店家座標時的預設中心
const NCCU_CENTER: L.LatLngTuple = [24.9848, 121.5743]
// 底圖：OpenFreeMap 的向量地圖（MapLibre GL 繪製，免費、不用 API key），透過 @maplibre/maplibre-gl-leaflet 放進 Leaflet。
// 以 positron 樣式為底，改成中文標籤、柔和配色；暗色模式用同一樣式的深色版本（見 mapStyle.ts）。
const OFM_ATTR =
  '<a href="https://openfreemap.org" target="_blank" rel="noopener">OpenFreeMap</a> <a href="https://www.openmaptiles.org/" target="_blank" rel="noopener">&copy; OpenMapTiles</a> Data from <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a>'

maplibregl.setWorkerUrl(workerUrl)

const FIT_PADDING: L.PointTuple = [32, 32]

const statusOf = (s: Store): Status => (s.open_now ? s.crowd_level : 'closed')

function escapeHtml(text: string): string {
  return text.replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]!)
}

function hasCoords(s: Store): s is LocatedStore {
  return typeof s.latitude === 'number' && typeof s.longitude === 'number'
}

// 疊在一起的判斷：兩個「位置」在畫面上的距離小於兩個標記半徑之和（再留一點空隙）。
// 標記大小：單店 26px、2 家 40px、3–4 家 44px、5 家以上 54px。
// 分組用 complete-linkage：只有當兩組裡「最遠的兩個位置」也夠近才合併，
// 所以不會像連鎖一樣把整條指南路串成一大團。
// 座標完全一樣的店（安九食堂 ×3、集英樓 ×2）一定同組；放大地圖後其他組會自動拆開。
const MARKER_GAP_PX = 2

function markerSize(storeCount: number): number {
  if (storeCount <= 1) return 26
  if (storeCount === 2) return 40
  if (storeCount <= 4) return 44
  return 54
}

interface Place {
  lat: number
  lng: number
  stores: LocatedStore[]
  pt: L.Point // 這個位置在畫面上的像素座標
}

interface Cluster {
  places: Place[]
  anchor: L.Point // 真正的位置（成員位置的平均）
  pos: L.Point // 畫出來的位置（可能被推開，避免和其他標記重疊）
  r: number // 標記半徑
}

function groupByOverlap(map: L.Map, stores: LocatedStore[]): Cluster[] {
  // 先把座標完全一樣的店放在同一個「位置」
  const byCoord = new Map<string, Place>()
  for (const s of stores) {
    const k = `${s.latitude.toFixed(5)},${s.longitude.toFixed(5)}`
    const place = byCoord.get(k)
    if (place) place.stores.push(s)
    else byCoord.set(k, { lat: s.latitude, lng: s.longitude, stores: [s], pt: map.latLngToContainerPoint([s.latitude, s.longitude]) })
  }
  let clusters: Place[][] = [...byCoord.values()].map((p) => [p])
  const radius = (c: Place[]) => markerSize(c.reduce((n, p) => n + p.stores.length, 0)) / 2
  for (;;) {
    let best: { d: number; i: number; j: number } | null = null
    for (let i = 0; i < clusters.length; i++) {
      for (let j = i + 1; j < clusters.length; j++) {
        let d = 0
        for (const a of clusters[i]) for (const b of clusters[j]) d = Math.max(d, a.pt.distanceTo(b.pt))
        const limit = radius(clusters[i]) + radius(clusters[j]) + MARKER_GAP_PX
        if (d < limit && (best === null || d < best.d)) best = { d, i, j }
      }
    }
    if (!best) break
    clusters[best.i] = [...clusters[best.i], ...clusters[best.j]]
    clusters.splice(best.j, 1)
  }
  const result: Cluster[] = clusters.map((places) => {
    const anchor = L.point(
      places.reduce((sum, p) => sum + p.pt.x, 0) / places.length,
      places.reduce((sum, p) => sum + p.pt.y, 0) / places.length,
    )
    return { places, anchor, pos: anchor.clone(), r: radius(places) }
  })
  spreadApart(result)
  return result
}

// 合併之後，相鄰的「多店標記」本身還是可能疊在一起（例如指南路上的幾團）。
// 這裡把它們從真正的位置輕輕推開：只推到剛好不重疊，而且最多推開 MAX_SHIFT_PX，
// 不會跑到別條街。放大後組會拆開，標記也會回到原本的位置。
const MAX_SHIFT_PX = 26

function spreadApart(clusters: Cluster[]) {
  for (let iter = 0; iter < 40; iter++) {
    let moved = false
    for (let i = 0; i < clusters.length; i++) {
      for (let j = i + 1; j < clusters.length; j++) {
        const a = clusters[i]
        const b = clusters[j]
        const need = a.r + b.r + MARKER_GAP_PX
        let dx = b.pos.x - a.pos.x
        let dy = b.pos.y - a.pos.y
        let d = Math.hypot(dx, dy)
        if (d >= need) continue
        if (d < 0.01) {
          dx = 1
          dy = 0
          d = 1
        }
        const push = (need - d) / 2
        const ux = dx / d
        const uy = dy / d
        for (const [c, sign] of [[a, -1], [b, 1]] as const) {
          const next = L.point(c.pos.x + sign * ux * push, c.pos.y + sign * uy * push)
          const shift = next.distanceTo(c.anchor)
          c.pos = shift > MAX_SHIFT_PX ? c.anchor.add(next.subtract(c.anchor).multiplyBy(MAX_SHIFT_PX / shift)) : next
        }
        moved = true
      }
    }
    if (!moved) break
  }
}

function clusterStores(c: Cluster, order: LocatedStore[]): LocatedStore[] {
  return c.places.flatMap((p) => p.stores).sort((a, b) => order.indexOf(a) - order.indexOf(b))
}

// 一組店的共同地點名稱：例如「安九食堂 A 區 / F 區 / D 區」→「安九食堂」
function commonPlace(group: LocatedStore[]): string | null {
  const buildings = group.map((s) => s.building)
  if (buildings.every((b) => b === buildings[0])) return buildings[0]
  let prefix = buildings[0]
  for (const b of buildings) {
    while (prefix && !b.startsWith(prefix)) prefix = prefix.slice(0, -1)
  }
  prefix = prefix.trim()
  return prefix.length >= 2 ? prefix : null
}

// 標記的 HTML：單店 = 一個彩色圓點；多店 = 白色圓圈裡放每家店的小色點（每家一個，看得出各自的燈號）
function markerIcon(group: LocatedStore[]): L.DivIcon {
  if (group.length === 1) {
    return L.divIcon({
      className: 'map-marker',
      html: `<span class="map-pin pin-${statusOf(group[0])}"></span>`,
      iconSize: [26, 26],
      iconAnchor: [13, 13],
      popupAnchor: [0, -14],
    })
  }
  const dots = group.map((s) => `<i class="map-mini pin-${statusOf(s)}"></i>`).join('')
  const size = markerSize(group.length)
  return L.divIcon({
    className: 'map-marker',
    html: `<span class="map-pin map-pin-multi" style="width:${size}px;height:${size}px">${dots}</span>`,
    iconSize: [size, size],
    iconAnchor: [size / 2, size / 2],
    popupAnchor: [0, -size / 2],
  })
}

export default function StoreMap({ stores, onSelectStore }: Props) {
  const { t } = useI18n()
  const { resolved } = useTheme()
  const containerRef = useRef<HTMLDivElement>(null)
  const mapRef = useRef<L.Map | null>(null)
  const tilesRef = useRef<L.MaplibreGL | null>(null)
  const tilesDarkRef = useRef<boolean | null>(null)
  const markersRef = useRef<L.LayerGroup | null>(null)
  const meRef = useRef<L.CircleMarker | null>(null)
  const fittedRef = useRef(false)
  const boundsRef = useRef<L.LatLngBounds | null>(null)
  const userMovedRef = useRef(false)
  const openGroupKeyRef = useRef<string | null>(null)
  const onSelectRef = useRef(onSelectStore)
  onSelectRef.current = onSelectStore
  const [zoomTick, setZoomTick] = useState(0)
  const [locating, setLocating] = useState(false)
  const [locateError, setLocateError] = useState(false)

  const located = useMemo(() => stores.filter(hasCoords), [stores])

  // 建立地圖（只做一次）
  useEffect(() => {
    const el = containerRef.current
    if (!el) return
    const map = L.map(el, { center: NCCU_CENTER, zoom: 16, zoomControl: true, scrollWheelZoom: true })
    mapRef.current = map
    markersRef.current = L.layerGroup().addTo(map)
    fittedRef.current = false // React StrictMode 會重建地圖；新地圖要重新 fit
    const onZoom = () => setZoomTick((n) => n + 1)
    map.on('zoomend', onZoom)
    map.on('popupclose', () => {
      openGroupKeyRef.current = null
    })
    // 使用者自己拖曳 / 縮放過，就不再自動重新 fit（例如手機轉向時）
    map.on('dragstart', () => {
      userMovedRef.current = true
    })
    const container = map.getContainer()
    const markMoved = () => {
      userMovedRef.current = true
    }
    container.addEventListener('wheel', markMoved, { passive: true })
    container.addEventListener('dblclick', markMoved)
    container.querySelector('.leaflet-control-zoom')?.addEventListener('click', markMoved)
    // popup 裡的「看菜單・點餐」按鈕：用事件委派，按鈕帶 data-store-id
    const onClick = (e: Event) => {
      const btn = (e.target as HTMLElement).closest<HTMLElement>('[data-store-id]')
      if (btn) onSelectRef.current(Number(btn.dataset.storeId))
    }
    el.addEventListener('click', onClick)
    // 容器大小改變（例如手機轉橫向）時重新計算
    const ro = new ResizeObserver(() => {
      map.invalidateSize()
      if (fittedRef.current && !userMovedRef.current && boundsRef.current) {
        map.fitBounds(boundsRef.current, { padding: FIT_PADDING, maxZoom: 17, animate: false })
      }
      setZoomTick((n) => n + 1)
    })
    ro.observe(el)
    return () => {
      ro.disconnect()
      el.removeEventListener('click', onClick)
      map.remove()
      mapRef.current = null
      markersRef.current = null
      tilesRef.current = null
      meRef.current = null
    }
  }, [])

  // 底圖：依淺色 / 暗色切換樣式
  useEffect(() => {
    const map = mapRef.current
    if (!map) return
    const dark = resolved === 'dark'
    if (tilesRef.current && tilesDarkRef.current === dark) return
    let cancelled = false
    loadBasemapStyle(dark)
      .then((style) => {
        if (cancelled || mapRef.current !== map) return
        if (tilesRef.current) tilesRef.current.remove()
        tilesRef.current = L.maplibreGL({
          style,
          attributionControl: { customAttribution: OFM_ATTR },
          interactive: false,
        }).addTo(map)
        tilesDarkRef.current = dark
      })
      .catch(() => {
        // 載不到底圖樣式（例如沒網路）時，地圖仍可操作，標記和 popup 照常顯示
      })
    return () => {
      cancelled = true
    }
  }, [resolved])

  // 畫標記（店家資料、縮放、語言改變時重畫）
  useEffect(() => {
    const map = mapRef.current
    const layer = markersRef.current
    if (!map || !layer) return

    if (!fittedRef.current && located.length > 0) {
      const bounds = L.latLngBounds(located.map((s) => [s.latitude, s.longitude] as L.LatLngTuple))
      boundsRef.current = bounds
      map.fitBounds(bounds, { padding: FIT_PADDING, maxZoom: 17, animate: false })
      fittedRef.current = true
    }

    const groups = groupByOverlap(map, located)
    const reopenKey = openGroupKeyRef.current
    layer.clearLayers()

    for (const cluster of groups) {
      const group = clusterStores(cluster, located)
      const key = group.map((s) => s.id).sort((a, b) => a - b).join('-')
      // 被推開的標記：畫一條細線連回真正的位置，並在那裡點一個小點
      if (cluster.pos.distanceTo(cluster.anchor) > 3) {
        const from = map.containerPointToLatLng(cluster.anchor)
        const to = map.containerPointToLatLng(cluster.pos)
        layer.addLayer(L.polyline([from, to], { color: '#4b5563', weight: 1.5, opacity: 0.7, interactive: false }))
        layer.addLayer(
          L.circleMarker(from, { radius: 3, color: '#ffffff', weight: 1.5, fillColor: '#4b5563', fillOpacity: 1, interactive: false }),
        )
      }
      const marker = L.marker(map.containerPointToLatLng(cluster.pos), {
        icon: markerIcon(group),
        keyboard: true,
        title: group.map((s) => s.name).join('、'),
        alt: group.map((s) => s.name).join('、'),
        zIndexOffset: group.length > 1 ? 100 : 0,
      })

      // 標題：同一棟樓 → 樓名（安九食堂）；附近不同地址 → 「附近 N 家店」
      const sameSpot = group.every((s) => s.latitude === group[0].latitude && s.longitude === group[0].longitude)
      const place = sameSpot ? commonPlace(group) : null
      const header =
        group.length > 1
          ? `<div class="map-popup-title">📍 ${escapeHtml(place ?? t('mapNearby', { n: group.length }))}${
              place ? `<span class="map-popup-count">${escapeHtml(t('mapStoreCount', { n: group.length }))}</span>` : ''
            }</div>`
          : ''
      const rows = group
        .map((s) => {
          const st = statusOf(s)
          const wait = !s.open_now
            ? `<span class="badge closed">${escapeHtml(stateLabel(s, t))}</span>`
            : `<span class="wait wait-${s.crowd_level}">${escapeHtml(
                s.estimated_wait_minutes === 0 ? t('noWait') : t('aboutMinutes', { n: s.estimated_wait_minutes }),
              )}</span>`
          const crowd = s.open_now ? `・${escapeHtml(t(`crowd.${s.crowd_level}`))}` : ''
          const pastAvg = pastAvgHtml(s, t, escapeHtml)
          const rating = ratingText(s)
          const ratingHtml = rating
            ? ` <span class="rating-badge" title="${escapeHtml(t('ratingTitle', { date: s.ratings_as_of ?? '' }))}">${escapeHtml(rating)}</span>`
            : ''
          return `<div class="map-popup-store">
            <div class="map-popup-row">
              <span class="name-line"><i class="dot dot-${st}"></i><strong>${escapeHtml(s.name)}</strong></span>
              ${wait}
            </div>
            ${pastAvg}
            <div class="muted small map-popup-sub">📍 ${escapeHtml(s.building)}${crowd}${ratingHtml}</div>
            ${s.has_hours ? `<div class="muted small map-popup-hours">🕒 ${escapeHtml(hoursLine(s, t))}</div>` : ''}
            <button type="button" class="map-popup-btn" data-store-id="${s.id}">${escapeHtml(t('mapOrder'))} →</button>
          </div>`
        })
        .join('')
      marker.bindPopup(`<div class="map-popup">${header}${rows}</div>`, {
        className: 'ql-popup',
        maxWidth: 300,
        minWidth: 220,
        maxHeight: 340, // 多店 popup 太長時在 popup 裡捲動
        autoPanPadding: [16, 16],
      })
      marker.on('popupopen', () => {
        openGroupKeyRef.current = key
      })
      layer.addLayer(marker)
      if (reopenKey === key) marker.openPopup()
    }
  }, [located, zoomTick, t])

  const locateMe = () => {
    const map = mapRef.current
    if (!map || !navigator.geolocation) {
      setLocateError(true)
      return
    }
    setLocating(true)
    setLocateError(false)
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setLocating(false)
        const here: L.LatLngTuple = [pos.coords.latitude, pos.coords.longitude]
        if (meRef.current) meRef.current.remove()
        meRef.current = L.circleMarker(here, {
          radius: 8,
          color: '#ffffff',
          weight: 3,
          fillColor: '#2f7fd8',
          fillOpacity: 1,
        }).addTo(map)
        // 把「我」和所有店家一起放進畫面
        const bounds = L.latLngBounds([here, ...located.map((s) => [s.latitude, s.longitude] as L.LatLngTuple)])
        map.fitBounds(bounds, { padding: [36, 36], maxZoom: 17 })
      },
      () => {
        setLocating(false)
        setLocateError(true)
      },
      { enableHighAccuracy: true, timeout: 10_000, maximumAge: 60_000 },
    )
  }

  return (
    <div className="map-wrap">
      <div
        ref={containerRef}
        className="store-map"
        role="region"
        aria-label={t('mapLabel')}
      />
      <button type="button" className="map-locate" onClick={locateMe} disabled={locating}>
        {locating ? t('mapLocating') : t('mapLocate')}
      </button>
      {located.length === 0 && <p className="map-empty muted">{t('mapNoCoords')}</p>}
      {locateError && <p className="error small">{t('mapLocateFailed')}</p>}
    </div>
  )
}
