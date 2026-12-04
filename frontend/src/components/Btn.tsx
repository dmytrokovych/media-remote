import { useEffect, useRef, type ButtonHTMLAttributes, type MouseEvent, type ReactNode } from 'react'
import { haptic } from '../lib/haptics'

interface BtnProps extends Omit<ButtonHTMLAttributes<HTMLButtonElement>, 'onClick'> {
  label: string
  onPress: () => void
  /** Repeat while held (seek, arrows, backspace). */
  repeat?: boolean
  children: ReactNode
}

const REPEAT_DELAY = 450
const REPEAT_EVERY = 220

export function Btn({ label, onPress, repeat, children, className = '', ...rest }: BtnProps) {
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined)
  const pressRef = useRef(onPress)
  useEffect(() => {
    pressRef.current = onPress
  })
  useEffect(() => () => clearTimeout(timer.current), [])

  const stop = () => clearTimeout(timer.current)
  const start = () => {
    haptic()
    if (!repeat) return
    pressRef.current()
    const loop = () => {
      haptic(4)
      pressRef.current()
      timer.current = setTimeout(loop, REPEAT_EVERY)
    }
    timer.current = setTimeout(loop, REPEAT_DELAY)
  }
  const click = (e: MouseEvent) => {
    // Repeating buttons already fired on pointer-down; still support keyboard activation.
    if (!repeat || e.detail === 0) onPress()
  }

  return (
    <button
      type="button"
      aria-label={label}
      title={label}
      className={`btn ${className}`}
      onPointerDown={start}
      onPointerUp={stop}
      onPointerLeave={stop}
      onPointerCancel={stop}
      onClick={click}
      onContextMenu={(e) => e.preventDefault()}
      {...rest}
    >
      {children}
    </button>
  )
}
