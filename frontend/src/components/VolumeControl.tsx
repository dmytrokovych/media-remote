import { useEffect, useRef, useState, type KeyboardEvent, type PointerEvent } from 'react'
import { haptic } from '../lib/haptics'
import { useRemote, useSnapshot } from '../lib/remote'
import { Btn } from './Btn'
import { MuteIcon, VolumeIcon } from './Icons'

const SEND_INTERVAL = 60

const clamp = (v: number) => Math.max(0, Math.min(100, Math.round(v)))

export function VolumeControl() {
  const remote = useRemote()
  const snap = useSnapshot()
  const [dragValue, setDragValue] = useState<number | null>(null)
  const drag = useRef({ x: 0, start: 0, width: 1, last: 0, sentAt: 0 })
  const trailing = useRef<ReturnType<typeof setTimeout> | undefined>(undefined)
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
    const rect = e.currentTarget.getBoundingClientRect()
    drag.current = { ...drag.current, x: e.clientX, start: snap.volume, width: rect.width, last: snap.volume }
    setDragValue(snap.volume)
    haptic()
  }
  const onPointerMove = (e: PointerEvent<HTMLDivElement>) => {
    if (dragValue === null) return
    const d = drag.current
    // Relative drag (no jump to the touch point), full width = 0..100 %.
    const next = clamp(d.start + ((e.clientX - d.x) / d.width) * 100)
    if (next !== d.last) {
      if (next === 0 || next === 100) haptic(12)
      setDragValue(next)
      setLevel(next, false)
    }
  }
  const onPointerEnd = () => {
    if (dragValue === null) return
    setLevel(drag.current.last, true)
    setDragValue(null)
  }
  const onKeyDown = (e: KeyboardEvent) => {
    const step = e.key === 'ArrowRight' || e.key === 'ArrowUp' ? 2 : e.key === 'ArrowLeft' || e.key === 'ArrowDown' ? -2 : 0
    if (step) {
      e.preventDefault()
      setLevel(clamp(snap.volume + step), true)
    }
  }
  const toggleMute = () => {
    void remote.command('/api/volume', { muted: !snap.muted })
    remote.connection.patch({ muted: !snap.muted })
  }
  const step = (delta: number) => void remote.command('/api/volume', { delta })

  return (
    <div className="volume-row">
      <Btn label={snap.muted ? 'Увімкнути звук' : 'Вимкнути звук'} className={`square ${snap.muted ? 'is-muted' : ''}`} onPress={toggleMute}>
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
          onPointerDown={onPointerDown}
          onPointerMove={onPointerMove}
          onPointerUp={onPointerEnd}
          onPointerCancel={onPointerEnd}
          onKeyDown={onKeyDown}
        >
          <div className="volume-fill" style={{ transform: `scaleX(${value / 100})` }} />
          <div className="volume-label">
            <span>{muted ? 'Звук вимкнено' : 'Гучність'}</span>
            <span className="volume-value">{value}</span>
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
