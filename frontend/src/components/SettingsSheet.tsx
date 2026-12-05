import { useEffect, useRef, useSyncExternalStore, type CSSProperties } from 'react'
import { getSettings, subscribeSettings, updateSettings, type PlayMode } from '../lib/settings'
import { isStandalone } from '../lib/install'
import { CloseIcon, InstallIcon } from './Icons'
import { UpdatePanel } from './UpdatePanel'

const fmt = (v: number) => `${v.toFixed(1).replace('.', ',')}×`

export function SettingsSheet({
  onClose,
  onUnpair,
  onInstall,
}: {
  onClose: () => void
  onUnpair: () => void
  onInstall: () => void
}) {
  const s = useSyncExternalStore(subscribeSettings, getSettings)
  const closeRef = useRef<HTMLButtonElement>(null)
  const modes: { id: PlayMode; label: string }[] = [
    { id: 'media_key', label: 'Медіаклавіша' },
    { id: 'keyboard', label: 'Пробіл' },
  ]

  useEffect(() => {
    closeRef.current?.focus({ preventScroll: true })
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  return (
    <div className="sheet-backdrop" onClick={onClose}>
      <div
        className="sheet settings-sheet"
        role="dialog"
        aria-modal="true"
        aria-labelledby="settings-title"
        onClick={(e) => e.stopPropagation()}
      >
        <header className="sheet-header">
          <h2 id="settings-title">Налаштування</h2>
          <button ref={closeRef} type="button" className="icon-btn sheet-close" aria-label="Закрити налаштування" title="Готово" onClick={onClose}>
            <CloseIcon size={22} />
          </button>
        </header>

        <div className="sheet-body">
          <label className="setting">
            <span className="setting-line">
              <span>Швидкість курсора</span>
              <output className="setting-value">{fmt(s.pointerSpeed)}</output>
            </span>
            <input
              type="range"
              className="range"
              min={0.6}
              max={3.5}
              step={0.1}
              value={s.pointerSpeed}
              style={{ '--fill': `${((s.pointerSpeed - 0.6) / 2.9) * 100}%` } as CSSProperties}
              onChange={(e) => updateSettings({ pointerSpeed: Number(e.target.value) })}
            />
          </label>
          <label className="setting">
            <span className="setting-line">
              <span>Швидкість прокручування</span>
              <output className="setting-value">{fmt(s.scrollSpeed)}</output>
            </span>
            <input
              type="range"
              className="range"
              min={0.3}
              max={3}
              step={0.1}
              value={s.scrollSpeed}
              style={{ '--fill': `${((s.scrollSpeed - 0.3) / 2.7) * 100}%` } as CSSProperties}
              onChange={(e) => updateSettings({ scrollSpeed: Number(e.target.value) })}
            />
          </label>

          <div className="setting">
            <span id="play-mode-label">Кнопка «Відтворити / пауза»</span>
            <div className="choice" role="radiogroup" aria-labelledby="play-mode-label">
              {modes.map((m) => (
                <button
                  key={m.id}
                  type="button"
                  role="radio"
                  aria-checked={s.playMode === m.id}
                  className={s.playMode === m.id ? 'active' : ''}
                  onClick={() => updateSettings({ playMode: m.id })}
                >
                  {m.label}
                </button>
              ))}
            </div>
            <small>«Пробіл» — якщо замість браузера реагує інша програма (наприклад, Spotify).</small>
          </div>

          <label className="setting row">
            <span>Вібрація під час натискання</span>
            <input
              type="checkbox"
              role="switch"
              className="switch"
              checked={s.haptics}
              onChange={(e) => updateSettings({ haptics: e.target.checked })}
            />
          </label>

          <UpdatePanel />

          {!isStandalone() && (
            <button type="button" className="btn wide subtle" onClick={onInstall}>
              <InstallIcon size={20} />
              <span>Додати пульт на головний екран</span>
            </button>
          )}

          <button type="button" className="btn wide danger" onClick={onUnpair}>
            Відключити цей телефон
          </button>
        </div>
      </div>
    </div>
  )
}
