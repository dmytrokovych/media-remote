import { useRef, useState, type ClipboardEvent, type FormEvent } from 'react'
import { useRemote } from '../lib/remote'
import { SERVICES } from '../lib/services'
import { addRecentUrl, clearRecentUrls, getRecentUrls } from '../lib/storage'
import { displayUrl, extractUrl } from '../lib/url'
import { Btn } from './Btn'
import { ArrowRightIcon, CloseIcon, LinkIcon, PasteIcon } from './Icons'

export function WebTab({ initialUrl }: { initialUrl: string }) {
  const remote = useRemote()
  const [value, setValue] = useState(initialUrl)
  const [recent, setRecent] = useState(getRecentUrls)
  const inputRef = useRef<HTMLInputElement>(null)

  const open = async (raw: string) => {
    const url = extractUrl(raw)
    if (!url) {
      remote.toast('Введіть правильну адресу сайту')
      return
    }
    if (await remote.command('/api/open', { url })) {
      setRecent(addRecentUrl(url))
      setValue('')
      inputRef.current?.blur()
      remote.toast('Відкрито на комп’ютері')
    }
  }
  const submit = (e: FormEvent) => {
    e.preventDefault()
    void open(value)
  }

  const paste = async () => {
    // The async Clipboard API only exists on secure (https/localhost) pages; on plain http
    // over Wi-Fi we focus the field so the keyboard's clipboard suggestion / long-press paste is one tap away.
    if (window.isSecureContext && navigator.clipboard?.readText) {
      try {
        const text = await navigator.clipboard.readText()
        const url = extractUrl(text)
        if (url) {
          setValue(url)
          return
        }
        remote.toast('У буфері обміну немає посилання')
        return
      } catch {
        // permission denied: fall through
      }
    }
    inputRef.current?.focus()
    remote.toast('Утримуйте поле і виберіть «Вставити»')
  }
  const onPaste = (e: ClipboardEvent<HTMLInputElement>) => {
    const url = extractUrl(e.clipboardData.getData('text'))
    if (url) {
      e.preventDefault()
      setValue(url)
    }
  }
  const openService = async (id: string, name: string) => {
    if (await remote.command(`/api/open/${id}`)) remote.toast(`${name} відкрито на комп’ютері`)
  }

  return (
    <div className="screen web">
      <form className="url-form" onSubmit={submit} noValidate>
        <label className="url-field">
          <LinkIcon size={20} />
          <input
            ref={inputRef}
            type="url"
            inputMode="url"
            enterKeyHint="go"
            autoComplete="off"
            autoCapitalize="off"
            autoCorrect="off"
            spellCheck={false}
            placeholder="Введіть посилання"
            aria-label="Адреса сайту"
            value={value}
            onChange={(e) => setValue(e.target.value)}
            onPaste={onPaste}
          />
          {value && (
            <button type="button" className="url-clear" aria-label="Очистити" title="Очистити" onClick={() => setValue('')}>
              <CloseIcon size={18} />
            </button>
          )}
        </label>
        <div className="url-actions">
          <Btn label="Вставити посилання" className="pill paste-btn" onPress={() => void paste()}>
            <PasteIcon size={20} />
            <span className="paste-text">Вставити</span>
          </Btn>
          <button type="submit" className="btn pill primary submit-btn" disabled={!value.trim()} title="Відкрити на ПК">
            <span>Відкрити на ПК</span>
            <ArrowRightIcon size={20} />
          </button>
        </div>
      </form>

      <div className="services-grid" role="group" aria-label="Сервіси">
        {SERVICES.map((s) => (
          <Btn
            key={s.id}
            label={`Відкрити ${s.name} на комп’ютері`}
            className={`service-tile ${s.id}`}
            onPress={() => void openService(s.id, s.name)}
          >
            <span className="service-logo">
              <img src={s.logo} alt="" draggable={false} />
              {s.badge && <span className="service-badge">{s.badge}</span>}
            </span>
          </Btn>
        ))}
      </div>

      {recent.length > 0 && (
        <section className="recent">
          <div className="recent-head">
            <h2>Нещодавні</h2>
            <button
              type="button"
              className="link-btn"
              onClick={() => {
                clearRecentUrls()
                setRecent([])
              }}
            >
              Очистити
            </button>
          </div>
          <ul>
            {recent.map((url) => (
              <li key={url}>
                <Btn label={`Відкрити ${url}`} className="recent-item" onPress={() => void open(url)}>
                  <span className="recent-url">{displayUrl(url)}</span>
                  <ArrowRightIcon size={18} />
                </Btn>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  )
}
