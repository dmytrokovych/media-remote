import { getSettings } from '../lib/settings'
import { useRemote } from '../lib/remote'
import { Btn } from './Btn'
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
      <div className="segmented" aria-label="Browser">
        <Btn label="Back" onPress={() => browser('back')}>
          <BackIcon />
        </Btn>
        <Btn label="Forward" onPress={() => browser('forward')}>
          <ForwardNavIcon />
        </Btn>
        <Btn label="Reload" onPress={() => browser('refresh')}>
          <ReloadIcon />
        </Btn>
        <Btn label="Close tab" onPress={() => browser('close_tab')}>
          <CloseIcon />
        </Btn>
      </div>

      <div className="spacer" />

      <div className="transport">
        <Btn label="Seek backward" className="round seek" repeat onPress={() => media('seek_backward')}>
          <RewindIcon size={30} />
        </Btn>
        <Btn label="Play / Pause" className="round play" onPress={() => media('play_pause')}>
          <PlayPauseIcon size={44} />
        </Btn>
        <Btn label="Seek forward" className="round seek" repeat onPress={() => media('seek_forward')}>
          <ForwardIcon size={30} />
        </Btn>
      </div>

      <div className="secondary-row">
        <Btn label="Previous track" className="pill" onPress={() => media('previous')}>
          <PrevIcon size={20} />
        </Btn>
        <Btn label="Fullscreen" className="pill grow" onPress={() => media('fullscreen')}>
          <FullscreenIcon size={20} />
          <span>Fullscreen</span>
        </Btn>
        <Btn label="Next track" className="pill" onPress={() => media('next')}>
          <NextIcon size={20} />
        </Btn>
      </div>

      <VolumeControl />
    </div>
  )
}
