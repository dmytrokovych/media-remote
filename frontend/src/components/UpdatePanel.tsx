import { useState } from 'react'
import { useRemote, useSnapshot } from '../lib/remote'

function statusLine(u: NonNullable<ReturnType<typeof useSnapshot>['update']>): string {
  switch (u.state) {
    case 'checking':
      return 'Checking for updates…'
    case 'downloading':
      return `Downloading ${u.latest} on the PC… ${u.progress ?? 0}%`
    case 'installing':
      return 'Installing and restarting. The remote reconnects automatically.'
    case 'error':
      return u.error ?? 'The update check failed'
    default:
      if (u.available) return `Version ${u.latest} is available`
      if (u.checked_at) return `Up to date · checked ${new Date(u.checked_at).toLocaleTimeString()}`
      return 'Not checked yet'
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
    <section className="update-panel" aria-label="Software update">
      <div className="update-head">
        <span>Software update</span>
        <span className="update-version">Installed {u.current}</span>
      </div>
      {result && result.status !== 'success' && (
        <p className="update-warn">{result.message ?? `Update to ${result.to} failed`}</p>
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
      {u.available && !u.can_install && u.blocked_reason && <small>{u.blocked_reason}</small>}
      {confirming ? (
        <div className="update-confirm">
          <p>
            Install {u.latest} now? The PC downloads it, restarts Media Remote and restores {u.current} if anything
            fails. Settings and pairing are kept.
          </p>
          <div className="update-actions">
            <button type="button" className="btn grow" onClick={() => setConfirming(false)}>
              Cancel
            </button>
            <button type="button" className="btn primary grow" onClick={() => void install()}>
              Install {u.latest}
            </button>
          </div>
        </div>
      ) : (
        <div className="update-actions">
          <button type="button" className="btn grow" disabled={busy || working} onClick={() => void check()}>
            Check now
          </button>
          {u.available && (
            <button
              type="button"
              className="btn primary grow"
              disabled={!u.can_install || working}
              onClick={() => setConfirming(true)}
            >
              Update &amp; restart
            </button>
          )}
        </div>
      )}
    </section>
  )
}
