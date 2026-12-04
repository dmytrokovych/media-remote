import { useCallback, useEffect, useMemo, useState, useSyncExternalStore } from 'react'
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
import { getToken, setToken, takeTokenFromHash } from './lib/storage'
import { showToast, useToastMessage } from './lib/toast'
import { extractUrl } from './lib/url'

const TAB_KEY = 'mr.tab'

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
  const toast = useToastMessage()
  const lostPairing = useCallback(
    () => onUnpair('This PC no longer recognises this phone. Pair again.'),
    [onUnpair],
  )

  const connection = useMemo(() => new Connection(token, {
        onServerError: showToast,
        onVersionChange: (v) => showToast(`Media Remote updated to ${v}`),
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
        <StatusBar onSettings={() => setSettingsOpen(true)} />
        <main className="content">
          {tab === 'remote' && <RemoteTab />}
          {tab === 'touchpad' && <TouchpadTab />}
          {tab === 'web' && <WebTab initialUrl={sharedUrl} />}
        </main>
        <TabBar tab={tab} onChange={changeTab} />
        <Toast message={settingsOpen ? null : toast} />
        {settingsOpen && (
          <SettingsSheet onClose={() => setSettingsOpen(false)} onUnpair={() => onUnpair(null)} />
        )}
      </div>
    </RemoteContext.Provider>
  )
}
