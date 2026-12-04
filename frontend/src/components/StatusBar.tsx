import type { Status } from '../lib/connection'
import { useSnapshot } from '../lib/remote'
import { SettingsIcon } from './Icons'

const LABELS: Record<Status, string> = {
  online: 'Connected',
  connecting: 'Connecting…',
  offline: 'Offline · retrying',
  unauthorized: 'Not paired',
}

export function StatusBar({ onSettings }: { onSettings: () => void }) {
  const snap = useSnapshot()
  return (
    <header className="statusbar">
      <div className={`status status-${snap.status}`} role="status" aria-live="polite">
        <span className="dot" />
        <div>
          <div className="pc-name">{snap.name || 'Media PC'}</div>
          <div className="status-text">{LABELS[snap.status]}</div>
        </div>
      </div>
      <button
        type="button"
        className="icon-btn"
        aria-label={snap.update?.available ? 'Settings (update available)' : 'Settings'}
        onClick={onSettings}
      >
        <SettingsIcon />
        {snap.update?.available && <span className="badge" />}
      </button>
      {snap.status === 'offline' && (
        <div className="offline-banner">
          Can’t reach the PC. Check that Media Remote is running and both devices are on the same Wi-Fi.
        </div>
      )}
    </header>
  )
}
