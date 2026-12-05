# Media Remote

Домашній екран для ноутбука з Windows, підключеного до телевізора чи монітора через HDMI, і пульт
керування в браузері телефона через домашню мережу Wi‑Fi. Без хмари, без облікових записів, без
застосунків із магазину.

![Домашній екран](docs/screenshots/desktop-home.jpg)

- **Домашній екран** у Chrome: YouTube, Netflix, HBO Max, Kyivstar TV, мультфільми, сторінки
  «Музика» й «Атмосфера» та QR‑код для підключення телефона.
- **Пульт**: кнопки «Головна», «Музика», «Атмосфера», відтворення / пауза, перемотування, попереднє /
  наступне, на весь екран, гучність Windows (синхронізується з комп’ютером), історія та вкладки браузера.
- **Тачпад**: курсор, клік дотиком, прокручування двома пальцями, правий клік, перетягування, клавіатура.
- **Посилання**: відкрити будь‑яке посилання http(s) на комп’ютері, вставити з телефона, нещодавні, швидкі
  кнопки YouTube, Netflix, HBO Max і Київстар ТБ.
- **Автоматичні оновлення** з перевіркою SHA‑256 і поверненням попередньої версії, якщо щось пішло не так.

<p>
<img src="docs/screenshots/phone-remote.jpg" width="200" alt="Пульт">
<img src="docs/screenshots/phone-touchpad.jpg" width="200" alt="Тачпад">
<img src="docs/screenshots/phone-links.jpg" width="200" alt="Посилання">
<img src="docs/screenshots/phone-settings.jpg" width="200" alt="Налаштування">
</p>

## Встановлення (Windows 10/11)

**Завантажити останню версію:** <https://github.com/dmytrokovych/media-remote/releases/latest/download/MediaRemote-windows.zip>
(постійне посилання, обліковий запис GitHub не потрібен). Після першого встановлення пульт оновлюється сам.

1. Розпакуйте архів у постійну теку, до якої є доступ на запис, наприклад `Документи\MediaRemote`.
2. Двічі клацніть **`install.bat`**. Він знайде Python 3.11+ (або встановить Python 3.12 для вашого
   користувача через `winget`), створить `.venv` і встановить залежності. Права адміністратора не потрібні.
   На запитання про автозапуск натисніть **Enter** (так).
3. Двічі клацніть **`start.bat`**. Відкриється сторінка з **QR‑кодом** і **PIN‑кодом**.
4. Під час першого запуску Брандмауер Windows запитає про Python: дозвольте доступ лише в
   **приватних мережах**. Ваша мережа Wi‑Fi має бути позначена як *приватна*
   (Параметри → Мережа й Інтернет → Wi‑Fi → ваша мережа → Тип мережевого профілю: Приватна).

### Що відбувається після входу у Windows

Якщо автозапуск увімкнено, після входу у Windows:

- пульт тихо запускається у фоні (без вікон);
- домашній екран один раз відкривається в Chrome;
- кожні 5 хвилин завдання «MediaRemote Watchdog» у Планувальнику завдань перевіряє, чи працює пульт, і
  перезапускає його, якщо він зупинився. Chrome при цьому не відкривається. Після `stop.bat` пульт не
  перезапускається, доки ви знову не запустите `start.bat`.

Увімкнути / вимкнути: `start.bat --enable-autostart` / `start.bat --disable-autostart`.

### Одноразове налаштування Chrome (за бажанням)

Щоб домашній екран відкривався і тоді, коли ви самі запускаєте Chrome:

1. Chrome → **Налаштування** → **Під час запуску**.
2. **Відкривати певну сторінку або набір сторінок** → **Додати нову сторінку**.
3. Вставте адресу домашнього екрана. Її показує `install.bat` і сторінка `http://localhost:8765/setup`,
   вона має вигляд `file:///C:/Users/<ім’я>/AppData/Roaming/MediaRemote/home/index.html`.

