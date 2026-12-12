import { useEffect, useState } from 'react'
import {
  BUDGET_KEYS,
  DIET_KEYS,
  WALK_OPTIONS,
  getCategories,
  type BudgetKey,
  type DietKey,
  type Preferences,
  type WalkMinutes,
} from './api'
import { useI18n } from './i18n'

// 小問卷的四個問題（註冊後的引導、「我的 → 口味偏好」共用）。選項長相都是 chip，手機上好點。
export type PrefStep = 'cats' | 'budget' | 'walk' | 'diet'
export const PREF_STEPS: PrefStep[] = ['cats', 'budget', 'walk', 'diet']
export const EMPTY_PREFS: Preferences = { categories: [], budget: null, walk_minutes: null, diet: [] }

const CATEGORY_EMOJI: Record<string, string> = {
  便當: '🍱', 麵: '🍜', 簡餐: '🍽️', 早午餐: '🥞', 飲料: '🧋', 水餃: '🥟', 炸物: '🍗',
  小吃: '🌶️', 韓式: '🍲', 火鍋: '♨️', 燒臘: '🦆', 日式: '🍣',
  速食: '🍔', 甜點: '🍰', 素食: '🥬', 拉麵: '🍜', 披薩: '🍕', 咖啡: '☕',
}
const DIET_EMOJI: Record<DietKey, string> = { no_spicy: '🌶️', vegetarian: '🥬', no_beef: '🐮', no_seafood: '🦐' }

function toggle<T>(list: T[], value: T): T[] {
  return list.includes(value) ? list.filter((v) => v !== value) : [...list, value]
}

interface Props {
  step: PrefStep
  value: Preferences
  onChange: (next: Preferences) => void
  showTitle?: boolean
}

export default function PreferenceFields({ step, value, onChange, showTitle = true }: Props) {
  const { t } = useI18n()
  const [categories, setCategories] = useState<string[] | null>(null)
  useEffect(() => {
    if (step !== 'cats') return
    getCategories()
      .then(setCategories)
      .catch(() => setCategories([]))
  }, [step])

  return (
    <div className="pref-q" data-step={step}>
      {showTitle && (
        <>
          <h3 className="pref-q-title">{t(`prefQ.${step}`)}</h3>
          <p className="muted small pref-q-sub">{t(`prefQ.${step}.sub`)}</p>
        </>
      )}

      {step === 'cats' && (
        <div className="pref-chips">
          {categories === null && <span className="muted small">{t('loading')}</span>}
          {categories?.length === 0 && <span className="muted small">{t('prefNoCats')}</span>}
          {categories?.map((c) => {
            const on = value.categories.includes(c)
            return (
              <button key={c} type="button" aria-pressed={on} className={`pref-chip${on ? ' is-on' : ''}`} onClick={() => onChange({ ...value, categories: toggle(value.categories, c) })}>
                <span aria-hidden="true">{CATEGORY_EMOJI[c] ?? '🍴'}</span> {c}
              </button>
            )
          })}
        </div>
      )}

      {step === 'budget' && (
        <div className="pref-options">
          {BUDGET_KEYS.map((b: BudgetKey) => {
            const on = value.budget === b
            return (
              <button key={b} type="button" aria-pressed={on} className={`pref-option${on ? ' is-on' : ''}`} onClick={() => onChange({ ...value, budget: on ? null : b })}>
                <strong>{t(`budget.${b}`)}</strong>
              </button>
            )
          })}
        </div>
      )}

      {step === 'walk' && (
        <div className="pref-options">
          {WALK_OPTIONS.map((w: WalkMinutes) => {
            const on = value.walk_minutes === w
            return (
              <button key={w} type="button" aria-pressed={on} className={`pref-option${on ? ' is-on' : ''}`} onClick={() => onChange({ ...value, walk_minutes: on ? null : w })}>
                <strong>🚶 {t(`walk.${w}`)}</strong>
                <span className="muted small">{t(`walk.${w}.sub`)}</span>
              </button>
            )
          })}
        </div>
      )}

      {step === 'diet' && (
        <div className="pref-chips">
          {DIET_KEYS.map((d) => {
            const on = value.diet.includes(d)
            return (
              <button key={d} type="button" aria-pressed={on} className={`pref-chip${on ? ' is-on' : ''}`} onClick={() => onChange({ ...value, diet: toggle(value.diet, d) })}>
                <span aria-hidden="true">{DIET_EMOJI[d]}</span> {t(`diet.${d}`)}
              </button>
            )
          })}
        </div>
      )}
    </div>
  )
}
