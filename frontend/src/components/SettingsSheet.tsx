import { useSyncExternalStore } from 'react'
import { getSettings, subscribeSettings, updateSettings, type PlayMode } from '../lib/settings'
import { UpdatePanel } from './UpdatePanel'

export function SettingsSheet({ onClose, onUnpair }: { onClose: () => void; onUnpair: () => void }) {
  const s = useSyncExternalStore(subscribeSettings, getSettings)
  const modes: { id: PlayMode; label: string }[] = [
    { id: 'media_key', label: 'Media key' },
    { id: 'keyboard', label: 'Space key' },
  ]

  return (
    <div className="sheet-backdrop" onClick={onClose}>
      <div className="sheet" role="dialog" aria-label="Settings" onClick={(e) => e.stopPropagation()}>
        <div className="sheet-handle" />
        <h2>Settings</h2>

        <label className="setting">
          <span>Pointer speed</span>
          <input
            type="range"
            min={0.6}
            max={3.5}
            step={0.1}
            value={s.pointerSpeed}
            onChange={(e) => updateSettings({ pointerSpeed: Number(e.target.value) })}
          />
        </label>
        <label className="setting">
          <span>Scroll speed</span>
          <input
            type="range"
            min={0.3}
            max={3}
            step={0.1}
            value={s.scrollSpeed}
            onChange={(e) => updateSettings({ scrollSpeed: Number(e.target.value) })}
          />
        </label>

        <div className="setting">
          <span>Play / Pause sends</span>
          <div className="choice">
            {modes.map((m) => (
              <button
                key={m.id}
                type="button"
                className={s.playMode === m.id ? 'active' : ''}
                onClick={() => updateSettings({ playMode: m.id })}
              >
                {m.label}
              </button>
            ))}
          </div>
          <small>Use “Space key” if another app (e.g. Spotify) reacts instead of the browser.</small>
        </div>

        <label className="setting row">
          <span>Vibration feedback</span>
          <input type="checkbox" checked={s.haptics} onChange={(e) => updateSettings({ haptics: e.target.checked })} />
        </label>

        <UpdatePanel />

        <button type="button" className="btn danger wide" onClick={onUnpair}>
          Unpair this phone
        </button>
        <button type="button" className="btn wide" onClick={onClose}>
          Done
        </button>
      </div>
    </div>
  )
}
