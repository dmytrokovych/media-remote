import { useEffect, useRef, useState, type PointerEvent } from 'react'
import { TouchpadGesture } from '../lib/gestures'
import { haptic } from '../lib/haptics'
import { useRemote } from '../lib/remote'
import { getSettings } from '../lib/settings'

const clamp = (v: number, limit: number) => Math.max(-limit, Math.min(limit, v))
const EDGE_WIDTH = 44

export function Touchpad() {
  const remote = useRemote()
  const padRef = useRef<HTMLDivElement>(null)
  const glowRef = useRef<HTMLDivElement>(null)
  const frame = useRef(0)
  const [dragging, setDragging] = useState(false)
  const gestureRef = useRef<TouchpadGesture | null>(null)
  // Created lazily from event handlers (it reads the pad size and settings when used).
  const gesture = () =>
    (gestureRef.current ??= new TouchpadGesture(
        {
          move: (dx, dy) => remote.connection.send({ t: 'move', dx: clamp(dx, 2000), dy: clamp(dy, 2000) }),
          scroll: (dx, dy) => remote.connection.send({ t: 'scroll', dx: clamp(dx, 2400), dy: clamp(dy, 2400) }),
          click: (button) => {
            haptic(6)
            remote.realtime({ t: 'click', button }, { path: '/api/mouse/click', body: { button } })
          },
          button: (down) => {
            remote.connection.send({ t: 'button', button: 'left', down })
            if (!down) setDragging(false)
          },
          onDragStart: () => {
            haptic(30)
            setDragging(true)
          },
        },
        () => ({
          pointerSpeed: getSettings().pointerSpeed,
          scrollSpeed: getSettings().scrollSpeed,
          width: padRef.current?.clientWidth ?? 0,
          edgeWidth: EDGE_WIDTH,
        }),
      ))
  useEffect(() => () => cancelAnimationFrame(frame.current), [])

  const schedule = () => {
    if (frame.current) return
    frame.current = requestAnimationFrame(() => {
      frame.current = 0
      gesture().flush()
    })
  }

  const local = (e: PointerEvent) => {
    const rect = padRef.current!.getBoundingClientRect()
    return [e.clientX - rect.left, e.clientY - rect.top] as const
  }
  const showGlow = (x: number, y: number, visible: boolean) => {
    const glow = glowRef.current
    if (!glow) return
    glow.style.transform = `translate(${x}px, ${y}px)`
    glow.style.opacity = visible ? '1' : '0'
  }

  const onDown = (e: PointerEvent<HTMLDivElement>) => {
    e.currentTarget.setPointerCapture(e.pointerId)
    const [x, y] = local(e)
    gesture().down(e.pointerId, x, y, e.timeStamp)
    if (e.isPrimary) showGlow(x, y, true)
  }
  const onMove = (e: PointerEvent<HTMLDivElement>) => {
    const [x, y] = local(e)
    gesture().move(e.pointerId, x, y)
    if (e.isPrimary) showGlow(x, y, true)
    schedule()
  }
  const onUp = (e: PointerEvent<HTMLDivElement>) => {
    gesture().up(e.pointerId, e.timeStamp)
    if (e.isPrimary) showGlow(...local(e), false)
  }
  const onCancel = (e: PointerEvent<HTMLDivElement>) => {
    gesture().cancel(e.pointerId, e.timeStamp)
    showGlow(0, 0, false)
  }

  return (
    <div
      ref={padRef}
      className={`touchpad ${dragging ? 'dragging' : ''}`}
      onPointerDown={onDown}
      onPointerMove={onMove}
      onPointerUp={onUp}
      onPointerCancel={onCancel}
      onContextMenu={(e) => e.preventDefault()}
      aria-label="Тачпад"
    >
      <div className="touchpad-hint">
        Дотик: клік · Двома пальцями: прокручування або правий клік · Утримання: перетягування
      </div>
      <div className="touchpad-edge" />
      <div ref={glowRef} className="touch-glow" />
    </div>
  )
}
