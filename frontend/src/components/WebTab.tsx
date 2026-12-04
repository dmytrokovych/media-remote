import { useRef, useState, type ClipboardEvent, type FormEvent } from 'react'
import { useRemote } from '../lib/remote'
import { addRecentUrl, clearRecentUrls, getRecentUrls } from '../lib/storage'
import { displayUrl, extractUrl } from '../lib/url'
import { Btn } from './Btn'
import { ArrowRightIcon, CloseIcon, LinkIcon, PasteIcon, PlayTileIcon } from './Icons'

export function WebTab({ initialUrl }: { initialUrl: string }) {
  const remote = useRemote()
  const [value, setValue] = useState(initialUrl)
  const [recent, setRecent] = useState(getRecentUrls)
  const inputRef = useRef<HTMLInputElement>(null)

  const open = async (raw: string) => {
    const url = extractUrl(raw)
    if (!url) {
      remote.toast('Enter a valid web address')
      return
    }
    if (await remote.command('/api/open', { url })) {
      setRecent(addRecentUrl(url))
      setValue('')
      inputRef.current?.blur()
      remote.toast('Opened on the PC')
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
        remote.toast('The clipboard does not contain a link')
        return
      } catch {
        // permission denied: fall through
      }
    }
    inputRef.current?.focus()
    remote.toast('Long-press the field and tap Paste')
  }
  const onPaste = (e: ClipboardEvent<HTMLInputElement>) => {
    const url = extractUrl(e.clipboardData.getData('text'))
    if (url) {
      e.preventDefault()
      setValue(url)
    }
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
            placeholder="Paste or type a link"
            aria-label="Web address"
            value={value}
            onChange={(e) => setValue(e.target.value)}
            onPaste={onPaste}
          />
          {value && (
            <button type="button" className="url-clear" aria-label="Clear" onClick={() => setValue('')}>
              <CloseIcon size={18} />
            </button>
          )}
        </label>
        <div className="url-actions">
          <Btn label="Paste link" className="pill grow" onPress={() => void paste()}>
            <PasteIcon size={20} />
            <span>Paste</span>
          </Btn>
          <button type="submit" className="btn pill grow primary" disabled={!value.trim()}>
            <span>Open on PC</span>
            <ArrowRightIcon size={20} />
          </button>
        </div>
      </form>

      <div className="tiles">
        <Btn label="Open YouTube" className="tile youtube" onPress={() => void remote.command('/api/open/youtube')}>
          <span className="tile-mark">
            <PlayTileIcon size={26} />
          </span>
          <span className="tile-name">YouTube</span>
        </Btn>
        <Btn label="Open Netflix" className="tile netflix" onPress={() => void remote.command('/api/open/netflix')}>
          <span className="tile-mark">N</span>
          <span className="tile-name">Netflix</span>
        </Btn>
      </div>

      {recent.length > 0 && (
        <section className="recent">
          <div className="recent-head">
            <h2>Recent</h2>
            <button
              type="button"
              className="link-btn"
              onClick={() => {
                clearRecentUrls()
                setRecent([])
              }}
            >
              Clear
            </button>
          </div>
          <ul>
            {recent.map((url) => (
              <li key={url}>
                <Btn label={`Open ${url}`} className="recent-item" onPress={() => void open(url)}>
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