Якщо адреса домашнього екрана задана стартовою сторінкою Chrome (або Chrome відновлює вкладки), то після входу
у Windows Chrome відкриває її сам, а пульт відкриває ще одну вкладку. Зайва нова вкладка домашнього екрана
закривається сама протягом кількох секунд, тож лишається одна. Вкладки, в яких ви вже переходили між
сторінками, не закриваються ніколи. Якщо ви хочете, щоб домашній екран відкривав лише Chrome, додайте в
`%APPDATA%\MediaRemote\config.json` рядок `"open_dashboard_at_logon": false` і перезапустіть пульт.

Ця адреса не змінюється під час оновлень. Домашній екран працює і тоді, коли пульт вимкнено чи оновлюється:
замість QR‑коду тоді видно «Пульт недоступний», а QR‑код повертається сам.

Порада: розгорніть Chrome на весь екран (кнопка «Розгорнути»), домашній екран розрахований на
1920 × 1080 і будь‑яке масштабування Windows.

## Підключення телефона

Підключіть телефон до тієї самої мережі Wi‑Fi і відскануйте QR‑код на домашньому екрані камерою телефона.
Пульт відкриється і підключиться автоматично. Або відкрийте адресу зі сторінки підключення
(наприклад, `http://192.168.1.20:8765`) і введіть PIN‑код.

Після підключення пульт запропонує **«Встановити застосунок»** або **«Продовжити в браузері»**.

- Якщо браузер дозволяє справжнє встановлення, кнопка відкриває системне вікно встановлення.
- Зазвичай пульт працює через домашню мережу без HTTPS, і браузери (Chrome, Safari) не дозволяють
  встановити такий сайт як окремий застосунок. Тоді пульт показує, як додати його на головний екран через
  меню браузера (Chrome: **⋮ → Додати на головний екран**; Safari: **Поділитися → На початковий екран**).
  Результат: значок на головному екрані, який відкриває пульт. Підключення до комп’ютера зберігається.
- На iPhone ярлик на головному екрані має окреме сховище, тож після першого відкриття з нього, можливо,
  доведеться один раз знову відсканувати QR‑код.

Пропозиція показується один раз. Пізніше її можна відкрити в **Налаштуваннях → Додати пульт на головний
екран**.

## Команди

| Дія | Як |
| --- | --- |
| Запустити з вікном консолі | `start.bat` |
| Запустити без вікна | `start-background.bat` (журнал: `%APPDATA%\MediaRemote\media-remote.log`) |
| Зупинити | `stop.bat` |
| Автозапуск увімкнути / вимкнути | `start.bat --enable-autostart` / `start.bat --disable-autostart` |
| Відключити всі телефони | `start.bat --reset-token` |
| Інший порт | `start.bat --port 9000` |

Налаштування зберігаються в `%APPDATA%\MediaRemote\config.json` (`port`, `allowed_networks`, ключ
доступу `token`, `auto_update`).

## Оновлення

Пульт перевіряє останню **стабільну** версію в GitHub Releases цього репозиторію після запуску та кожні
6 годин. Нова версія встановлюється **автоматично**, коли пультом не користувалися щонайменше 15 хвилин
(щоб не переривати керування). Вікна при цьому не з’являються, Chrome не відкривається, домашній екран і
відео в Chrome продовжують працювати. Пульт на телефоні перепідключається сам.

1. Комп’ютер завантажує пакет (перерване завантаження продовжується) і перевіряє розмір і SHA‑256 за
   контрольною сумою GitHub і файлом `SHA256SUMS.txt`.
2. Пакет розпаковується в `.update\staging` з перевіркою шляхів, посилань і розміру.
3. Пульт зупиняється, помічник переносить старі файли в `.update\backup`, нові на їхнє місце, запускає нову
   версію і перевіряє, що вона працює.
4. Якщо будь‑який крок не вдався, повертається попередня версія. Версія, яка не встановилася, автоматично
   більше не встановлюється (її можна встановити вручну з телефона).

Одночасно може виконуватися лише одне оновлення. Налаштування, підключені телефони й автозапуск
зберігаються. **Налаштування → Оновлення** на телефоні показує версії й дозволяє перевірити або
встановити оновлення вручну. Щоб вимкнути автоматичне встановлення, задайте `"auto_update": false` у
`config.json`. Журнали: `.update\update.log`, `%APPDATA%\MediaRemote\media-remote.log`,
`%APPDATA%\MediaRemote\watchdog.log`.

### Оновлення з версії 1.1.0

