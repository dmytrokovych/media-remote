# Changelog

## 1.1.0

- Automatic updates: Media Remote checks GitHub Releases at startup and every 6 hours. Settings on the
  phone shows the installed and available version with release notes, plus **Check now** and
  **Update & restart**.
- Updates are downloaded by the PC, verified against the release's SHA-256 checksums and installed only
  after you approve them on the phone. If the new version fails to start, the previous version is restored.
- Settings, pairing and autostart are kept across updates.
- Fixed a possible crash on exit when no audio device is available (COM objects released on the wrong thread).

## 1.0.0

- First release: playback and volume controls, touchpad, keyboard, opening links, YouTube/Netflix
  shortcuts, PIN/QR pairing and automatic reconnection.
