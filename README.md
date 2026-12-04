# Media Remote

Control a Windows media PC (Netflix, YouTube and other browser content on an HDMI display) from your
Android phone's browser over local Wi‑Fi. No app to install on the phone, no cloud, no accounts.

- **Remote**: play/pause, seek, previous/next, fullscreen, system volume slider (synced with the PC), mute,
  browser back/forward/reload/close tab
- **Touchpad**: move, tap to click, two‑finger scroll / right‑click, hold to drag, right‑edge scroll strip,
  live keyboard with Esc/Tab/arrows/Backspace/Enter
- **Web**: open any http(s) link in the PC's default browser, paste from the phone, YouTube/Netflix shortcuts,
  recent links
- Automatic reconnection with a clear connection status

## Install (Windows 10/11)

**Download the latest version:** <https://github.com/dmytrokovych/media-remote/releases/latest/download/MediaRemote-windows.zip>
(permanent link, no GitHub account needed). After this first install, updates are installed from the phone.

1. Unzip it somewhere permanent and writable, e.g. `Documents\MediaRemote`. To upgrade an older manual install,
   unzip over the same folder.
2. Double‑click **`install.bat`**. It finds Python 3.11+ (or installs Python 3.12 for your user with `winget`),
   creates `.venv`, installs dependencies and optionally enables start with Windows. No admin rights needed.
3. Double‑click **`start.bat`**. A page with a **QR code** and a **PIN** opens in your browser.
4. On first start Windows Firewall asks about Python: allow it on **Private networks** only.
   Your Wi‑Fi must be set to the *Private* network profile (Settings → Network → Wi‑Fi → your network).

## Connect the phone

Connect the phone to the same Wi‑Fi and scan the QR code with the camera. It opens the remote and pairs
automatically. Or open the address shown (e.g. `http://192.168.1.20:8765`) and type the PIN.
In Chrome, use **⋮ → Add to Home screen** for an app‑like icon.

To show the QR code again, open `http://localhost:8765/setup` on the PC or run `start.bat` again.

## Commands

| Action | How |
| --- | --- |
| Start with console | `start.bat` |
| Start without window | `start-background.bat` (log: `%APPDATA%\MediaRemote\media-remote.log`) |
| Stop | `stop.bat` |
| Start with Windows on/off | `start.bat --enable-autostart` / `start.bat --disable-autostart` |
| Unpair all phones | `start.bat --reset-token` |
| Other port | `start.bat --port 9000` |

Settings live in `%APPDATA%\MediaRemote\config.json` (`port`, `allowed_networks`, access `token`).

## Updates

Media Remote checks this repository's latest **stable** GitHub Release at startup and every 6 hours.
**Settings** on the phone shows the installed and available versions with release notes. **Check now**
checks manually. **Update & restart** asks for confirmation, then:

1. The PC downloads the package (an interrupted download resumes on the next attempt) and verifies its size
   and SHA-256 against GitHub's asset digest and the release's `SHA256SUMS.txt`.
2. The package is unpacked to `.update\staging` with path-traversal, link and size checks.
3. Media Remote stops, and a helper moves the old files to `.update\backup`, moves the new ones in, runs
   `pip install` only if `requirements.txt` changed, starts the new version and checks that it reports the new
   version number.
4. If any step fails, the backup is restored and the previous version restarts. The phone shows the outcome.

Settings, pairing and autostart live outside the program folder (`%APPDATA%\MediaRemote`, registry) and are
kept. After an update Media Remote runs in the background (no console window). Updates are offered only to
installs made with `install.bat`, not to git checkouts. `.update\update.log` records what happened.

Trust: release data comes only from `api.github.com/repos/dmytrokovych/media-remote` over HTTPS. The package
must be the release's own asset at its canonical `github.com/dmytrokovych/media-remote/releases/download/` URL.
The phone can only ask to check, or to install the exact version it was shown; it cannot pass URLs or files.
Anyone with write access to the repository can publish releases, so protect that GitHub account (2FA).

## Security

- **Pairing**: every request needs a 192‑bit access token. The QR code carries it in the URL fragment,
  which is never sent over the network. The 6‑digit PIN (new on every start) can be exchanged for the token;
  5 wrong PINs lock pairing for 60 s and 25 disable PIN pairing until restart.
- **Network restriction**: only loopback and private addresses (10/8, 172.16/12, 192.168/16, link‑local,
  IPv6 ULA) may connect. To narrow it, set e.g. `"allowed_networks": ["192.168.1.0/24"]`. Requests with a
  foreign `Host` header are rejected (DNS‑rebinding protection), and so are cross‑origin WebSockets.
  The setup page (it shows the token) is served only to the PC itself.
- **Updates**: authenticated phones can only trigger a check or approve the announced version (see Updates).
- **Validated commands only**: URLs must be absolute `http`/`https` without credentials. Keys come from a
  fixed whitelist (no Windows key), and text and repeat counts are size‑limited. There is no endpoint that
  runs programs or shell commands.