Версія 1.1.0 встановлює 1.2.0 своїм звичайним способом, але лише після підтвердження:

1. На телефоні відкрийте **Settings** (значок у правому верхньому куті) → **Check now** (у версії 1.1.0
   інтерфейс ще англійською).
2. Натисніть **Update & restart** і підтвердіть **Install 1.2.0**.
3. Приблизно за хвилину пульт перезапуститься у версії 1.2.0, інтерфейс телефона оновиться сам і стане
   українським. Автозапуск, якщо він був увімкнений, оновиться автоматично: з’явиться завдання
   відновлення, а після наступного входу у Windows відкриється домашній екран. Подальші оновлення
   встановлюються автоматично.

Якщо автозапуск був вимкнений, увімкніть його один раз: `start.bat --enable-autostart`.

## Якщо щось не працює

| Проблема | Що зробити |
| --- | --- |
| На домашньому екрані «Пульт недоступний» | Запустіть `start.bat`. Якщо працює автозапуск, пульт відновиться протягом 5 хвилин. Подивіться `%APPDATA%\MediaRemote\media-remote.log` |
| Телефон пише «Комп’ютер не відповідає» | Телефон і комп’ютер мають бути в одній мережі Wi‑Fi, мережа позначена як приватна, Python дозволений у Брандмауері для приватних мереж |
| «Комп’ютер більше не розпізнає цей телефон» | Після `--reset-token` відскануйте QR‑код знову |
| Відтворення / пауза керує іншою програмою (Spotify тощо) | **Налаштування → Кнопка «Відтворити / пауза» надсилає: Пробіл** |
| Перемотування не працює | Клікніть по відео тачпадом, щоб вікно браузера було активним |
| Домашній екран не відкривається після входу | Перевірте автозапуск (`start.bat --enable-autostart`) і що Chrome встановлено. Відкрийте `http://localhost:8765/setup`, щоб побачити адресу домашнього екрана |
| Оновлення не встановилося | На телефоні в **Налаштування → Оновлення** видно причину. Подробиці в `.update\update.log` |
| QR‑код показує стару адресу після зміни мережі | Він оновлюється сам кожні 20 секунд |

## Безпека

- **Підключення**: кожен запит потребує 192‑бітового ключа доступу. QR‑код передає його у фрагменті
  адреси, який ніколи не надсилається мережею. 6‑значний PIN‑код (новий після кожного запуску) можна
  обміняти на ключ. 5 неправильних спроб блокують PIN на 60 с, 25 вимикають його до перезапуску.
- **QR‑код на домашньому екрані** віддається лише самому комп’ютеру (`127.0.0.1`), без CORS і без кешування.
  Інші пристрої в мережі та сторонні сайти не можуть його прочитати.
- **Обмеження мережі**: підключатися можуть лише локальні та приватні адреси (10/8, 172.16/12, 192.168/16,
  link‑local, IPv6 ULA). Звузити: `"allowed_networks": ["192.168.1.0/24"]`. Запити з чужим заголовком
  `Host` і WebSocket з інших сайтів відхиляються.
- **Кнопка «На домашній екран»** відкриває лише одну з трьох фіксованих сторінок домашнього екрана.
  Довільні файли чи програми запускати не можна.
- **Оновлення**: дані про версію беруться лише з `api.github.com/repos/dmytrokovych/media-remote` через
  HTTPS, пакет має бути файлом цього релізу і збігатися з контрольною сумою. Телефон може лише попросити
  перевірити або встановити показану йому версію.
- **Перевірені команди**: адреси лише `http`/`https` без логіна й пароля, клавіші з фіксованого списку
  (без клавіші Windows), довжина тексту обмежена.
- Трафік у домашній мережі йде через звичайний HTTP: використовуйте пульт у довіреній мережі.

## Як це працює і обмеження

