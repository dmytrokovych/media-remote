import { getSettings } from '../lib/settings'
import { useRemote } from '../lib/remote'
import { Btn } from './Btn'
import { HomeRow } from './HomeRow'
import {
  BackIcon,
  ForwardIcon,
  ForwardNavIcon,
  FullscreenIcon,
  NextIcon,
  PlayPauseIcon,
  PrevIcon,
  ReloadIcon,
  RewindIcon,
  TabCloseIcon,
  TabNextIcon,
  TabPrevIcon,
} from './Icons'
import { VolumeControl } from './VolumeControl'

export function RemoteTab() {
  const remote = useRemote()
  const media = (action: string) =>
    void remote.command(`/api/media/${action}`, action === 'play_pause' ? { mode: getSettings().playMode } : undefined)
  const browser = (action: string) => void remote.command(`/api/browser/${action}`)

  return (
    <div className="screen remote">
      <div className="remote-top">
        <HomeRow />

        <div className="browser-row">
          <div className="segmented" role="group" aria-label="Сторінка в браузері">
            <Btn label="Назад" onPress={() => browser('back')}>
              <BackIcon />
            </Btn>
            <Btn label="Вперед" onPress={() => browser('forward')}>
              <ForwardNavIcon />
            </Btn>
            <Btn label="Оновити сторінку" onPress={() => browser('refresh')}>
              <ReloadIcon />
            </Btn>
          </div>
          <div className="segmented tabs" role="group" aria-label="Вкладки браузера">
            <Btn label="Попередня вкладка (Ctrl+Shift+Tab)" onPress={() => browser('prev_tab')}>
              <TabPrevIcon />
            </Btn>
            <Btn label="Наступна вкладка (Ctrl+Tab)" onPress={() => browser('next_tab')}>
              <TabNextIcon />
            </Btn>
            <Btn label="Закрити вкладку" onPress={() => browser('close_tab')}>
              <TabCloseIcon />
            </Btn>
          </div>
        </div>
      </div>

      <div className="transport" role="group" aria-label="Відтворення">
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

      <div className="remote-bottom">
        <div className="secondary-row">
          <Btn label="Попереднє відео" className="pill" onPress={() => media('previous')}>
            <PrevIcon size={22} />
          </Btn>
          <Btn label="На весь екран" className="pill" onPress={() => media('fullscreen')}>
            <FullscreenIcon size={22} />
          </Btn>
          <Btn label="Наступне відео" className="pill" onPress={() => media('next')}>
            <NextIcon size={22} />
          </Btn>
        </div>

        <VolumeControl />
      </div>
    </div>
  )
}