- Traffic is plain HTTP on your LAN, like most local remotes: use it on a trusted home network.

## How it works and limitations

| Function | Implementation | Notes |
| --- | --- | --- |
| Play/Pause, previous/next | Windows media keys → the active media session (Chrome/Edge/Firefox support it) | If another app (e.g. Spotify) grabs the keys, choose **Settings → Play/Pause sends: Space key** |
| Seek | ←/→ keys (YouTube: 5 s, Netflix: 10 s) | Goes to the focused window. Click the video (touchpad) first if a seek does nothing |
| Fullscreen | `F` key (YouTube, Netflix, most players) | Browser fullscreen (`F11`) is available via the API (`/api/browser/fullscreen`) |
| Browser navigation | Alt+←, Alt+→, F5, Ctrl+W | Acts on the foreground browser window |
| Volume / mute | Windows Core Audio on the default playback device (also HDMI audio) | Changes made on the PC appear on the phone within ~1 s. If Core Audio is unavailable, −/+ media keys are shown instead |
| Mouse / keyboard | `SendInput` | Windows blocks input to elevated (admin) windows, UAC prompts and the lock screen |
| Open URL | Default browser via `ShellExecute` | The browser may open behind the active window, a Windows focus rule |
| Paste | Clipboard API needs HTTPS, so on plain HTTP **Paste** focuses the field. Then tap Gboard's clipboard suggestion or long‑press → Paste. Shared text such as “Look: https://…” is cleaned up automatically | |

**Optional Android share sheet**: a full Web Share Target needs an installed HTTPS PWA, which this project
deliberately avoids. Alternatives: open `http://<pc>:8765/?url=<link>` (prefills the Web tab), or use an
automation app such as *HTTP Shortcuts* as a share target that sends
`POST /api/open` with header `Authorization: Bearer <token>` and body `{"url": "<shared text>"}`.

## API (summary)

REST (all except health/pair need `Authorization: Bearer <token>`): `GET /api/health`, `POST /api/pair`,
`GET /api/state`, `POST /api/media/{play_pause|next|previous|stop|seek_forward|seek_backward|fullscreen}`,
`POST /api/browser/{back|forward|refresh|close_tab|fullscreen}`, `GET|POST /api/volume`,
`POST /api/open`, `POST /api/open/{youtube|netflix}`, `POST /api/keyboard/key`, `POST /api/keyboard/text`,
`POST /api/mouse/click`.
WebSocket `/ws` (first message `{"t":"auth","token":…}`) carries touchpad, typing, volume and state updates.

## Development

```
backend/   FastAPI app (media_remote/), controllers (windows.py = SendInput + Core Audio), tests/
frontend/  React + TypeScript + Vite; `npm run build` writes into backend/media_remote/static
scripts/   install.ps1, build_release.py
```

```bash
# backend (Python 3.11+)
python -m venv .venv && .venv/bin/pip install -r backend/requirements-dev.txt
cd backend && ../.venv/bin/python -m pytest && ../.venv/bin/ruff check . && ../.venv/bin/ruff format --check .
../.venv/bin/python -m media_remote --dummy     # any OS: logs commands instead of controlling the PC

# frontend
cd frontend && npm install && npm run lint && npm test && npm run build
npm run dev                                     # dev server, proxies /api and /ws to :8765

# release zip -> dist/
python scripts/build_release.py
```

**Releasing**: bump `__version__` in `backend/media_remote/__init__.py`, add a `## x.y.z` section to
`CHANGELOG.md` and push to `main`. Then either click **Actions → Release → Run workflow** (branch `main`) on
GitHub, or push a matching tag (`git tag vX.Y.Z && git push origin vX.Y.Z`). The *Release* workflow runs all
checks (Linux and Windows), tags the commit, builds the ZIPs and checksums and publishes the GitHub Release.
Installed copies then offer the update. CI runs on every push and pull request.

Dependencies are pinned to versions tested together. FastAPI stays below 0.142, which added a hard
OpenTelemetry dependency.

## Verification status

Automated (CI on Linux and Windows runners): backend unit/API/WebSocket tests (pytest), Windows `INPUT` structure layout and event
builders (tested off‑Windows), frontend logic tests (Vitest: gestures, reconnection, URL parsing, typing diff),
and a browser end‑to‑end run (Playwright, Pixel 7 emulation) against the real server in `--dummy` mode
covering pairing, buttons, volume, touchpad, typing, links and reconnection. The updater's
install/rollback helper is tested with real processes (old app running → files swapped → new version healthy,
and a broken version → automatic rollback) on both Linux and the Windows CI runner.

**Not yet verified on real Windows hardware or a physical phone**: the `SendInput` / Core Audio / `ShellExecute`
calls, `install.ps1`, the batch files, autostart, firewall behaviour, and an update installed from the phone on
a real laptop. Please report anything that does
not work.
