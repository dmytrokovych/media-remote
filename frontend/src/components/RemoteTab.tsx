import { getSettings } from '../lib/settings'
import { useRemote } from '../lib/remote'
import { Btn } from './Btn'
import { HomeRow } from './HomeRow'
import {
  BackIcon,
  CloseIcon,
  ForwardIcon,
  ForwardNavIcon,
  FullscreenIcon,
  NextIcon,
  PlayPauseIcon,
  PrevIcon,
  ReloadIcon,
  RewindIcon,
} from './Icons'
import { VolumeControl } from './VolumeControl'

export function RemoteTab() {
  const remote = useRemote()
  const media = (action: string) =>
    void remote.command(`/api/media/${action}`, action === 'play_pause' ? { mode: getSettings().playMode } : undefined)
  const browser = (action: string) => void remote.command(`/api/browser/${action}`)

  return (
    <div className="screen remote">
      <HomeRow />

      <div className="segmented" aria-label="Браузер">
        <Btn label="Назад" onPress={() => browser('back')}>
          <BackIcon />
        </Btn>
        <Btn label="Вперед" onPress={() => browser('forward')}>
          <ForwardNavIcon />
        </Btn>
        <Btn label="Оновити сторінку" onPress={() => browser('refresh')}>
          <ReloadIcon />
        </Btn>
        <Btn label="Закрити вкладку" onPress={() => browser('close_tab')}>
          <CloseIcon />
        </Btn>
      </div>

      <div className="spacer" />

      <div className="transport">
        <Btn label="Перемотати назад" className="round seek" repeat onPress={() => media('seek_backward')}>
          <RewindIcon size={30} />
        </Btn>
        <Btn label="Відтворити / пауза" className="round play" onPress={() => media('play_pause')}>
          <PlayPauseIcon size={44} />
        </Btn>
        <Btn label="Перемотати вперед" className="round seek" repeat onPress={() => media('seek_forward')}>
          <ForwardIcon size={30} />
        </Btn>
      </div>

      <div className="secondary-row">
        <Btn label="Попереднє" className="pill" onPress={() => media('previous')}>
          <PrevIcon size={20} />
        </Btn>
        <Btn label="На весь екран" className="pill grow" onPress={() => media('fullscreen')}>
          <FullscreenIcon size={20} />
          <span>На весь екран</span>
        </Btn>
        <Btn label="Наступне" className="pill" onPress={() => media('next')}>
          <NextIcon size={20} />
        </Btn>
      </div>

      <VolumeControl />
    </div>
  )
}
