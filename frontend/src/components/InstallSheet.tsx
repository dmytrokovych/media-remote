import { useState } from 'react'
import { detectPlatform, markOnboarding, promptInstall, useCanPromptInstall } from '../lib/install'
import { DotsIcon, InstallIcon, ShareIcon } from './Icons'

/**
 * Offered once after pairing (and from Settings). Uses the browser's real installation when it offers one;
 * otherwise explains how to add the remote to the home screen with the browser menu.
 */
export function InstallSheet({ onClose, onInstalled }: { onClose: () => void; onInstalled: () => void }) {
  const canPrompt = useCanPromptInstall()
  const [step, setStep] = useState<'offer' | 'manual'>('offer')
  const platform = detectPlatform()

  const install = async () => {
    const outcome = await promptInstall()
    if (outcome === 'accepted') onInstalled()
    else if (outcome === 'unavailable') setStep('manual')
  }
  const later = () => {
    markOnboarding('dismissed')
    onClose()
  }
  const done = () => {
    markOnboarding('shortcut')
    onClose()
  }

  return (
    <div className="sheet-backdrop" onClick={later}>
      <div className="sheet install-sheet" role="dialog" aria-label="Встановлення пульта" onClick={(e) => e.stopPropagation()}>
        <div className="sheet-handle" />
        <div className="install-hero">
          <img src="/icon-192.png" alt="" width={72} height={72} />
          <h2>Пульт на головному екрані</h2>
        </div>

        {step === 'offer' ? (
          <>
            <p className="install-text">
              Додайте пульт на головний екран телефона, щоб відкривати його одним дотиком. Телефон залишиться
              підключеним до комп’ютера.
            </p>
            <button type="button" className="btn primary wide" onClick={() => void install()}>
              <InstallIcon size={20} />
              <span>Встановити застосунок</span>
            </button>
            <button type="button" className="btn wide" onClick={later}>
              Продовжити в браузері
            </button>
          </>
        ) : (
          <>
            {platform === 'ios' ? (
              <ol className="install-steps">
                <li>
                  Натисніть <ShareIcon size={18} className="inline-icon" /> <b>Поділитися</b> на панелі Safari.
                </li>
                <li>
                  Виберіть <b>На початковий екран</b>.
                </li>
                <li>
                  Натисніть <b>Додати</b>.
                </li>
              </ol>
            ) : (
              <ol className="install-steps">
                <li>
                  Натисніть меню <DotsIcon size={18} className="inline-icon" /> у правому верхньому куті{' '}
                  {platform === 'android' ? 'Chrome' : 'браузера'}.
                </li>
                <li>
                  Виберіть <b>Додати на головний екран</b>.
                </li>
                <li>
                  Підтвердіть: <b>Додати</b>.
                </li>
              </ol>
            )}
            <p className="install-note">
              Пульт працює через домашню мережу без HTTPS, тому браузер додає його як ярлик на головний екран, а не
              як окремий застосунок.
              {platform === 'ios' && ' Якщо після відкриття з головного екрана пульт попросить підключитися, відскануйте QR-код ще раз.'}
            </p>
            <button type="button" className="btn primary wide" onClick={done}>
              Готово
            </button>
            {canPrompt && (
              <button type="button" className="btn wide" onClick={() => void install()}>
                Встановити застосунок
              </button>
            )}
            <button type="button" className="btn wide" onClick={later}>
              Продовжити в браузері
            </button>
          </>
        )}
      </div>
    </div>
  )
}
