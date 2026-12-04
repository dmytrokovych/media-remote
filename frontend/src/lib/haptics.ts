import { getSettings } from './settings'

export function haptic(ms = 8): void {
  if (!getSettings().haptics) return
  try {
    navigator.vibrate?.(ms)
  } catch {
    // vibration is best effort
  }
}
