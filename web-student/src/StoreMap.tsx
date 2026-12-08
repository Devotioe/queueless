// StoreMap.tsx —— 學生端「地圖」：用 Leaflet + OpenStreetMap 圖磚（免費、不用 API key）把店家標在地圖上。
// 標記顏色 = 紅綠燈（綠 / 黃 / 紅），休息中是灰色。
// 同一棟樓、座標一樣的店（安九食堂 ×3、集英樓 ×2），或在目前縮放下會疊在一起的店，
// 會合成一個「多色標記」，點開的 popup 會列出每一家店，各自有「看菜單・點餐」按鈕。
import { useEffect, useMemo, useRef, useState } from 'react'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import type { Store } from './api'
import { useI18n } from './i18n'
import { useTheme } from './theme'

interface Props {
  stores: Store[]
  onSelectStore: (storeId: number) => void
}

type LocatedStore = Store & { latitude: number; longitude: number }
type Status = 'green' | 'yellow' | 'red' | 'closed'

// 政大指南路一帶（指南路二段和校園中間），沒有店家座標時的預設中心
const NCCU_CENTER: L.LatLngTuple = [24.9848, 121.5743]
const OSM_URL = 'https://tile.openstreetmap.org/{z}/{x}/{y}.png'
const OSM_ATTR = '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a> contributors'
// 暗色模式用 CARTO 的深色圖磚（資料來源一樣是 OpenStreetMap），attribution 要同時寫 OSM 和 CARTO
const DARK_URL = 'https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png'
const DARK_ATTR = `${OSM_ATTR} &copy; <a href="https://carto.com/attributions" target="_blank" rel="noopener">CARTO</a>`

// 兩個標記的中心距離小於這個像素數，就視為疊在一起 → 合成一個標記
const OVERLAP_PX = 30
const STATUS_ORDER: Status[] = ['green', 'yellow', 'red', 'closed']

const statusOf = (s: Store): Status => (s.is_open ? s.crowd_level : 'closed')

function escapeHtml(text: string): string {
  return text.replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]!)
}

function hasCoords(s: Store): s is LocatedStore {
  return typeof s.latitude === 'number' && typeof s.longitude === 'number'
}

// 依「畫面像素距離」分組：座標完全一樣的一定同組；縮放改變時重新計算，放大後就會分開
function groupByOverlap(map: L.Map, stores: LocatedStore[]): LocatedStore[][] {
  const pts = stores.map((s) => map.latLngToContainerPoint([s.latitude, s.longitude]))
  const parent = stores.map((_, i) => i)
  const find = (i: number): number => {
    while (parent[i] !== i) {
      parent[i] = parent[parent[i]]
      i = parent[i]
    }
    return i
  }
  for (let i = 0; i < stores.length; i++) {
    for (let j = i + 1; j < stores.length; j++) {
      if (pts[i].distanceTo(pts[j]) < OVERLAP_PX) parent[find(j)] = find(i)
    }
  }
  const groups = new Map<number, LocatedStore[]>()
  stores.forEach((s, i) => {
    const root = find(i)
    groups.set(root, [...(groups.get(root) ?? []), s])
  })
  return [...groups.values()]
}

