import { useState } from 'react'
import { useRemote, useSnapshot } from '../lib/remote'

function statusLine(u: NonNullable<ReturnType<typeof useSnapshot>['update']>): string {
  switch (u.state) {
    case 'checking':
      return 'Перевірка оновлень…'
    case 'downloading':
      return `Завантаження версії ${u.latest} на комп’ютер… ${u.progress ?? 0}%`
    case 'installing':
      return 'Встановлення і перезапуск. Пульт підключиться знову автоматично.'
    case 'error':
      return u.error ?? 'Не вдалося перевірити оновлення'
    default:
      if (u.available) return `Доступна версія ${u.latest}`
      if (u.checked_at) return `Встановлено останню версію · перевірено о ${new Date(u.checked_at).toLocaleTimeString('uk-UA', { hour: '2-digit', minute: '2-digit' })}`
      return 'Ще не перевірено'
  }
}

export function UpdatePanel() {
  const remote = useRemote()
  const snap = useSnapshot()
  const [confirming, setConfirming] = useState(false)
  const [busy, setBusy] = useState(false)
  const u = snap.update
  if (!u) return null

  const check = async () => {
    setBusy(true)
    await remote.command('/api/update/check')
    setBusy(false)
  }
  const install = async () => {
    setConfirming(false)
    if (u.latest) await remote.command('/api/update/install', { version: u.latest })
  }
  const working = u.state === 'checking' || u.state === 'downloading' || u.state === 'installing'
  const result = u.last_result

  return (
    <section className="update-panel" aria-label="Оновлення">
      <div className="update-head">
        <span>Оновлення</span>
        <span className="update-version">Версія {u.current}</span>
      </div>
      {result && result.status !== 'success' && (
        <p className="update-warn">
          {result.status === 'rolled_back'
            ? `Не вдалося оновити до версії ${result.to}. Повернено версію ${result.from}.`
            : `Не вдалося оновити до версії ${result.to}. Якщо пульт не працює, запустіть start.bat на комп’ютері.`}
        </p>
      )}
      <p className={`update-status ${u.state === 'error' ? 'error' : ''}`} role="status">
        {statusLine(u)}
      </p>
      {u.state === 'downloading' && (
        <div className="update-progress">
          <div style={{ transform: `scaleX(${(u.progress ?? 0) / 100})` }} />
        </div>
      )}
      {u.available && u.notes && <pre className="update-notes">{u.notes}</pre>}
      {u.auto && <small>Нові версії встановлюються автоматично, коли пультом не користуються.</small>}
      {u.available && !u.can_install && u.blocked_reason && <small>{u.blocked_reason}</small>}
      {confirming ? (
        <div className="update-confirm">
          <p>
            Встановити версію {u.latest} зараз? Комп’ютер завантажить її і перезапустить пульт. Якщо щось піде не так,
            повернеться версія {u.current}. Налаштування і підключені телефони збережуться.
          </p>
          <div className="update-actions">
            <button type="button" className="btn grow" onClick={() => setConfirming(false)}>
              Скасувати
            </button>
            <button type="button" className="btn primary grow" onClick={() => void install()}>
              Встановити {u.latest}
            </button>
          </div>
        </div>
      ) : (
        <div className="update-actions">
          <button type="button" className="btn grow" disabled={busy || working} onClick={() => void check()}>
            Перевірити зараз
          </button>
          {u.available && (
            <button
              type="button"
              className="btn primary grow"
              disabled={!u.can_install || working}
              onClick={() => setConfirming(true)}
            >
              Оновити зараз
            </button>
          )}
        </div>
      )}
    </section>
  )
}
