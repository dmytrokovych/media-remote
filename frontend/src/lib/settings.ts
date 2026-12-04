export type PlayMode = 'media_key' | 'keyboard'

export interface Settings {
  pointerSpeed: number
  scrollSpeed: number
  playMode: PlayMode
  haptics: boolean
}

const KEY = 'mr.settings'
const DEFAULTS: Settings = { pointerSpeed: 1.6, scrollSpeed: 1, playMode: 'media_key', haptics: true }

let current: Settings = load()
const listeners = new Set<() => void>()

function load(): Settings {
  try {
    return { ...DEFAULTS, ...JSON.parse(localStorage.getItem(KEY) ?? '{}') }
  } catch {
    return { ...DEFAULTS }
  }
}

export function getSettings(): Settings {
  return current
}

export function updateSettings(patch: Partial<Settings>): void {
  current = { ...current, ...patch }
  try {
    localStorage.setItem(KEY, JSON.stringify(current))
  } catch {
    // private mode: keep in memory only
  }
  listeners.forEach((fn) => fn())
}

export function subscribeSettings(fn: () => void): () => void {
  listeners.add(fn)
  return () => listeners.delete(fn)
}
