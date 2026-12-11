// mapStyle.ts —— 地圖底圖樣式：OpenFreeMap 的向量地圖（免費、不用 API key）。
// 以 OpenFreeMap 的「positron」樣式為底（簡潔、柔和），再做幾處調整：
//   1. 地名、路名改成只顯示中文（原本是「英文 + 中文」兩行，又小又雜）
//   2. 標籤稍微放大、加深，比較好讀
//   3. 公園 / 草地改成柔和的綠色、水域改成柔和的藍色，比較像 Google 地圖的淺色風格
//   4. 暗色模式：把同一個樣式的顏色換成深色版本（標籤位置、大小都一樣）
import type { LayerSpecification, StyleSpecification } from 'maplibre-gl'

export const OPENFREEMAP_POSITRON = 'https://tiles.openfreemap.org/styles/positron'

// 中文地名：優先繁體中文，沒有就用中文、當地名稱
const ZH_NAME = ['coalesce', ['get', 'name:zh-Hant'], ['get', 'name:zh'], ['get', 'name:nonlatin'], ['get', 'name']]

type Colors = Record<string, string>

// 淺色：柔和的 Google 地圖風格
const LIGHT: Colors = {
  background: '#f4f3ef',
  park: '#d7ecc9',
  wood: '#cfe6c2',
  residential: '#ecebe6',
  water: '#a9d3f2',
  waterway: '#a9d3f2',
  building: '#e9e7e1',
  buildingOutline: '#dedcd5',
  roadMinor: '#ffffff',
  roadMajorCasing: '#dcdad3',
  roadMajorInner: '#ffffff',
  path: '#e3e1da',
  roadLabel: '#5f6368',
  roadLabelHalo: '#ffffff',
  placeLabel: '#3c4043',
  placeLabelHalo: '#ffffff',
  waterLabel: '#3b7cb8',
}

// 暗色：同一個版面，換成深色
const DARK: Colors = {
  background: '#1b1f24',
  park: '#1f3327',
  wood: '#1d3025',
  residential: '#20252b',
  water: '#1b3550',
  waterway: '#1b3550',
  building: '#23282f',
  buildingOutline: '#2b3139',
  roadMinor: '#2c323a',
  roadMajorCasing: '#2a3038',
  roadMajorInner: '#3a424c',
  path: '#262c33',
  roadLabel: '#b3b9c1',
  roadLabelHalo: '#1b1f24',
  placeLabel: '#dfe3e8',
  placeLabelHalo: '#1b1f24',
  waterLabel: '#7fb0dc',
}

function setPaint(layer: LayerSpecification, key: string, value: unknown) {
  const l = layer as unknown as { paint?: Record<string, unknown> }
  l.paint = { ...(l.paint ?? {}), [key]: value }
}

function setLayout(layer: LayerSpecification, key: string, value: unknown) {
  const l = layer as unknown as { layout?: Record<string, unknown> }
  l.layout = { ...(l.layout ?? {}), [key]: value }
}

// 放大文字：數字直接乘；["interpolate", ..., zoom, z1, s1, z2, s2...] 則把每個輸出大小乘上倍率
// （zoom 只能放在最外層的 interpolate / step，所以不能包成 ['*', factor, size]）
function scaleStops(expr: unknown[], factor: number): unknown[] {
  const op = expr[0]
  const head = op === 'interpolate' ? 3 : 2 // interpolate: [op, interpolation, input, ...]；step: [op, input, ...]
  const out = expr.slice(0, head)
  for (let i = head; i < expr.length; i++) {
    const isOutput = (i - head) % 2 === 1
    const v = expr[i]
    out.push(isOutput && typeof v === 'number' ? Math.round(v * factor * 10) / 10 : Array.isArray(v) ? scaleStops(v, factor) : v)
  }
  return out
}

function bumpTextSize(layer: LayerSpecification, factor: number) {
  const layout = (layer as unknown as { layout?: Record<string, unknown> }).layout
  const size = layout?.['text-size']
  if (size === undefined) {
    setLayout(layer, 'text-size', Math.round(13 * factor * 10) / 10)
  } else if (typeof size === 'number') {
    setLayout(layer, 'text-size', Math.round(size * factor * 10) / 10)
  } else if (Array.isArray(size) && (size[0] === 'interpolate' || size[0] === 'step')) {
    setLayout(layer, 'text-size', scaleStops(size, factor))
  }
}

export function restyleBasemap(style: StyleSpecification, dark: boolean): StyleSpecification {
  const c = dark ? DARK : LIGHT
  const out: StyleSpecification = JSON.parse(JSON.stringify(style))
  for (const layer of out.layers) {
    const id = layer.id
    // ---- 標籤 ----
    if (layer.type === 'symbol') {
      const layout = (layer as unknown as { layout?: Record<string, unknown> }).layout ?? {}
      const tf = layout['text-field']
      const isRoadRef = id.includes('shield')
      if (tf !== undefined && !isRoadRef && JSON.stringify(tf).includes('name')) {
        setLayout(layer, 'text-field', ZH_NAME)
      }
      if (isRoadRef) continue
      const isRoad = id.startsWith('highway-name')
      const isWater = id.startsWith('water')
      bumpTextSize(layer, isRoad ? 1.12 : 1.15)
      setPaint(layer, 'text-color', isWater ? c.waterLabel : isRoad ? c.roadLabel : c.placeLabel)
      setPaint(layer, 'text-halo-color', isRoad ? c.roadLabelHalo : c.placeLabelHalo)
      setPaint(layer, 'text-halo-width', 1.4)
      continue
    }
    // ---- 底色 ----
    if (layer.type === 'background') setPaint(layer, 'background-color', c.background)
    else if (id === 'park') setPaint(layer, 'fill-color', c.park)
    else if (id === 'landcover_wood') setPaint(layer, 'fill-color', c.wood)
    else if (id === 'landuse_residential') setPaint(layer, 'fill-color', c.residential)
    else if (id === 'water') setPaint(layer, 'fill-color', c.water)
    else if (id === 'waterway') setPaint(layer, 'line-color', c.waterway)
    else if (id === 'building') {
      setPaint(layer, 'fill-color', c.building)
      setPaint(layer, 'fill-outline-color', c.buildingOutline)
    } else if (id === 'highway_minor') setPaint(layer, 'line-color', c.roadMinor)
    else if (id === 'highway_path') setPaint(layer, 'line-color', c.path)
    else if (id.endsWith('_casing')) setPaint(layer, 'line-color', c.roadMajorCasing)
    else if (id === 'tunnel_motorway_inner') setPaint(layer, 'line-color', c.roadMajorInner)
    else if (id === 'highway_major_inner' || id === 'highway_motorway_inner' || id.endsWith('bridge_inner'))
      setPaint(layer, 'line-color', c.roadMajorInner)
    else if (id.endsWith('_subtle')) setPaint(layer, 'line-color', c.roadMajorInner)
    else if (id === 'road_area_pier' || id === 'road_pier') {
      setPaint(layer, layer.type === 'fill' ? 'fill-color' : 'line-color', c.background)
    } else if (dark && layer.type === 'line' && id.startsWith('railway')) {
      setPaint(layer, 'line-color', id.endsWith('dashline') ? c.background : '#343b44')
    }
  }
  return out
}

export async function loadBasemapStyle(dark: boolean): Promise<StyleSpecification> {
  const res = await fetch(OPENFREEMAP_POSITRON)
  if (!res.ok) throw new Error(`basemap style ${res.status}`)
  return restyleBasemap((await res.json()) as StyleSpecification, dark)
}
