import { useEffect, useRef, useState, type KeyboardEvent, type PointerEvent } from 'react'
import { haptic } from '../lib/haptics'
import { useRemote, useSnapshot } from '../lib/remote'
import { Btn } from './Btn'
import { MuteIcon, VolumeIcon } from './Icons'

/** While dragging, at most one WebSocket message per interval (plus a final one on release). */
export const SEND_INTERVAL = 60
/** A tap on the track (no drag) changes the volume by this step toward the tap, never jumps to it. */
export const TAP_STEP = 5
const DRAG_THRESHOLD = 6

const clamp = (v: number) => Math.max(0, Math.min(100, Math.round(v)))

export function VolumeControl() {
  const remote = useRemote()
  const snap = useSnapshot()
  const [dragValue, setDragValue] = useState<number | null>(null)
  const drag = useRef({ x: 0, start: 0, width: 1, last: 0, sentAt: 0, moved: false, left: 0 })
  const trailing = useRef<ReturnType<typeof setTimeout> | undefined>(undefined)
  const trackRef = useRef<HTMLDivElement>(null)
  useEffect(() => () => clearTimeout(trailing.current), [])

  const value = dragValue ?? snap.volume
  const muted = snap.muted && dragValue === null

  const setLevel = (level: number, final: boolean) => {
    const d = drag.current
    d.last = level
    clearTimeout(trailing.current)
    const send = () => {
      d.sentAt = Date.now()
      if (final) {
        remote.realtime({ t: 'volume', level }, { path: '/api/volume', body: { level } })
        remote.connection.patch({ volume: level, muted: false })
      } else {
        remote.connection.send({ t: 'volume', level })
      }
    }
    if (final || Date.now() - d.sentAt >= SEND_INTERVAL) send()
    else trailing.current = setTimeout(send, SEND_INTERVAL)
  }

  const onPointerDown = (e: PointerEvent<HTMLDivElement>) => {
    e.currentTarget.setPointerCapture(e.pointerId)
    const rect = (trackRef.current ?? e.currentTarget).getBoundingClientRect()
    drag.current = {
      ...drag.current,
      x: e.clientX,
      start: snap.volume,
      width: rect.width,
      left: rect.left,
      last: snap.volume,
      moved: false,
    }
    setDragValue(snap.volume)
    haptic()
  }
  const onPointerMove = (e: PointerEvent<HTMLDivElement>) => {
    if (dragValue === null) return
    const d = drag.current
    if (!d.moved && Math.abs(e.clientX - d.x) < DRAG_THRESHOLD) return
    d.moved = true
    // Relative drag (no jump to the touch point), the track's width = 0..100 %.
    const next = clamp(d.start + ((e.clientX - d.x) / d.width) * 100)
    if (next !== d.last) {
      if (next === 0 || next === 100) haptic(12)
      setDragValue(next)
      setLevel(next, false)
    }
  }
  const onPointerEnd = (e: PointerEvent<HTMLDivElement>) => {
    if (dragValue === null) return
    const d = drag.current
    if (!d.moved && e.type === 'pointerup') {
      // Tap: one step toward the tapped side of the thumb.
      const tapped = ((e.clientX - d.left) / d.width) * 100
      const next = clamp(tapped > d.start ? Math.min(tapped, d.start + TAP_STEP) : Math.max(tapped, d.start - TAP_STEP))
      if (next !== d.start) setLevel(next, true)
    } else if (d.moved) {
      setLevel(d.last, true)
    }
    setDragValue(null)
  }
  const onKeyDown = (e: KeyboardEvent) => {
    const keys: Record<string, number> = { ArrowRight: 2, ArrowUp: 2, ArrowLeft: -2, ArrowDown: -2, PageUp: 10, PageDown: -10 }
    if (e.key in keys) {
      e.preventDefault()
      setLevel(clamp(snap.volume + keys[e.key]), true)
    }
  }
  const toggleMute = () => {
    void remote.command('/api/volume', { muted: !snap.muted })
    remote.connection.patch({ muted: !snap.muted })
  }
  const step = (delta: number) => void remote.command('/api/volume', { delta })

  return (
    <div className="volume-row">
      <Btn
        label={snap.muted ? 'Увімкнути звук' : 'Вимкнути звук'}
        className={`mute-btn ${snap.muted ? 'is-muted' : ''}`}
        aria-pressed={snap.muted}
        onPress={toggleMute}
      >
        {snap.muted ? <MuteIcon /> : <VolumeIcon />}
      </Btn>
      {snap.volumeSupported ? (
        <div
          className={`volume-slider ${dragValue !== null ? 'dragging' : ''} ${muted ? 'muted' : ''}`}
          role="slider"
          tabIndex={0}
          aria-label="Гучність"
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={value}
          aria-valuetext={muted ? `${value}%, звук вимкнено` : `${value}%`}
          onPointerDown={onPointerDown}
          onPointerMove={onPointerMove}
          onPointerUp={onPointerEnd}
          onPointerCancel={onPointerEnd}
          onKeyDown={onKeyDown}
        >
          <div className="volume-head">
            <span>{muted ? 'Звук вимкнено' : 'Гучність'}</span>
            <span className="volume-value">{value}%</span>
          </div>
          <div className="volume-track" ref={trackRef}>
            <div className="volume-fill" style={{ transform: `scaleX(${value / 100})` }} />
            <div className="volume-thumb" style={{ left: `${value}%` }} />
          </div>
        </div>
      ) : (
        <div className="volume-steps">
          <Btn label="Тихіше" className="pill" repeat onPress={() => step(-4)}>
            −
          </Btn>
          <span className="muted-text">Гучність</span>
          <Btn label="Голосніше" className="pill" repeat onPress={() => step(4)}>
            +
          </Btn>
        </div>
      )}
    </div>
  )
}
