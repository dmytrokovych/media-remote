import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { backoffDelay, CLOSE_UNAUTHORIZED, Connection } from './connection'

class FakeSocket {
  static instances: FakeSocket[] = []
  readyState = 0
  sent: string[] = []
  onopen: (() => void) | null = null
  onmessage: ((e: { data: string }) => void) | null = null
  onclose: ((e: { code: number }) => void) | null = null
  onerror: (() => void) | null = null
  constructor() {
    FakeSocket.instances.push(this)
  }
  send(data: string) {
    this.sent.push(data)
  }
  close() {
    this.readyState = 3
  }
  serverOpen() {
    this.readyState = 1
    this.onopen?.()
  }
  serverSend(msg: object) {
    this.onmessage?.({ data: JSON.stringify(msg) })
  }
  serverClose(code = 1006) {
    this.readyState = 3
    this.onclose?.({ code })
  }
}

beforeEach(() => {
  vi.useFakeTimers()
  FakeSocket.instances = []
  vi.stubGlobal('WebSocket', { OPEN: 1, CLOSING: 2, CLOSED: 3 })
  vi.stubGlobal('window', { addEventListener: vi.fn(), removeEventListener: vi.fn() })
  vi.stubGlobal('document', { addEventListener: vi.fn(), removeEventListener: vi.fn(), visibilityState: 'visible' })
})
afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

const make = () =>
  new Connection('tok', { url: 'ws://pc/ws', createSocket: () => new FakeSocket() as unknown as WebSocket })

describe('Connection', () => {
  it('authenticates and goes online on hello', () => {
    const c = make()
    c.start()
    const ws = FakeSocket.instances[0]
    ws.serverOpen()
    expect(JSON.parse(ws.sent[0])).toEqual({ t: 'auth', token: 'tok' })
    expect(c.send({ t: 'ping' })).toBe(false) // not online until hello
    ws.serverSend({ t: 'hello', name: 'PC', volume: 30, muted: true, supported: true })
    expect(c.getSnapshot()).toMatchObject({ status: 'online', name: 'PC', volume: 30, muted: true })
    expect(c.send({ t: 'move', dx: 1, dy: 1 })).toBe(true)
    c.stop()
  })

  it('reconnects with backoff after a drop and reports offline after repeated failures', () => {
    const c = make()
    c.start()
    FakeSocket.instances[0].serverClose()
    expect(c.getSnapshot().status).toBe('connecting')
    for (let i = 0; i < 4; i++) {
      vi.advanceTimersByTime(backoffDelay(i))
      FakeSocket.instances.at(-1)!.serverClose()
    }
    expect(FakeSocket.instances.length).toBe(5)
    expect(c.getSnapshot().status).toBe('offline')
    vi.advanceTimersByTime(backoffDelay(10))
    const ws = FakeSocket.instances.at(-1)!
    ws.serverOpen()
    ws.serverSend({ t: 'hello', name: 'PC', volume: 1, muted: false })
    expect(c.getSnapshot().status).toBe('online')
    c.stop()
  })

  it('tracks the server version and update state', () => {
    const c = make()
    c.start()
    const ws = FakeSocket.instances[0]
    ws.serverOpen()
    ws.serverSend({ t: 'hello', name: 'PC', volume: 1, muted: false, version: '1.1.0', update: { available: false } })
    expect(c.getSnapshot()).toMatchObject({ version: '1.1.0', update: { available: false } })
    ws.serverSend({ t: 'update', available: true, latest: '1.2.0', state: 'available' })
    expect(c.getSnapshot().update).toEqual({ available: true, latest: '1.2.0', state: 'available' })
    expect(c.getSnapshot().version).toBe('1.1.0')
    c.stop()
  })

  it('reports a new server version after reconnecting', () => {
    const changes: string[] = []
    const c = new Connection('tok', {
      url: 'ws://pc/ws',
      createSocket: () => new FakeSocket() as unknown as WebSocket,
      onVersionChange: (v) => changes.push(v),
    })
    c.start()
    let ws = FakeSocket.instances[0]
    ws.serverOpen()
    ws.serverSend({ t: 'hello', name: 'PC', volume: 1, muted: false, version: '1.1.0' })
    ws.serverClose()
    vi.advanceTimersByTime(backoffDelay(0))
    ws = FakeSocket.instances.at(-1)!
    ws.serverOpen()
    ws.serverSend({ t: 'hello', name: 'PC', volume: 1, muted: false, version: '1.2.0' })
    expect(changes).toEqual(['1.2.0'])
    c.stop()
  })

  it('stops on unauthorized close', () => {
    const c = make()
    c.start()
    FakeSocket.instances[0].serverClose(CLOSE_UNAUTHORIZED)
    expect(c.getSnapshot().status).toBe('unauthorized')
    vi.advanceTimersByTime(10000)
    expect(FakeSocket.instances.length).toBe(1)
  })

  it('detects a silently dead socket via missing pong', () => {
    const c = make()
    c.start()
    const ws = FakeSocket.instances[0]
    ws.serverOpen()
    ws.serverSend({ t: 'hello', name: 'PC', volume: 1, muted: false })
    vi.advanceTimersByTime(5000) // ping sent, no pong
    expect(ws.sent.some((s) => s.includes('ping'))).toBe(true)
    vi.advanceTimersByTime(5000)
    expect(FakeSocket.instances.length).toBeGreaterThan(1)
    c.stop()
  })

  it('caps the backoff', () => {
    expect(backoffDelay(0)).toBe(300)
    expect(backoffDelay(20)).toBe(4000)
  })
})
