import type { ReactNode, SVGProps } from 'react'

type IconProps = SVGProps<SVGSVGElement> & { size?: number }

function Icon({ size = 24, children, ...rest }: IconProps & { children: ReactNode }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={2}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      {...rest}
    >
      {children}
    </svg>
  )
}

const make = (children: ReactNode) => (props: IconProps) => <Icon {...props}>{children}</Icon>

export const PlayPauseIcon = make(
  <>
    <path d="M3.5 5.5v13l9-6.5z" fill="currentColor" stroke="none" />
    <path d="M16 6v12M20.5 6v12" strokeWidth={2.6} />
  </>,
)
export const RewindIcon = make(
  <>
    <path d="M11 6.5 4 12l7 5.5z" fill="currentColor" />
    <path d="M20 6.5 13 12l7 5.5z" fill="currentColor" />
  </>,
)
export const ForwardIcon = make(
  <>
    <path d="M4 6.5 11 12l-7 5.5z" fill="currentColor" />
    <path d="M13 6.5 20 12l-7 5.5z" fill="currentColor" />
  </>,
)
export const PrevIcon = make(
  <>
    <path d="M18 6.5 9.5 12l8.5 5.5z" fill="currentColor" />
    <path d="M6 6v12" />
  </>,
)
export const NextIcon = make(
  <>
    <path d="M6 6.5 14.5 12 6 17.5z" fill="currentColor" />
    <path d="M18 6v12" />
  </>,
)
export const FullscreenIcon = make(<path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5" />)
export const VolumeIcon = make(
  <>
    <path d="M4 9.5h3.5L12 5.5v13l-4.5-4H4z" fill="currentColor" />
    <path d="M15.5 9a4 4 0 0 1 0 6M18 6.5a7.5 7.5 0 0 1 0 11" />
  </>,
)
export const MuteIcon = make(
  <>
    <path d="M4 9.5h3.5L12 5.5v13l-4.5-4H4z" fill="currentColor" />
    <path d="m16 9.5 5 5M21 9.5l-5 5" />
  </>,
)
export const BackIcon = make(<path d="M15 5l-7 7 7 7" />)
export const ForwardNavIcon = make(<path d="M9 5l7 7-7 7" />)
export const ReloadIcon = make(
  <>
    <path d="M19.5 12a7.5 7.5 0 1 1-2.2-5.3" />
    <path d="M19.5 4.5v4h-4" />
  </>,
)
export const CloseIcon = make(<path d="M6 6l12 12M18 6 6 18" />)
export const RemoteIcon = make(
  <>
    <rect x="7" y="2.5" width="10" height="19" rx="5" />
    <circle cx="12" cy="8.5" r="2" />
    <path d="M12 14.5v.01M12 17.5v.01" />
  </>,
)
export const TouchpadIcon = make(
  <>
    <rect x="3" y="4" width="18" height="16" rx="3" />
    <path d="M3 15h18M12 15v5" />
  </>,
)
export const GlobeIcon = make(
  <>
    <circle cx="12" cy="12" r="9" />
    <path d="M3 12h18M12 3c2.5 2.6 3.7 5.6 3.7 9s-1.2 6.4-3.7 9c-2.5-2.6-3.7-5.6-3.7-9S9.5 5.6 12 3z" />
  </>,
)
export const SettingsIcon = make(
  <>
    <path d="M4 7h10M18 7h2M4 17h4M12 17h8" />
    <circle cx="16" cy="7" r="2" />
    <circle cx="10" cy="17" r="2" />
  </>,
)
export const KeyboardIcon = make(
  <>
    <rect x="2.5" y="6" width="19" height="12" rx="2.5" />
    <path d="M6.5 10h.01M10 10h.01M14 10h.01M17.5 10h.01M8 14h8" />
  </>,
)
export const PasteIcon = make(
  <>
    <rect x="6" y="4.5" width="12" height="16" rx="2" />
    <path d="M9 4.5V3.5h6v1M9.5 11h5M9.5 15h5" />
  </>,
)
export const ArrowRightIcon = make(<path d="M5 12h14M13 6l6 6-6 6" />)
export const EnterIcon = make(<path d="M19 6v5a3 3 0 0 1-3 3H6M10 10l-4 4 4 4" />)
export const BackspaceIcon = make(
  <>
    <path d="M8.5 5H20a1.5 1.5 0 0 1 1.5 1.5v11A1.5 1.5 0 0 1 20 19H8.5L2.5 12z" />
    <path d="m11.5 9.5 5 5M16.5 9.5l-5 5" />
  </>,
)
export const ArrowIcon = make(<path d="M12 19V5M6 11l6-6 6 6" />)
export const LinkIcon = make(
  <>
    <path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1" />
    <path d="M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1" />
  </>,
)
export const HomeIcon = make(<path d="M3.5 10.6 12 3.8l8.5 6.8V20a1 1 0 0 1-1 1h-5v-6.2h-5V21h-5a1 1 0 0 1-1-1z" />)
export const MusicIcon = make(
  <>
    <path d="M9 18.2V5.6l11-2.1v12.3" />
    <circle cx="6.4" cy="18.2" r="2.6" />
    <circle cx="17.4" cy="15.8" r="2.6" />
  </>,
)
export const FlameIcon = make(
  <>
    <path d="M12 21.5c-4.1 0-7-2.8-7-6.6 0-3.1 1.9-5.1 3.6-6.9.6 1.8 1.6 2.9 2.7 3.4-.4-3.6 1.1-6.6 3.7-8.9.4 2.7 1.8 4.4 3.1 5.9 1.4 1.6 2.9 3.3 2.9 6.2 0 4.1-3 6.9-9 6.9z" />
    <path d="M12 21.5c-1.9 0-3.2-1.3-3.2-3.1 0-1.7 1.1-2.8 2.2-3.8.2 1 .8 1.6 1.4 1.9.1-1.5.7-2.6 1.7-3.4.4 1.5 2.1 2.6 2.1 4.8 0 2.1-1.6 3.6-4.2 3.6z" />
  </>,
)
export const InstallIcon = make(
  <>
    <rect x="6" y="2.5" width="12" height="19" rx="2.5" />
    <path d="M12 7v7M9 11.5l3 3 3-3M10.5 18.5h3" />
  </>,
)
export const DotsIcon = make(
  <>
    <circle cx="12" cy="5" r="1.4" fill="currentColor" />
    <circle cx="12" cy="12" r="1.4" fill="currentColor" />
    <circle cx="12" cy="19" r="1.4" fill="currentColor" />
  </>,
)
export const ShareIcon = make(<path d="M12 3v12M8 7l4-4 4 4M6 11H5a1 1 0 0 0-1 1v8a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-8a1 1 0 0 0-1-1h-1" />)
/** Browser tab with an arrow: switch to the previous / next tab (Ctrl+Shift+Tab / Ctrl+Tab). */
export const TabPrevIcon = make(
  <>
    <path d="M3 18.5V8a1.5 1.5 0 0 1 1.5-1.5H9L10.6 4h8.9A1.5 1.5 0 0 1 21 5.5v13a1.5 1.5 0 0 1-1.5 1.5h-15A1.5 1.5 0 0 1 3 18.5z" />
    <path d="M13.5 10 10.5 13l3 3" />
  </>,
)
export const TabNextIcon = make(
  <>
    <path d="M3 18.5V8a1.5 1.5 0 0 1 1.5-1.5H9L10.6 4h8.9A1.5 1.5 0 0 1 21 5.5v13a1.5 1.5 0 0 1-1.5 1.5h-15A1.5 1.5 0 0 1 3 18.5z" />
    <path d="M10.5 10l3 3-3 3" />
  </>,
)
/** Browser tab with a cross: close the active tab (Ctrl+W). */
export const TabCloseIcon = make(
  <>
    <path d="M3 18.5V8a1.5 1.5 0 0 1 1.5-1.5H9L10.6 4h8.9A1.5 1.5 0 0 1 21 5.5v13a1.5 1.5 0 0 1-1.5 1.5h-15A1.5 1.5 0 0 1 3 18.5z" />
    <path d="M9.8 10.3l4.4 4.4M14.2 10.3l-4.4 4.4" />
  </>,
)
