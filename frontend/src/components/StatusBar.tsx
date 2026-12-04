import type { Status } from '../lib/connection'
import { useSnapshot } from '../lib/remote'
import { SettingsIcon } from './Icons'

const LABELS: Record<Status, string> = {
  online: 'Підключено',
  connecting: 'Підключення…',
  offline: 'Немає зв’язку · повторна спроба',
  unauthorized: 'Не підключено',
}

export function StatusBar({ onSettings }: { onSettings: () => void }) {
  const snap = useSnapshot()
  return (
    <header className="statusbar">
      <div className={`status status-${snap.status}`} role="status" aria-live="polite">
        <span className="dot" />
        <div>
          <div className="pc-name">{snap.name || 'Комп’ютер'}</div>
          <div className="status-text">{LABELS[snap.status]}</div>
        </div>
      </div>
      <button
        type="button"
        className="icon-btn"
        aria-label={snap.update?.available ? 'Налаштування (є оновлення)' : 'Налаштування'}
        onClick={onSettings}
      >
        <SettingsIcon />
        {snap.update?.available && <span className="badge" />}
      </button>
      {snap.status === 'offline' && (
        <div className="offline-banner">
          Комп’ютер не відповідає. Перевірте, що пульт запущено, а телефон і комп’ютер у тій самій мережі Wi-Fi.
        </div>
      )}
    </header>
  )
}
