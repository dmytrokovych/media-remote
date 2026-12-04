export type Status = 'connecting' | 'online' | 'offline' | 'unauthorized'

export interface UpdateInfo {
  current: string
  latest: string | null
  available: boolean
  notes: string
  published: string | null
  state: 'idle' | 'checking' | 'up_to_date' | 'available' | 'downloading' | 'installing' | 'error'
  progress: number | null
  error: string | null
  checked_at: string | null
  can_install: boolean
  blocked_reason: string | null
  /** Installs new versions by itself when the remote is idle (1.2.0+). */
  auto?: boolean
  last_result: { status: 'success' | 'rolled_back' | 'failed'; from: string; to: string; message?: string } | null
}

export interface Snapshot {
  status: Status
  name: string
  volume: number
  muted: boolean
  volumeSupported: boolean
  /** Server app version, from the latest hello. */
  version: string
  update: UpdateInfo | null
}

export type ClientMessage =
  | { t: 'move'; dx: number; dy: number }
  | { t: 'scroll'; dx: number; dy: number }
  | { t: 'click'; button: 'left' | 'right' | 'middle'; double?: boolean }
  | { t: 'button'; button: 'left' | 'right' | 'middle'; down: boolean }
  | { t: 'key'; key: string; modifiers?: string[]; repeat?: number }
  | { t: 'text'; text: string }
  | { t: 'volume'; level: number }
  | { t: 'ping' }

export const CLOSE_UNAUTHORIZED = 4401
const PING_EVERY = 4000
const PONG_TIMEOUT = 3500
const TICK = 1000

/** 0.3s, 0.6s, 1.2s, 2.4s, then every 4s. */
export function backoffDelay(attempt: number): number {
  return Math.min(4000, 300 * 2 ** attempt)
}

export function defaultWsUrl(loc: Location = location): string {
  return `${loc.protocol === 'https:' ? 'wss' : 'ws'}://${loc.host}/ws`
}

type SocketFactory = (url: string) => WebSocket

/**
 * Keeps one authenticated WebSocket alive: reconnects with backoff, detects silently dead
 * sockets (phone asleep, Wi-Fi roaming) with ping/pong, and reconnects immediately when the
 * page becomes visible or the network comes back.
 */
export class Connection {
  private ws: WebSocket | null = null
  private snapshot: Snapshot = {
    status: 'connecting',
    name: '',
    volume: 0,
    muted: false,
    volumeSupported: true,
    version: '',
    update: null,
  }
  private listeners = new Set<() => void>()
  private retryTimer: ReturnType<typeof setTimeout> | undefined
  private tickTimer: ReturnType<typeof setInterval> | undefined
  private attempt = 0
  private lastSeen = 0
  private lastPing = 0
  private stopped = true
  private readonly url: string
  private readonly createSocket: SocketFactory
  private readonly onServerError: (message: string) => void
  private readonly onVersionChange: (version: string) => void

  constructor(
    private readonly token: string,
    options: {
      url?: string
      createSocket?: SocketFactory
      onServerError?: (message: string) => void
      /** Called when the PC reconnects with a different app version (i.e. after an update). */
      onVersionChange?: (version: string) => void
    } = {},
  ) {
    this.url = options.url ?? defaultWsUrl()
    this.createSocket = options.createSocket ?? ((u) => new WebSocket(u))
    this.onServerError = options.onServerError ?? (() => {})
    this.onVersionChange = options.onVersionChange ?? (() => {})
  }

  subscribe = (fn: () => void) => {
    this.listeners.add(fn)
    return () => {
      this.listeners.delete(fn)
    }
  }

  getSnapshot = () => this.snapshot

  start(): void {
    if (!this.stopped) return
    this.stopped = false
    this.open()
    this.tickTimer = setInterval(this.tick, TICK)
    window.addEventListener('online', this.wake)
    window.addEventListener('focus', this.wake)
    document.addEventListener('visibilitychange', this.wake)
  }

  stop(): void {
    this.stopped = true
    clearTimeout(this.retryTimer)
    clearInterval(this.tickTimer)
    window.removeEventListener('online', this.wake)
    window.removeEventListener('focus', this.wake)
    document.removeEventListener('visibilitychange', this.wake)
    this.drop()
  }

