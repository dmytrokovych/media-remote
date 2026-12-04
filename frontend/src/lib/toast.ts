import { useSyncExternalStore } from 'react'

let message: string | null = null
let timer: ReturnType<typeof setTimeout> | undefined
const listeners = new Set<() => void>()
const emit = () => listeners.forEach((fn) => fn())

export function showToast(text: string): void {
  clearTimeout(timer)
  message = text
  emit()
  timer = setTimeout(() => {
    message = null
    emit()
  }, 2400)
}

const subscribe = (fn: () => void) => {
  listeners.add(fn)
  return () => {
    listeners.delete(fn)
  }
}

export function useToastMessage(): string | null {
  return useSyncExternalStore(subscribe, () => message)
}
