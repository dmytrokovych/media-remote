import { useState, type FormEvent } from 'react'
import { ApiError, apiFetch } from '../lib/api'
import { RemoteIcon } from './Icons'

export function PairScreen({ onPaired, notice }: { onPaired: (token: string) => void; notice: string | null }) {
  const [pin, setPin] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  const pair = async (code: string) => {
    if (busy || code.length !== 6) return
    setBusy(true)
    setError(null)
    try {
      const res = await apiFetch<{ token: string }>('/api/pair', { body: { pin: code } })
      onPaired(res.token)
    } catch (err) {
      setError(err instanceof ApiError && err.status === 401 ? 'Неправильний PIN-код. Перевірте екран комп’ютера.' : (err as Error).message)
      setPin('')
    } finally {
      setBusy(false)
    }
  }

  const submit = (e: FormEvent) => {
    e.preventDefault()
    void pair(pin)
  }

  return (
    <div className="pair">
      <div className="pair-mark">
        <RemoteIcon size={34} />
      </div>
      <h1>Пульт керування</h1>
      <p className="muted-text">
        Відскануйте QR-код на екрані комп’ютера камерою телефона або введіть 6-значний PIN-код зі сторінки підключення.
      </p>
      {notice && <p className="pair-notice">{notice}</p>}
      <form onSubmit={submit} className="pair-form">
        <input
          className="pin-input"
          inputMode="numeric"
          autoComplete="one-time-code"
          pattern="[0-9]*"
          maxLength={6}
          placeholder="••••••"
          aria-label="PIN-код"
          value={pin}
          onChange={(e) => {
            const digits = e.target.value.replace(/\D/g, '').slice(0, 6)
            setPin(digits)
            if (digits.length === 6) void pair(digits)
          }}
        />
        {error && <p className="pair-error">{error}</p>}
        <button type="submit" className="btn primary wide" disabled={busy || pin.length !== 6}>
          {busy ? 'Підключення…' : 'Підключити'}
        </button>
      </form>
    </div>
  )
}