  /** Sends a real-time message; returns false when not connected so callers can fall back to REST. */
  send(msg: ClientMessage): boolean {
    const ws = this.ws
    if (!ws || ws.readyState !== WebSocket.OPEN || this.snapshot.status !== 'online') return false
    ws.send(JSON.stringify(msg))
    return true
  }

  /** Optimistic local update (e.g. while dragging the volume slider). */
  patch(patch: Partial<Snapshot>): void {
    this.set(patch)
  }

  private set(patch: Partial<Snapshot>): void {
    this.snapshot = { ...this.snapshot, ...patch }
    this.listeners.forEach((fn) => fn())
  }

  private drop(): void {
    const ws = this.ws
    this.ws = null
    if (ws) {
      ws.onopen = ws.onmessage = ws.onclose = ws.onerror = null
      try {
        ws.close()
      } catch {
        // already closed
      }
    }
  }

  private open(): void {
    clearTimeout(this.retryTimer)
    this.drop()
    if (this.snapshot.status === 'online') this.set({ status: 'connecting' })
    let ws: WebSocket
    try {
      ws = this.createSocket(this.url)
    } catch {
      this.scheduleRetry()
      return
    }
    this.ws = ws
    ws.onopen = () => ws.send(JSON.stringify({ t: 'auth', token: this.token }))
    ws.onmessage = (event) => {
      this.lastSeen = Date.now()
      let msg: Record<string, unknown>
      try {
        msg = JSON.parse(String(event.data))
      } catch {
        return
      }
      if (msg.t === 'hello' || msg.t === 'state') {
        if (msg.t === 'hello') {
          this.attempt = 0
          const previous = this.snapshot.version
          if (previous && typeof msg.version === 'string' && msg.version !== previous) this.onVersionChange(msg.version)
        }
        this.set({
          status: 'online',
          ...(typeof msg.name === 'string' ? { name: msg.name } : {}),
          volume: Number(msg.volume) || 0,
          muted: Boolean(msg.muted),
          volumeSupported: msg.supported !== false,
          ...(typeof msg.version === 'string' ? { version: msg.version } : {}),
          ...(msg.update && typeof msg.update === 'object' ? { update: msg.update as UpdateInfo } : {}),
        })
      } else if (msg.t === 'update') {
        const { t: _t, ...update } = msg
        void _t
        this.set({ update: update as unknown as UpdateInfo })
      } else if (msg.t === 'error' && typeof msg.message === 'string') {
        this.onServerError(msg.message)
      }
    }
    ws.onclose = (event) => {
      if (this.ws !== ws) return
      this.ws = null
      if (event.code === CLOSE_UNAUTHORIZED) {
        this.stopped = true
        this.set({ status: 'unauthorized' })
        return
      }
      this.scheduleRetry()
    }
  }

  private scheduleRetry(): void {
    if (this.stopped) return
    // Stay on "connecting" for brief blips; report "offline" once it is clearly down.
    this.set({ status: this.attempt >= 3 ? 'offline' : 'connecting' })
    this.retryTimer = setTimeout(() => this.open(), backoffDelay(this.attempt++))
  }

  private tick = (): void => {
    const ws = this.ws
    if (this.stopped || !ws || ws.readyState !== WebSocket.OPEN || this.snapshot.status !== 'online') return
    const now = Date.now()
    if (this.lastPing > this.lastSeen && now - this.lastPing > PONG_TIMEOUT) {
      this.drop() // no pong: the socket is dead even if the browser has not noticed yet
      this.scheduleRetry()
    } else if (now - this.lastPing >= PING_EVERY) {
      this.ping()
    }
  }

  private ping(): void {
    this.lastPing = Date.now()
    this.ws?.send(JSON.stringify({ t: 'ping' }))
  }

  private wake = (): void => {
    if (this.stopped || document.visibilityState === 'hidden') return
    if (!this.ws || this.ws.readyState === WebSocket.CLOSED || this.ws.readyState === WebSocket.CLOSING) {
      this.attempt = 0
      this.open()
    } else if (this.ws.readyState === WebSocket.OPEN && this.snapshot.status === 'online') {
      this.ping() // verify the socket survived the sleep
    }
  }
}
