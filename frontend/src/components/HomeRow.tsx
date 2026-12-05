import { useRemote } from '../lib/remote'
import { Btn } from './Btn'
import { FlameIcon, HomeIcon, MusicIcon } from './Icons'

type Page = 'home' | 'music' | 'ambience'

const PAGES: { page: Page; label: string; opened: string; Icon: typeof HomeIcon }[] = [
  { page: 'home', label: 'Домашній екран на комп’ютері', opened: 'Домашній екран відкрито', Icon: HomeIcon },
  { page: 'music', label: 'Музика на комп’ютері', opened: 'Музику відкрито', Icon: MusicIcon },
  { page: 'ambience', label: 'Атмосфера на комп’ютері', opened: 'Атмосферу відкрито', Icon: FlameIcon },
]

/**
 * Opens the desktop home screen («Домашній екран») and its music / ambience pages in Chrome on the PC.
 * Same icons as the desktop navigation. None is shown as "current": the phone does not know which page
 * the PC is showing.
 */
export function HomeRow() {
  const remote = useRemote()
  const open = async (page: Page, opened: string) => {
    if (await remote.command('/api/home', { page })) remote.toast(opened)
  }
  return (
    <nav className="dash-nav" aria-label="Домашній екран на комп’ютері">
      {PAGES.map(({ page, label, opened, Icon }) => (
        <Btn key={page} label={label} className="dash-btn" onPress={() => void open(page, opened)}>
          <Icon size={26} />
        </Btn>
      ))}
    </nav>
  )
}
