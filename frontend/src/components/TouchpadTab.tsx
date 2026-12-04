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
        <Btn label="Left click" className="pad-btn" onPress={() => click('left')}>
          Left
        </Btn>
        <Btn
          label={keyboard ? 'Hide keyboard' : 'Show keyboard'}
          className={`pad-btn kb ${keyboard ? 'active' : ''}`}
          onPress={() => setKeyboard((k) => !k)}
        >
          <KeyboardIcon />
        </Btn>
        <Btn label="Right click" className="pad-btn" onPress={() => click('right')}>
          Right
        </Btn>
      </div>
    </div>
  )
}
