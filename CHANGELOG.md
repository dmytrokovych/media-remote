# Changelog

## 1.2.0

- Новий **домашній екран** для Chrome на комп’ютері («Домашній екран»): YouTube, Netflix, HBO Max,
  Kyivstar TV, мультфільми польською, сторінки «Музика» та «Атмосфера» і QR‑код для підключення телефона.
  Працює з локальних файлів, навіть коли пульт вимкнено або оновлюється, і вміщується на екрані 1920 × 1080
  за будь‑якого масштабування Windows.
- QR‑код на домашньому екрані показується лише на самому комп’ютері й оновлюється автоматично. Коли пульт
  недоступний, видно «Пульт недоступний», а після запуску QR‑код повертається без перезавантаження сторінки.
- Пульт на телефоні в новому темному дизайні з бурштиновими акцентами. Нова кнопка **«На домашній екран»**
  і швидкі кнопки «Музика» та «Атмосфера».
- Після підключення телефон пропонує додати пульт на головний екран (справжнє встановлення, якщо браузер
  його дозволяє, або покрокова інструкція). Нова іконка застосунку.
- Увесь інтерфейс, повідомлення, скрипти й інструкції українською.
- Автозапуск: після входу у Windows пульт тихо запускається і один раз відкриває домашній екран у Chrome.
  Нове завдання в Планувальнику завдань перезапускає пульт, якщо він зупинився (без прав адміністратора,
  без дублікатів; після `stop.bat` пульт не перезапускається). Автозапуск із версії 1.1.0 оновлюється сам.
- Оновлення встановлюються автоматично, коли пультом не користувалися 15 хвилин. Версія, яка не
  встановилася, не повторюється автоматично. Перевірити й оновити вручну, як і раніше, можна з телефона.
- Інтерфейс телефона перезавантажується сам після оновлення комп’ютера.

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
