import { useRemote } from '../lib/remote'
import { Btn } from './Btn'
import { FlameIcon, HomeIcon, MusicIcon } from './Icons'

type Page = 'home' | 'music' | 'ambience'

const OPENED: Record<Page, string> = {
  home: 'Домашній екран відкрито',
  music: 'Музику відкрито',
  ambience: 'Атмосферу відкрито',
}

/** Opens the desktop home screen («Домашній екран») and its music / ambience pages in Chrome on the PC. */
export function HomeRow() {
  const remote = useRemote()
  const open = async (page: Page) => {
    if (await remote.command('/api/home', { page })) remote.toast(OPENED[page])
  }
  return (
    <div className="home-row">
      <Btn label="На домашній екран" className="home-btn grow" onPress={() => void open('home')}>
        <HomeIcon size={22} />
        <span>На домашній екран</span>
      </Btn>
      <Btn label="Музика" className="square shortcut" onPress={() => void open('music')}>
        <MusicIcon size={22} />
      </Btn>
      <Btn label="Атмосфера" className="square shortcut" onPress={() => void open('ambience')}>
        <FlameIcon size={22} />
      </Btn>
    </div>
  )
}
