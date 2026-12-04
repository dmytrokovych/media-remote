import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from 'react'
import { useRemote } from '../lib/remote'
import { diffText } from '../lib/textDiff'
import { Btn } from './Btn'
import { ArrowIcon, BackspaceIcon, EnterIcon } from './Icons'

const MAX_TEXT = 1000
const MAX_REPEAT = 50

export function KeyboardPanel() {
  const remote = useRemote()
  const [value, setValue] = useState('')
  const previous = useRef('')
  const inputRef = useRef<HTMLInputElement>(null)
  useEffect(() => inputRef.current?.focus(), [])

  const key = (name: string, repeat = 1) => {
    for (let left = repeat; left > 0; left -= MAX_REPEAT) {
      const n = Math.min(left, MAX_REPEAT)
      remote.realtime({ t: 'key', key: name, repeat: n }, { path: '/api/keyboard/key', body: { key: name, repeat: n } })
    }
  }
  const text = (s: string) => {
    for (let i = 0; i < s.length; i += MAX_TEXT) {
      const chunk = s.slice(i, i + MAX_TEXT)
      remote.realtime({ t: 'text', text: chunk }, { path: '/api/keyboard/text', body: { text: chunk } })
    }
  }

  const onChange = (next: string) => {
    const edit = diffText(previous.current, next)
    previous.current = next
    setValue(next)
    if (edit.backspaces) key('backspace', edit.backspaces)
    if (edit.insert) text(edit.insert)
  }
  const onKeyDown = (e: KeyboardEvent<HTMLInputElement>) => {
    // An empty field produces no input event, so forward Backspace explicitly.
    if (e.key === 'Backspace' && previous.current === '') key('backspace')
  }
  const reset = () => {
    previous.current = ''
    setValue('')
  }
  const submit = (e: FormEvent) => {
    e.preventDefault()
    key('enter')
    reset()
  }

  return (
    <div className="keyboard-panel">
      <form onSubmit={submit} className="type-form">
        <input
          ref={inputRef}
          className="type-input"
          value={value}
          placeholder="Друкуйте тут: текст з’явиться на ПК"
          autoComplete="off"
          autoCorrect="off"
          autoCapitalize="off"
          spellCheck={false}
          enterKeyHint="send"
          aria-label="Введення тексту на комп’ютері"
          onChange={(e) => onChange(e.target.value)}
          onKeyDown={onKeyDown}
        />
        {value && (
          <button type="button" className="type-clear" onClick={reset} aria-label="Очистити поле (на ПК нічого не видаляється)">
            Очистити
          </button>
        )}
      </form>
      <div className="keys">
        <Btn label="Escape" className="key" onPress={() => key('escape')}>
          Esc
        </Btn>
        <Btn label="Tab" className="key" onPress={() => key('tab')}>
          Tab
        </Btn>
        <Btn label="Ліворуч" className="key" repeat onPress={() => key('left')}>
          <ArrowIcon size={18} style={{ transform: 'rotate(-90deg)' }} />
        </Btn>
        <Btn label="Вгору" className="key" repeat onPress={() => key('up')}>
          <ArrowIcon size={18} />
        </Btn>
        <Btn label="Вниз" className="key" repeat onPress={() => key('down')}>
          <ArrowIcon size={18} style={{ transform: 'rotate(180deg)' }} />
        </Btn>
        <Btn label="Праворуч" className="key" repeat onPress={() => key('right')}>
          <ArrowIcon size={18} style={{ transform: 'rotate(90deg)' }} />
        </Btn>
        <Btn label="Видалити" className="key" repeat onPress={() => key('backspace')}>
          <BackspaceIcon size={18} />
        </Btn>
        <Btn label="Enter" className="key accent" onPress={() => key('enter')}>
          <EnterIcon size={18} />
        </Btn>
      </div>
    </div>
  )
}
