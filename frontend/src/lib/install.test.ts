import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { detectPlatform, markOnboarding, onboardingState, promptInstall, shouldOfferInstall } from './install'

const store = new Map<string, string>()
beforeEach(() => {
  store.clear()
  vi.stubGlobal('localStorage', {
    getItem: (k: string) => store.get(k) ?? null,
    setItem: (k: string, v: string) => store.set(k, v),
    removeItem: (k: string) => store.delete(k),
  })
  vi.stubGlobal('window', { matchMedia: () => ({ matches: false }) })
  vi.stubGlobal('navigator', { userAgent: 'Mozilla/5.0 (Linux; Android 14; Pixel 7)', maxTouchPoints: 5 })
})
afterEach(() => vi.unstubAllGlobals())

describe('install onboarding', () => {
  it('is offered once, until dismissed or installed', () => {
    expect(shouldOfferInstall()).toBe(true)
    markOnboarding('dismissed')
    expect(onboardingState()).toBe('dismissed')
    expect(shouldOfferInstall()).toBe(false)
  })

  it('is not offered when already running from the home screen', () => {
    vi.stubGlobal('window', { matchMedia: () => ({ matches: true }) })
    expect(shouldOfferInstall()).toBe(false)
  })

  it('never claims to install without a real browser prompt', async () => {
    expect(await promptInstall()).toBe('unavailable')
    expect(onboardingState()).toBe(null)
  })

  it('detects the platform for the right instructions', () => {
    expect(detectPlatform('Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)', 5)).toBe('ios')
    expect(detectPlatform('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)', 5)).toBe('ios')
    expect(detectPlatform('Mozilla/5.0 (Linux; Android 14; Pixel 7)', 5)).toBe('android')
    expect(detectPlatform('Mozilla/5.0 (Windows NT 10.0; Win64; x64)', 0)).toBe('other')
  })
})
