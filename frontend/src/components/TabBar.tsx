import type { ComponentType } from 'react'
import { haptic } from '../lib/haptics'
import { GlobeIcon, RemoteIcon, TouchpadIcon } from './Icons'

export type Tab = 'remote' | 'touchpad' | 'web'

const TABS: { id: Tab; label: string; Icon: ComponentType<{ size?: number }> }[] = [
  { id: 'remote', label: 'Пульт', Icon: RemoteIcon },
  { id: 'touchpad', label: 'Тачпад', Icon: TouchpadIcon },
  { id: 'web', label: 'Посилання', Icon: GlobeIcon },
]

export function TabBar({ tab, onChange }: { tab: Tab; onChange: (tab: Tab) => void }) {
  return (
    <nav className="tabbar" role="tablist">
      {TABS.map(({ id, label, Icon }) => (
        <button
          key={id}
          type="button"
          role="tab"
          aria-selected={tab === id}
          className={`tab ${tab === id ? 'active' : ''}`}
          onClick={() => {
            haptic()
            onChange(id)
          }}
        >
          <Icon size={22} />
          <span>{label}</span>
        </button>
      ))}
    </nav>
  )
}
