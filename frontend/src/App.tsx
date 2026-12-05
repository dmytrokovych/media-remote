import { useCallback, useEffect, useMemo, useState, useSyncExternalStore } from 'react'
import { InstallSheet } from './components/InstallSheet'
import { PairScreen } from './components/PairScreen'
import { RemoteTab } from './components/RemoteTab'
import { SettingsSheet } from './components/SettingsSheet'
import { StatusBar } from './components/StatusBar'
import { TabBar, type Tab } from './components/TabBar'
import { Toast } from './components/Toast'
import { TouchpadTab } from './components/TouchpadTab'
import { WebTab } from './components/WebTab'
import { Connection } from './lib/connection'
import { createRemote, RemoteContext } from './lib/remote'
import { shouldOfferInstall } from './lib/install'
import { getToken, setToken, takeTokenFromHash } from './lib/storage'
import { showToast, useToastMessage } from './lib/toast'
import { extractUrl } from './lib/url'

const TAB_KEY = 'mr.tab'
const UPDATED_KEY = 'mr.updated'

/** After the PC was updated, reload once to get the new interface; the pairing is kept in localStorage. */
function reloadForNewVersion(version: string) {
  try {
    sessionStorage.setItem(UPDATED_KEY, version)
  } catch {
    // ignore
  }
  location.reload()
}

function takeUpdatedVersion(): string | null {
  try {
    const v = sessionStorage.getItem(UPDATED_KEY)
    sessionStorage.removeItem(UPDATED_KEY)
    return v
  } catch {
    return null
  }
}

/** Optional hand-over from share/automation apps: /?url=… or /?text=… */
function takeSharedUrl(): string {
  const params = new URLSearchParams(location.search)
  const raw = params.get('url') ?? params.get('text')
  if (raw === null) return ''
  history.replaceState(null, '', location.pathname + location.hash)
  return extractUrl(raw) ?? ''
}

export default function App() {
  const [token, setTokenState] = useState<string | null>(() => {
    const fromQr = takeTokenFromHash()
    if (fromQr) setToken(fromQr)
    return fromQr ?? getToken()
  })
  const [notice, setNotice] = useState<string | null>(null)

  const paired = useCallback((t: string) => {
    setToken(t)
    setNotice(null)
    setTokenState(t)
  }, [])
  const unpair = useCallback((message: string | null) => {
    setToken(null)
    setNotice(message)
    setTokenState(null)
  }, [])

  if (!token) return <PairScreen onPaired={paired} notice={notice} />
  return <Main key={token} token={token} onUnpair={unpair} />
}

function Main({ token, onUnpair }: { token: string; onUnpair: (message: string | null) => void }) {
  const [sharedUrl] = useState(takeSharedUrl)
  const [tab, setTab] = useState<Tab>(() => (sharedUrl ? 'web' : ((localStorage.getItem(TAB_KEY) as Tab) ?? 'remote')))
  const [settingsOpen, setSettingsOpen] = useState(false)
  const [installOpen, setInstallOpen] = useState(shouldOfferInstall)
  const toast = useToastMessage()
  const lostPairing = useCallback(
    () => onUnpair('Комп’ютер більше не розпізнає цей телефон. Підключіться знову.'),
    [onUnpair],
  )

  const connection = useMemo(() => new Connection(token, {
        onServerError: showToast,
        onVersionChange: reloadForNewVersion,
      }), [token])
  const remote = useMemo(() => createRemote(connection, token, showToast, lostPairing), [connection, token, lostPairing])
  const snap = useSyncExternalStore(connection.subscribe, connection.getSnapshot)

  useEffect(() => {
    connection.start()
    return () => connection.stop()
  }, [connection])
  useEffect(() => {
    if (snap.status === 'unauthorized') lostPairing()
  }, [snap.status, lostPairing])
  useEffect(() => {
    const updated = takeUpdatedVersion()
    if (updated) showToast(`Пульт оновлено до версії ${updated}`)
  }, [])
  const closeSettings = useCallback(() => setSettingsOpen(false), [])

  const changeTab = (next: Tab) => {
    setTab(next)
    try {
      localStorage.setItem(TAB_KEY, next)
    } catch {
      // ignore
    }
  }

  return (
    <RemoteContext.Provider value={remote}>
      <div className={`app status-${snap.status}`}>
        {/* While a sheet is open the remote behind it cannot be touched or focused. */}
        <div className="app-layer" inert={settingsOpen || installOpen}>
          <StatusBar onSettings={() => setSettingsOpen(true)} />
          <main className="content">
            {tab === 'remote' && <RemoteTab />}
            {tab === 'touchpad' && <TouchpadTab />}
            {tab === 'web' && <WebTab initialUrl={sharedUrl} />}
          </main>
          <TabBar tab={tab} onChange={changeTab} />
        </div>
        <Toast message={settingsOpen || installOpen ? null : toast} />
        {settingsOpen && (
          <SettingsSheet
            onClose={closeSettings}
            onUnpair={() => onUnpair(null)}
            onInstall={() => {
              setSettingsOpen(false)
              setInstallOpen(true)
            }}
          />
        )}
        {installOpen && (
          <InstallSheet
            onClose={() => setInstallOpen(false)}
            onInstalled={() => {
              setInstallOpen(false)
              showToast('Пульт встановлено')
            }}
          />
        )}
      </div>
    </RemoteContext.Provider>
  )
}
