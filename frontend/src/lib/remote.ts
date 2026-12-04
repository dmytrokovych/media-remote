import { createContext, useContext, useSyncExternalStore } from 'react'
import { ApiError, apiFetch } from './api'
import type { ClientMessage, Connection, Snapshot } from './connection'

export interface Remote {
  connection: Connection
  /** Discrete command over REST. Resolves to false (and shows a toast) on failure. */
  command: (path: string, body?: unknown) => Promise<boolean>
  /** Real-time message over WebSocket, with an optional REST fallback when disconnected. */
  realtime: (msg: ClientMessage, fallback?: { path: string; body?: unknown }) => void
  toast: (message: string) => void
}

export function createRemote(
  connection: Connection,
  token: string,
  toast: (message: string) => void,
  onUnauthorized: () => void,
): Remote {
  const command = async (path: string, body?: unknown) => {
    try {
      await apiFetch(path, { token, body })
      return true
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) onUnauthorized()
      else toast(err instanceof Error ? err.message : 'Не вдалося виконати команду')
      return false
    }
  }
  const realtime: Remote['realtime'] = (msg, fallback) => {
    if (!connection.send(msg) && fallback) void command(fallback.path, fallback.body)
  }
  return { connection, command, realtime, toast }
}

export const RemoteContext = createContext<Remote | null>(null)

export function useRemote(): Remote {
  const remote = useContext(RemoteContext)
  if (!remote) throw new Error('RemoteContext missing')
  return remote
}

export function useSnapshot(): Snapshot {
  const { connection } = useRemote()
  return useSyncExternalStore(connection.subscribe, connection.getSnapshot)
}
