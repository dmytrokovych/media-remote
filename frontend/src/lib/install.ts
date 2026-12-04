/**
 * Installing the remote on the phone's home screen.
 *
 * The remote is served over plain HTTP on the home network. Browsers only offer a real app installation
 * (`beforeinstallprompt`, service worker, WebAPK) on secure origins, so in practice the phone gets a
 * home-screen shortcut via the browser menu. When the browser does fire `beforeinstallprompt`, the real
 * installation is used instead. Nothing here pretends to install when it cannot.
 */
import { useSyncExternalStore } from 'react'

interface InstallPromptEvent extends Event {
  prompt: () => Promise<void>
  userChoice: Promise<{ outcome: 'accepted' | 'dismissed' }>
}

export type Platform = 'ios' | 'android' | 'other'

const ONBOARDING_KEY = 'mr.install'

let deferred: InstallPromptEvent | null = null
let installed = false
const listeners = new Set<() => void>()
const emit = () => listeners.forEach((l) => l())

/** Call once at start-up: the event fires early, before React renders. */
export function captureInstallPrompt(): void {
  window.addEventListener('beforeinstallprompt', (e) => {
    e.preventDefault()
    deferred = e as InstallPromptEvent
    emit()
  })
  window.addEventListener('appinstalled', () => {
    installed = true
    deferred = null
    markOnboarding('installed')
    emit()
  })
}

export function isStandalone(): boolean {
  return (
    window.matchMedia?.('(display-mode: standalone)').matches === true ||
    (navigator as Navigator & { standalone?: boolean }).standalone === true
  )
}

export function detectPlatform(ua = navigator.userAgent, touchPoints = navigator.maxTouchPoints): Platform {
  if (/iPhone|iPad|iPod/i.test(ua) || (/Macintosh/i.test(ua) && touchPoints > 1)) return 'ios'
  if (/Android/i.test(ua)) return 'android'
  return 'other'
}

export function onboardingState(): string | null {
  try {
    return localStorage.getItem(ONBOARDING_KEY)
  } catch {
    return null
  }
}

export function markOnboarding(state: 'dismissed' | 'installed' | 'shortcut'): void {
  try {
    localStorage.setItem(ONBOARDING_KEY, state)
  } catch {
    // ignore (private browsing)
  }
}

/** Offer the install screen once, right after pairing, unless already running from the home screen. */
export function shouldOfferInstall(): boolean {
  return !isStandalone() && !installed && onboardingState() === null
}

export async function promptInstall(): Promise<'accepted' | 'dismissed' | 'unavailable'> {
  const event = deferred
  if (!event) return 'unavailable'
  deferred = null
  emit()
  await event.prompt()
  const { outcome } = await event.userChoice
  if (outcome === 'accepted') markOnboarding('installed')
  return outcome
}

const subscribe = (l: () => void) => {
  listeners.add(l)
  return () => listeners.delete(l)
}

/** True while the browser offers a real installation. */
export function useCanPromptInstall(): boolean {
  return useSyncExternalStore(subscribe, () => deferred !== null)
}