// 標記的 HTML：單店 = 一個彩色圓點；多店 = 白色圓圈裡放每家店的小色點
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
  const shown = group.slice(0, 4)
  const dots = shown.map((s) => `<i class="map-mini pin-${statusOf(s)}"></i>`).join('')
  const extra = group.length > 4 ? `<b class="map-count">+${group.length - 4}</b>` : ''
  const size = group.length <= 2 ? 38 : 46
  return L.divIcon({
    className: 'map-marker',
    html: `<span class="map-pin map-pin-multi" style="width:${size}px;height:${size}px">${dots}${extra}</span>`,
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
  const tilesRef = useRef<L.TileLayer | null>(null)
  const markersRef = useRef<L.LayerGroup | null>(null)
  const meRef = useRef<L.CircleMarker | null>(null)
  const fittedRef = useRef(false)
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
    const onZoom = () => setZoomTick((n) => n + 1)
    map.on('zoomend', onZoom)
    map.on('popupclose', () => {
      openGroupKeyRef.current = null
    })
    // popup 裡的「看菜單・點餐」按鈕：用事件委派，按鈕帶 data-store-id
    const onClick = (e: Event) => {
      const btn = (e.target as HTMLElement).closest<HTMLElement>('[data-store-id]')
      if (btn) onSelectRef.current(Number(btn.dataset.storeId))
    }
    el.addEventListener('click', onClick)
    // 容器大小改變（例如手機轉橫向）時重新計算
    const ro = new ResizeObserver(() => {
      map.invalidateSize()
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

  // 圖磚：淺色用 OpenStreetMap，暗色用 CARTO Dark
  useEffect(() => {
    const map = mapRef.current
    if (!map) return
    if (tilesRef.current) tilesRef.current.remove()
    const dark = resolved === 'dark'
    tilesRef.current = L.tileLayer(dark ? DARK_URL : OSM_URL, {
      attribution: dark ? DARK_ATTR : OSM_ATTR,
      maxZoom: 19,
      subdomains: 'abcd',
    }).addTo(map)
  }, [resolved])

  // 畫標記（店家資料、縮放、語言改變時重畫）
  useEffect(() => {
    const map = mapRef.current
    const layer = markersRef.current
    if (!map || !layer) return

    if (!fittedRef.current && located.length > 0) {
      const bounds = L.latLngBounds(located.map((s) => [s.latitude, s.longitude] as L.LatLngTuple))
      map.fitBounds(bounds, { padding: [36, 36], maxZoom: 17 })
      fittedRef.current = true
    }

    const groups = groupByOverlap(map, located)
    const reopenKey = openGroupKeyRef.current
    layer.clearLayers()

    for (const group of groups) {
      const key = group.map((s) => s.id).sort((a, b) => a - b).join('-')
      // 多店標記放在成員座標的平均位置（座標一樣時就是那個位置）
      const lat = group.reduce((sum, s) => sum + s.latitude, 0) / group.length
      const lng = group.reduce((sum, s) => sum + s.longitude, 0) / group.length
      const marker = L.marker([lat, lng], {
        icon: markerIcon(group),
        keyboard: true,
        title: group.map((s) => s.name).join('、'),
        alt: group.map((s) => s.name).join('、'),
        zIndexOffset: group.length > 1 ? 100 : 0,
      })

      const sameBuilding = group.every((s) => s.building === group[0].building)
      const header =
        group.length > 1
          ? `<div class="map-popup-title">📍 ${escapeHtml(sameBuilding ? group[0].building : t('mapNearby', { n: group.length }))}</div>`
          : ''
      const rows = group
        .map((s) => {
          const st = statusOf(s)
          const wait = !s.is_open
            ? `<span class="badge closed">${escapeHtml(t('closed'))}</span>`
            : `<span class="wait wait-${s.crowd_level}">${escapeHtml(
                s.estimated_wait_minutes === 0 ? t('noWait') : t('aboutMinutes', { n: s.estimated_wait_minutes }),
              )}</span>`
          const crowd = s.is_open ? `・${escapeHtml(t(`crowd.${s.crowd_level}`))}` : ''
          return `<div class="map-popup-store">
            <div class="map-popup-row">
              <span class="name-line"><i class="dot dot-${st}"></i><strong>${escapeHtml(s.name)}</strong></span>
              ${wait}
            </div>
            <div class="muted small map-popup-sub">📍 ${escapeHtml(s.building)}${crowd}</div>
            <button type="button" class="map-popup-btn" data-store-id="${s.id}">${escapeHtml(t('mapOrder'))} →</button>
          </div>`
        })
        .join('')
      marker.bindPopup(`<div class="map-popup">${header}${rows}</div>`, {
        className: 'ql-popup',
        maxWidth: 300,
        minWidth: 220,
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

  const counts = useMemo(() => {
    const c: Record<Status, number> = { green: 0, yellow: 0, red: 0, closed: 0 }
    for (const s of located) c[statusOf(s)]++
    return c
  }, [located])

  return (
    <div className="map-wrap">
      <div ref={containerRef} className="store-map" role="region" aria-label={t('mapLabel')} />
      <button type="button" className="map-locate" onClick={locateMe} disabled={locating}>
        {locating ? t('mapLocating') : t('mapLocate')}
      </button>
      {located.length === 0 && <p className="map-empty muted">{t('mapNoCoords')}</p>}
      {locateError && <p className="error small">{t('mapLocateFailed')}</p>}
      <p className="legend muted map-legend">
        {STATUS_ORDER.map((st) => (
          <span key={st}>
            <i className={`dot dot-${st}`} />{' '}
            {st === 'closed' ? t('legendClosed') : t(st === 'green' ? 'legendGreen' : st === 'yellow' ? 'legendYellow' : 'legendRed')}
            <b className="map-legend-count">{counts[st]}</b>
          </span>
        ))}
      </p>
    </div>
  )
}