| Функція | Реалізація | Примітки |
| --- | --- | --- |
| Домашній екран | Статичні сторінки в `%APPDATA%\MediaRemote\home`, відкриваються в Chrome через `file://` | Працює без пульта й без інтернету (крім самих сервісів). Шрифт і зображення локальні |
| Відтворення / пауза, попереднє / наступне | Медіаклавіші Windows | Chrome / Edge / Firefox їх підтримують |
| Перемотування | Клавіші ← / → (YouTube: 5 с, Netflix: 10 с) | Діє на активне вікно |
| На весь екран | Клавіша `F` | YouTube, Netflix, більшість плеєрів |
| Гучність | Windows Core Audio (зокрема звук HDMI) | Зміни на комп’ютері видно на телефоні за ~1 с |
| Миша / клавіатура | `SendInput` | Windows не дозволяє керувати вікнами адміністратора, UAC і екраном блокування |
| Відкрити посилання | Браузер за замовчуванням | Може відкритися позаду активного вікна (правило Windows) |

## Development (English)

```
backend/    FastAPI app (media_remote/), controllers (windows.py = SendInput + Core Audio), tests/
frontend/   React + TypeScript + Vite; `npm run build` writes into backend/media_remote/static
dashboard/  desktop home screen: content/*.json (tiles, links), images/, fonts/, src/ (CSS + JS)
scripts/    install.ps1, build_dashboard.py, build_release.py
```

```bash
python -m venv .venv && .venv/bin/pip install -r backend/requirements-dev.txt
python scripts/build_dashboard.py                # -> backend/media_remote/home
cd backend && ../.venv/bin/python -m pytest && ../.venv/bin/ruff check . && ../.venv/bin/ruff format --check .
../.venv/bin/python -m media_remote --dummy      # any OS: logs commands instead of controlling the PC
cd frontend && npm install && npm run lint && npm test && npm run build
python scripts/build_release.py                  # release ZIPs -> dist/ (builds the dashboard too)
```

**Content**: edit `dashboard/content/home.json`, `music.json`, `ambience.json` (links must be https on an
allowed host, images live in `dashboard/images/`). The build validates the content and renders it into
static HTML, because `file://` pages cannot fetch JSON. Music is limited to 8 tiles (4 × 2), ambience to 9.

**Releasing**: bump `__version__` in `backend/media_remote/__init__.py` and add a `## x.y.z` section to
`CHANGELOG.md`, then push to `main`. The *Release* workflow runs all checks (Linux and Windows), tags the
commit and publishes the GitHub Release with `MediaRemote-<version>-windows.zip`, `MediaRemote-windows.zip`
and `SHA256SUMS.txt`, using only the built‑in `GITHUB_TOKEN`. Pushes that do not change the version release
nothing. Fallbacks: **Actions → Release → Run workflow**, or push a matching tag `vX.Y.Z`.
Do not change `backend/requirements.txt` casually: a change makes the updater run `pip` on the PC.

## Verification status

Automated (CI on Linux and Windows runners): backend unit/API/WebSocket tests, dashboard build and install,
local‑only QR endpoint, the «home» command, watchdog / single instance / scheduled task XML (and real
`schtasks` + registry round‑trips on the Windows runner), automatic update policy, the update helper with
real processes (success and rollback), upgrades from 1.1.0 and from 1.2.0 driven by unmodified copies of
those versions' own updater code (for 1.2.0: the real 1.2.0 install built from its tag, automatic install after
15 idle minutes, checksum rejection, rollback, settings and pairing kept, dashboard and phone UI replaced).
Frontend logic tests (Vitest). `node scripts/ui_check.cjs` (Playwright against the dummy backend): the phone
UI at 320, 360, 390 and 412 px wide with realistic heights (no horizontal overflow, long URLs, settings sheet,
volume throttling and sync, browser-tab keys, streaming shortcuts) and the dashboard at the three desktop
sizes; `--screenshots DIR` writes the screenshots in `docs/screenshots`. Playwright screenshots of the dashboard at 1920 × 945
(100 %), 1536 × 756 (125 %), 1280 × 620 (150 %) with the remote online, offline and recovering without a
reload, and of the phone UI in Pixel 7 emulation.

**Not verified on real hardware**: the Windows laptop (Chrome start‑up and the duplicate‑tab guard, Task
Scheduler at sign‑in, focus behaviour, `SendInput` / Core Audio, Ctrl+Tab in Chrome), a physical phone
(camera scan, adding to the home screen, touch feel of the volume slider), YouTube autoplay and regional
availability of the playlists, and an unattended update on a real install.
