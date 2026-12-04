export interface GestureSink {
  move(dx: number, dy: number): void
  /** Wheel units (120 = one notch); positive dy scrolls content down, positive dx scrolls right. */
  scroll(dx: number, dy: number): void
  click(button: 'left' | 'right'): void
  button(down: boolean): void
  onDragStart?(): void
}

export interface GestureOptions {
  pointerSpeed: number
  scrollSpeed: number
  /** Pad width in px; touches starting within `edgeWidth` of the right edge scroll instead. */
  width: number
  edgeWidth: number
}

export const TAP_MAX_MS = 300
export const TAP_SLOP = 8
export const LONG_PRESS_MS = 450
const TWO_TAP_MAX_MS = 350
const TWO_TAP_SLOP = 16
const SCROLL_GAIN = 3

type Mode = 'idle' | 'pending' | 'move' | 'drag' | 'two' | 'edge'

interface Pointer {
  x: number
  y: number
}

/** Mild pointer acceleration: precise when slow, fast across the screen when flicked. */
export function pointerGain(distance: number, speed: number): number {
  return speed * (1 + Math.min(distance, 30) / 15)
}

/**
 * Laptop-style touchpad gestures, independent of the DOM so they can be unit tested:
 *  - one finger: move · tap: left click · hold still then move: drag
 *  - two fingers: scroll · two-finger tap: right click
 *  - one finger along the right edge: scroll
 */
export class TouchpadGesture {
  private pointers = new Map<number, Pointer>()
  private mode: Mode = 'idle'
  private startTime = 0
  private travelled = 0
  private longPress: ReturnType<typeof setTimeout> | undefined
  private mx = 0
  private my = 0
  private sx = 0
  private sy = 0

  constructor(
    private readonly sink: GestureSink,
    private readonly options: () => GestureOptions,
  ) {}

  get currentMode(): Mode {
    return this.mode
  }

  down(id: number, x: number, y: number, time: number): void {
    this.pointers.set(id, { x, y })
    if (this.pointers.size === 1) {
      this.startTime = time
      this.travelled = 0
      const { width, edgeWidth } = this.options()
      if (x > width - edgeWidth) {
        this.mode = 'edge'
        return
      }
      this.mode = 'pending'
      this.longPress = setTimeout(() => {
        if (this.mode === 'pending') {
          this.mode = 'drag'
          this.sink.button(true)
          this.sink.onDragStart?.()
        }
      }, LONG_PRESS_MS)
    } else if (this.pointers.size === 2 && this.mode !== 'drag') {
      clearTimeout(this.longPress)
      this.mode = 'two'
      this.travelled = 0
    }
  }

  move(id: number, x: number, y: number): void {
    const p = this.pointers.get(id)
    if (!p) return
    const dx = x - p.x
    const dy = y - p.y
    p.x = x
    p.y = y
    const dist = Math.hypot(dx, dy)
    const { pointerSpeed, scrollSpeed } = this.options()
    switch (this.mode) {
      case 'pending':
      case 'move':
      case 'drag': {
        if (this.pointers.size > 1 && this.mode !== 'drag') return
        this.travelled += dist
        if (this.mode === 'pending' && this.travelled > TAP_SLOP) {
          clearTimeout(this.longPress)
          this.mode = 'move'
        }
        const gain = pointerGain(dist, pointerSpeed)
        this.mx += dx * gain
        this.my += dy * gain
        break
      }
      case 'two': {
        // Each finger contributes half, so the sum is the average finger movement.
        this.travelled += dist
        this.sx -= (dx * SCROLL_GAIN * scrollSpeed) / 2
        this.sy -= (dy * SCROLL_GAIN * scrollSpeed) / 2
        break
      }
      case 'edge':
        this.sy -= dy * SCROLL_GAIN * scrollSpeed * 1.5
        break
      default:
        break
    }
  }

  up(id: number, time: number): void {
    this.end(id, time, false)
  }

  cancel(id: number, time: number): void {
    this.end(id, time, true)
  }

  private end(id: number, time: number, cancelled: boolean): void {
    if (!this.pointers.delete(id) || this.pointers.size > 0) return
    clearTimeout(this.longPress)
    const elapsed = time - this.startTime
    if (this.mode === 'drag') {
      this.flush()
      this.sink.button(false)
    } else if (!cancelled && this.mode === 'pending' && elapsed < TAP_MAX_MS && this.travelled <= TAP_SLOP) {
      this.sink.click('left')
    } else if (!cancelled && this.mode === 'two' && elapsed < TWO_TAP_MAX_MS && this.travelled < TWO_TAP_SLOP) {
      this.sink.click('right')
    }
    this.flush()
    this.mode = 'idle'
    this.mx = this.my = this.sx = this.sy = 0
  }

  /** Emits accumulated whole-pixel movement / wheel units; call once per animation frame. */
  flush(): void {
    const ix = Math.trunc(this.mx)
    const iy = Math.trunc(this.my)
    if (ix || iy) {
      this.sink.move(ix, iy)
      this.mx -= ix
      this.my -= iy
    }
    const wx = Math.trunc(this.sx)
    const wy = Math.trunc(this.sy)
    if (wx || wy) {
      this.sink.scroll(wx, wy)
      this.sx -= wx
      this.sy -= wy
    }
  }
}
