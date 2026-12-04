import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { LONG_PRESS_MS, TouchpadGesture, type GestureSink } from './gestures'

function setup() {
  const events: unknown[][] = []
  const sink: GestureSink = {
    move: (dx, dy) => events.push(['move', dx, dy]),
    scroll: (dx, dy) => events.push(['scroll', dx, dy]),
    click: (b) => events.push(['click', b]),
    button: (down) => events.push(['button', down]),
  }
  const g = new TouchpadGesture(sink, () => ({ pointerSpeed: 1, scrollSpeed: 1, width: 300, edgeWidth: 40 }))
  return { g, events }
}

beforeEach(() => vi.useFakeTimers())
afterEach(() => vi.useRealTimers())

describe('TouchpadGesture', () => {
  it('turns a quick tap into a left click', () => {
    const { g, events } = setup()
    g.down(1, 100, 100, 0)
    g.move(1, 102, 101)
    g.up(1, 120)
    expect(events.filter((e) => e[0] === 'click')).toEqual([['click', 'left']])
  })

  it('moves the cursor without clicking when the finger travels', () => {
    const { g, events } = setup()
    g.down(1, 100, 100, 0)
    for (let i = 1; i <= 10; i++) g.move(1, 100 + i * 5, 100)
    g.flush()
    g.up(1, 200)
    const dx = events.filter((e) => e[0] === 'move').reduce((s, e) => s + (e[1] as number), 0)
    expect(dx).toBeGreaterThan(50) // accelerated
    expect(events.some((e) => e[0] === 'click')).toBe(false)
  })

  it('two-finger tap is a right click, two-finger drag scrolls naturally', () => {
    const { g, events } = setup()
    g.down(1, 100, 100, 0)
    g.down(2, 140, 100, 10)
    g.up(1, 100)
    g.up(2, 110)
    expect(events).toContainEqual(['click', 'right'])

    events.length = 0
    g.down(1, 100, 200, 1000)
    g.down(2, 140, 200, 1000)
    g.move(1, 100, 150) // fingers move up
    g.move(2, 140, 150)
    g.flush()
    g.up(1, 1300)
    g.up(2, 1300)
    const scroll = events.find((e) => e[0] === 'scroll')!
    expect(scroll[2]).toBeGreaterThan(0) // content scrolls down
    expect(events.some((e) => e[0] === 'click')).toBe(false)
  })

  it('scrolls with one finger along the right edge', () => {
    const { g, events } = setup()
    g.down(1, 290, 200, 0)
    g.move(1, 290, 260)
    g.flush()
    g.up(1, 50)
    expect(events).toEqual([['scroll', 0, -270]])
  })

  it('long press starts a drag that ends on release', () => {
    const { g, events } = setup()
    g.down(1, 100, 100, 0)
    vi.advanceTimersByTime(LONG_PRESS_MS + 10)
    expect(g.currentMode).toBe('drag')
    g.move(1, 150, 100)
    g.up(1, 900)
    expect(events[0]).toEqual(['button', true])
    expect(events.at(-1)).toEqual(['button', false])
    expect(events.some((e) => e[0] === 'move')).toBe(true)
  })

  it('cancel releases a drag without clicking', () => {
    const { g, events } = setup()
    g.down(1, 100, 100, 0)
    vi.advanceTimersByTime(LONG_PRESS_MS + 10)
    g.cancel(1, 600)
    expect(events).toEqual([
      ['button', true],
      ['button', false],
    ])
  })
})
