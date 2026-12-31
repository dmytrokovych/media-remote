# Media Remote для Galaxy Watch 8 — передача Claude

Гілка `feature/wear-os-remote` від `main` e741ba7. Це незавершений checkpoint на прохання Дмитра. PR не створено, релізів і тегів немає. Не змінювати stable, Windows updater, серверні перевірки auth / host / allowed_networks або вебпульт.

У `wear/src/main` є чернетка нативного Java-застосунку Wear OS. MainActivity і Dial містять українські круглі екрани, IP:порт та PIN, медіакнопки, статус і вібрацію після відповіді. Vault шифрує токен через Android Keystore. Remote використовує Wi-Fi, приватний IPv4, HTTP до чинного FastAPI і WS /ws з auth, hello, move/scroll, ping/pong. Лише довірена домашня мережа, HTTP без TLS. Motion містить чернетки калібрування і фільтрів для 30-секундного режиму жестів та експериментальної Air Mouse з утриманням.

## Пріоритет Дмитра

1. Перевірити підключення і кнопки, потім повноекранний круглий тачпад. У «Ще → Тачпад» уся площа для відносного руху, поворот пальцем по цифровому безелю прокручує сторінку браузера. Системна кнопка Назад виходить. Дотик — лівий клік, утримання без руху — правий. У «Ще → Безель» опційне вузьке кільце для прошивок без rotary та швидкість курсора.
2. Завершити Pad, MainActivity, Remote. Перевірити SOURCE_ROTARY_ENCODER / AXIS_SCROLL, знак (backend dy +120 прокручує вниз), чутливість, коалесування, відсутність подвійної прокрутки та кліків після drag / bezel / cancel, втрати фокуса або мережі. Перевірити, що старі команди не потрапляють у нову сесію. Перевірити busy при опитуванні стану, доступність кнопок, шрифт, обрізання на круглому екрані.
3. Потім перевірити Motion на синтетичних даних і реальному зап’ясті, відсікання побутових рухів, debounce, завершення сесії та Air Mouse. Фізичний безель і датчики не тестувалися.

## Збірка й перевірка

APK ще не збирали, Java не компілювали. Скрипт wear/build.sh незавершений. Спочатку додати відсутній wear/tests/Tests.java (package ua.mediaremote.wear, main з assertions для Remote, Motion, Pad). Для Linux потрібні JDK 17, curl, zip, Android SDK platform 35 та build-tools 35.0.0, ANDROID_HOME і PATH. На поточній машині з кореня репо можна виконати `source /workspace/scratch/env`. Далі `./wear/build.sh test`, `./wear/build.sh`, виправити помилки, перевірити підпис і SHA-256 результату wear/build/MediaRemote-Wear.apk. Ключ preview і залежності у build ігноруються. Не комітити секрети.

У цьому середовищі пройшли тести існуючого backend (209 пройшли, 5 пропущено), frontend (27 пройшли) і web build. Емулятор Wear OS API 33 480×480 запускався через software TCG без KVM, ADB відповідав, на момент зупинки APK не інстальовано. Перевірити launcher, pairing, усі дії на DummyController, повторний запуск, розрив мережі й системні кнопки. Додати інструкцію [Wear Installer 2](https://freepoc.org/wear-installer-2-help-page/), передати APK після перевірок. Далі лише draft PR без merge і release.
