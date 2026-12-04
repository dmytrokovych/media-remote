import { useState } from 'react'
import { useRemote } from '../lib/remote'
import { Btn } from './Btn'
import { KeyboardIcon } from './Icons'
import { KeyboardPanel } from './KeyboardPanel'
import { Touchpad } from './Touchpad'

export function TouchpadTab() {
  const remote = useRemote()
  const [keyboard, setKeyboard] = useState(false)
  const click = (button: 'left' | 'right') =>
    remote.realtime({ t: 'click', button }, { path: '/api/mouse/click', body: { button } })

  return (
    <div className="screen touchpad-screen">
      <Touchpad />
      {keyboard && <KeyboardPanel />}
      <div className="pad-buttons">
        <Btn label="Ліва кнопка" className="pad-btn" onPress={() => click('left')}>
          Ліва
        </Btn>
        <Btn
          label={keyboard ? 'Сховати клавіатуру' : 'Показати клавіатуру'}
          className={`pad-btn kb ${keyboard ? 'active' : ''}`}
          onPress={() => setKeyboard((k) => !k)}
        >
          <KeyboardIcon />
        </Btn>
        <Btn label="Права кнопка" className="pad-btn" onPress={() => click('right')}>
          Права
        </Btn>
      </div>
    </div>
  )
}
