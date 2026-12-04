import { useSyncExternalStore } from 'react'
import { getSettings, subscribeSettings, updateSettings, type PlayMode } from '../lib/settings'
import { isStandalone } from '../lib/install'
import { InstallIcon } from './Icons'
import { UpdatePanel } from './UpdatePanel'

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
  const modes: { id: PlayMode; label: string }[] = [
    { id: 'media_key', label: 'Медіаклавіша' },
    { id: 'keyboard', label: 'Пробіл' },
  ]

  return (
    <div className="sheet-backdrop" onClick={onClose}>
      <div className="sheet" role="dialog" aria-label="Налаштування" onClick={(e) => e.stopPropagation()}>
        <div className="sheet-handle" />
        <h2>Налаштування</h2>

        <label className="setting">
          <span>Швидкість курсора</span>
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
          <span>Швидкість прокручування</span>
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
          <span>Кнопка «Відтворити / пауза» надсилає</span>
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
          <small>Виберіть «Пробіл», якщо замість браузера реагує інша програма (наприклад, Spotify).</small>
        </div>

        <label className="setting row">
          <span>Вібрація під час натискання</span>
          <input type="checkbox" checked={s.haptics} onChange={(e) => updateSettings({ haptics: e.target.checked })} />
        </label>

        <UpdatePanel />

        {!isStandalone() && (
          <button type="button" className="btn wide" onClick={onInstall}>
            <InstallIcon size={20} />
            <span>Додати пульт на головний екран</span>
          </button>
        )}

        <button type="button" className="btn danger wide" onClick={onUnpair}>
          Відключити цей телефон
        </button>
        <button type="button" className="btn wide" onClick={onClose}>
          Готово
        </button>
      </div>
    </div>
  )
}
