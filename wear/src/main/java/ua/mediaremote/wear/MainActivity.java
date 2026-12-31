package ua.mediaremote.wear;

import android.app.Activity;
import android.hardware.*;
import android.net.*;
import android.net.wifi.WifiManager;
import android.os.*;
import android.view.*;
import android.widget.*;
import org.json.JSONObject;
import static ua.mediaremote.wear.Dial.*;
import static ua.mediaremote.wear.Remote.Action;

public final class MainActivity extends Activity implements SensorEventListener {
    private enum Page { IP, PIN, WAIT, OFFLINE, MAIN, MORE, TABS, SETUP, SETTINGS, OPTIONS, AIR_OPTIONS, HELP, ACTIVE, PAD, AIR }
    private final Handler ui = new Handler(Looper.getMainLooper());
    private ConnectivityManager connectivity;
    private ConnectivityManager.NetworkCallback callback;
    private Network network;
    private SensorManager sensors;
    private Remote remote;
    private Vault vault;
    private String host, token, input = "", message = "";
    private Page page, resume = Page.MAIN, tabsFrom = Page.MORE;
    private Dial dial;
    private TextView status, volume, field;
    private boolean online, foreground, busy;
    private int level = -1;
    private boolean muted;
    private long nextCheck;
    private Motion motion;
    private float ax, ay, az;
    private long accelTime, expires;
    private Remote.Pointer pointer;
    private WifiManager.WifiLock lowLatency;
    private long pointerStart, pointerReadyAt;
    private int pointerFailures;
    private long commands, lastInput;
    private int missed;
    private boolean pointerReady;
    private Motion.Air air;
    private TextView airButton;
    private boolean touching;
    private long frozenUntil;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        connectivity = getSystemService(ConnectivityManager.class);
        sensors = getSystemService(SensorManager.class);
        lowLatency = getSystemService(WifiManager.class)
            .createWifiLock(WifiManager.WIFI_MODE_FULL_LOW_LATENCY, "MediaRemote:pointer");
        lowLatency.setReferenceCounted(false);
        vault = new Vault(this);
        token = vault.read();
        host = vault.host();
        getWindow().getDecorView().setHapticFeedbackEnabled(false);
        getWindow().setDecorFitsSystemWindows(false);
        WindowInsetsController controls = getWindow().getInsetsController();
        if (controls != null) controls.hide(WindowInsets.Type.systemBars());
        android.graphics.Rect bounds = getWindowManager().getCurrentWindowMetrics().getBounds();
        dial = new Dial(this, Math.min(bounds.width(), bounds.height()));
        setContentView(dial);
        show(token == null ? Page.IP : Page.WAIT);
    }

    @Override public void onResume() {
        super.onResume();
        foreground = true;
        callback = new ConnectivityManager.NetworkCallback() {
            @Override public void onAvailable(Network n) {
                if (callback != this) return;
                disconnect();
                network = n;
                remote = new Remote(n.getSocketFactory());
                if (token != null) { show(Page.WAIT); check(); }
                else if (page == Page.IP || page == Page.PIN) hint("");
            }
            @Override public void onLost(Network n) {
                if (callback != this || !n.equals(network)) return;
                disconnect();
                if (token != null) offline("Немає Wi-Fi");
                else hint("Немає Wi-Fi");
            }
        };
        connectivity.requestNetwork(new NetworkRequest.Builder()
            .addTransportType(NetworkCapabilities.TRANSPORT_WIFI).build(), callback, ui);
        ui.post(tick);
    }

    @Override public void onPause() {
        foreground = false;
        ui.removeCallbacks(tick);
        connectivity.unregisterNetworkCallback(callback);
        callback = null;
        disconnect();
        if (token != null) show(Page.WAIT);
        else if (page == Page.PIN) show(Page.PIN);
        resume = Page.MAIN; // leaving the app always ends the touchpad
        super.onPause();
    }

    private void disconnect() {
        stopInput();
        if (remote != null) remote.close();
        remote = null;
        network = null;
        busy = online = false;
    }

    private void stopInput() {
        sensors.unregisterListener(this);
        motion = null;
        air = null;
        airButton = null;
        touching = false;
        pointerReady = false;
        pad = null;
        dial.removeCallbacks(frame);
        dropTap();
        ui.removeCallbacks(reopen);
        ui.removeCallbacks(twoFingers);
        if (pointer != null) pointer.stop();
        pointer = null;
        pointerSession++;
        if (lowLatency.isHeld()) lowLatency.release();
        dial.setKeepScreenOn(false);
    }

    private final Runnable tick = new Runnable() {
        public void run() {
            if (!foreground) return;
            long time = SystemClock.elapsedRealtime();
            if (token != null && remote != null && !pointerReady && time >= nextCheck) check();
            if (page == Page.ACTIVE) {
                if (time >= expires) show(Page.HELP);
                else status.setText((motion.calibrated() ? "Готово  " : "Не рухайся  ")
                    + (expires-time+999)/1000 + " с");
            } else if (pointer != null && (pointerReady ? !pointer.healthy(time) : time-pointerStart > 4000)) {
                pointerLost();
            } else if (air != null && time-lastInput > 120000) {
                airPause(); // forgotten: two minutes without a touch
            } else if (pointing() && air == null && time-lastInput > 60000) {
                dial.setKeepScreenOn(false); // a forgotten touchpad must not drain the battery
            }
            ui.postDelayed(this, 250);
        }
    };

    private void check() {
        if (remote == null) return;
        Remote r = remote;
        long before = commands;
        nextCheck = SystemClock.elapsedRealtime()+6000;
        r.send(host, token, null, (code, data) -> ui.post(() -> {
            if (remote != r || token == null) return;
            if (code != 200) {
                // A short Wi-Fi stall: the touchpad has its own retries, other screens get one more try.
                if (code == 0 && pointing()) return;
                if (code == 0 && online && ++missed < 2) { nextCheck = SystemClock.elapsedRealtime()+700; return; }
                failed(code);
                return;
            }
            missed = 0;
            online = true;
            nextCheck = SystemClock.elapsedRealtime()+6000;
            // A volume press made meanwhile knows better than this older answer.
            if (before == commands) updateVolume(data);
            if (page == Page.WAIT || page == Page.OFFLINE) {
                pointerFailures = 0;
                show(resume);
            }
        }));
    }

    private void pair() {
        if (busy) return;
        if (remote == null) { hint("Увімкни Wi-Fi"); return; }
        if (input.length() != 6) { hint("Потрібно 6 цифр"); return; }
        Remote r = remote;
        hint("Підключення…");
        busy = r.pair(host, input, (code, data) -> ui.post(() -> {
            if (remote != r) return;
            busy = false;
            input = "";
            field.setText("");
            if (code == 200) {
                String candidate = data.optString("token");
                if (!vault.save(host, candidate)) { hint("Помилка сховища"); return; }
                token = candidate;
                show(Page.WAIT);
                check();
            } else hint(code == 401 ? "Хибний PIN" : code == 429 ? "PIN заблоковано" :
                code == 403 ? "Доступ закрито" : "ПК не відповідає");
        }));
    }

    private void command(Action action) {
        if (!online || busy || remote == null) return;
        Remote r = remote;
        commands++;
        busy = r.send(host, token, action, (code, data) -> ui.post(() -> {
            if (remote != r) return;
            busy = false;
            if (code == 503 && action == Action.HOME) {
                Toast.makeText(this, "Головна недоступна", Toast.LENGTH_SHORT).show();
                return;
            }
            if (code != 200) { failed(code); return; }
            if (action == Action.UP || action == Action.DOWN) updateVolume(data);
            buzz(28);
        }));
    }

    private void buzz(int ms) {
        if (foreground && hasWindowFocus())
            getSystemService(Vibrator.class).vibrate(VibrationEffect.createOneShot(ms, 110));
    }

    private void updateVolume(JSONObject data) {
        level = data.optBoolean("supported") ? data.optInt("volume") : -1;
        muted = data.optBoolean("muted");
        if (volume != null) volume.setText(volumeText());
    }
    private String volumeText() { return muted ? "Тиша" : level < 0 ? "Звук" : level + "%"; }

    private void failed(int code) {
        if (code == 401) {
            vault.clear();
            token = null;
            online = false;
            show(Page.PIN);
            hint("Введи PIN знову");
        } else offline(code == 403 ? "Доступ закрито" : "ПК не відповідає");
    }

    private void offline(String problem) {
        online = false;
        message = problem;
        nextCheck = SystemClock.elapsedRealtime()+5000;
        show(Page.OFFLINE);
    }

    private void show(Page next) {
        stopInput();
        // After a lost connection go back to the same screen: a finger that is still moving
        // on the touchpad must not land on the buttons of the main screen.
        if (next != Page.WAIT && next != Page.OFFLINE) resume = Page.MAIN;
        else if (page == Page.ACTIVE) resume = Page.HELP; // gestures and Air Mouse need a new start
        else if (page != null && page != Page.WAIT && page != Page.OFFLINE && page != Page.IP && page != Page.PIN)
            resume = page;
        page = next;
        dial.removeAllViews();
        dial.swipeBack = pointing() ? null : this::onBackPressed;
        status = volume = field = null;
        switch (page) {
            case IP: case PIN: keypad(); break;
            case WAIT: case OFFLINE:
                title("Media Remote");
                dial.label(page == Page.WAIT ? "Підключення…" : message,120,83,205,17,
                    page == Page.WAIT ? MINT : RED);
                dial.label(network == null ? "Увімкни Wi-Fi" : host,120,115,200,14,SOFT);
                dial.button("Повторити",120,153,148,40,GREEN,15,this::check);
                settingsButton(199);
                break;
            case MAIN:
                dial.label("●  На зв’язку",120,24,120,12,MINT);
                icon(Icon.LESS, "Тихіше",62,65,46,Action.DOWN);
                volume = dial.label(volumeText(),120,64,62,20,WHITE);
                icon(Icon.MORE, "Гучніше",178,65,46,Action.UP);
                icon(Icon.PREV,"Попереднє",45,127,54,Action.PREV);
                icon(Icon.PLAY,"Пуск або пауза",120,127,78,Action.PLAY);
                icon(Icon.NEXT,"Наступне",195,127,54,Action.NEXT);
                dial.button("Тачпад",84,193,80,42,GREEN,15,() -> openPointer(Page.PAD));
                dial.button("Ще",162,193,62,42,PANEL,15,() -> show(Page.MORE));
                break;
            case MORE:
                title("Меню");
                icon(Icon.BACK,"Перемотати назад",54,70,40,Action.BACK);
                icon(Icon.FORWARD,"Перемотати вперед",98,70,40,Action.FORWARD);
                icon(Icon.HOME,"Домашній екран ПК",142,70,40,Action.HOME);
                icon(Icon.FULL,"Весь екран",186,70,40,Action.FULL);
                dial.button("Вкладки",70,115,92,40,GREEN,15,() -> openTabs());
                dial.button("Air Mouse",170,115,92,40,GREEN,14,() -> openPointer(Page.AIR));
                dial.button("Жести",74,159,84,40,PANEL,15,() -> show(Page.HELP));
                dial.button("Опції",166,159,84,40,PANEL,15,() -> show(Page.SETUP));
                backButton();
                break;
            case TABS:
                title("Браузер");
                command("‹ Вкладка","Попередня вкладка",69,76,96,GREEN,Action.TAB_PREV);
                command("Вкладка ›","Наступна вкладка",171,76,96,GREEN,Action.TAB_NEXT);
                command("‹ Сторінка","Попередня сторінка",69,121,96,PANEL,Action.PAGE_BACK);
                command("Сторінка ›","Наступна сторінка",171,121,96,PANEL,Action.PAGE_FORWARD);
                command("Закрити","Закрити вкладку",75,166,84,RED,Action.TAB_CLOSE);
                command("Повернути","Повернути закриту вкладку",165,166,84,PANEL,Action.TAB_RESTORE);
                backButton();
                break;
            case SETUP:
                title("Опції");
                dial.button("Тачпад і безель",120,73,160,38,PANEL,15,() -> show(Page.OPTIONS));
                dial.button("Air Mouse",120,117,176,38,PANEL,15,() -> show(Page.AIR_OPTIONS));
                dial.button("Зв’язок",120,161,160,38,PANEL,15,() -> show(Page.SETTINGS));
                backButton();
                break;
            case AIR_OPTIONS:
                title("Air Mouse");
                dial.label("Годинник на руці",120,58,190,13,SOFT);
                dial.button(flipped() ? "Права" : "Ліва",120,88,130,40,GREEN,16,() -> {
                    getPreferences(0).edit().putBoolean("flipped", !flipped()).apply();
                    show(Page.AIR_OPTIONS);
                });
                dial.label("Швидкість",120,120,150,13,SOFT);
                speedButton("air",120);
                backButton();
                break;
            case OPTIONS:
                title("Тачпад");
                dial.label("Прокрутка сторінки",120,58,190,13,SOFT);
                dial.button(ring() ? "Безель + край" : "Тільки безель",120,88,165,40,GREEN,15,() -> {
                    getPreferences(0).edit().putBoolean("ring", !ring()).apply();
                    show(Page.OPTIONS);
                });
                dial.label("Курсор",70,120,90,13,SOFT);
                dial.label("Прокрутка",170,120,90,13,SOFT);
                speedButton("speed",70);
                speedButton("scroll",170);
                backButton();
                break;
            case SETTINGS:
                title("Підключення");
                dial.label(host,120,81,203,16,WHITE);
                dial.label("Лише довірений Wi-Fi",120,110,210,14,SOFT);
                dial.button("Забути ПК",120,151,154,44,RED,15,() -> {
                    if (busy) return;
                    vault.clear();
                    token = null;
                    online = false;
                    show(Page.IP);
                });
                backButton();
                break;
            case HELP:
                title("Жести");
                dial.label("Праворуч / ліворуч",120,57,200,15,WHITE);
                dial.label("Наступне / попереднє",120,75,210,13,SOFT);
                dial.label("Поворот — гучність",120,97,215,15,WHITE);
                dial.label("Двічі струсни — пауза",120,118,215,15,WHITE);
                dial.label("або відтворення",120,135,190,13,SOFT);
                dial.button("Почати на 30 с",120,165,150,38,MINT,15,() -> show(Page.ACTIVE));
                backButton();
                break;
            case ACTIVE:
                title("Жести");
                status = dial.label("Не рухайся",120,80,209,19,MINT);
                dial.label("←  Треки  →",120,113,188,15,WHITE);
                dial.label("Поворот • звук",120,135,180,14,SOFT);
                dial.label("2 струси • пуск / пауза",120,155,183,12,SOFT);
                dial.button("Стоп",120,194,110,42,RED,16,() -> show(Page.HELP));
                motion = new Motion();
                accelTime = 0;
                expires = SystemClock.elapsedRealtime()+30000;
                dial.setKeepScreenOn(true);
                if (!listen(Sensor.TYPE_ACCELEROMETER) || !listen(Sensor.TYPE_GYROSCOPE)) {
                    show(Page.HELP);
                    Toast.makeText(this, "Датчики недоступні", Toast.LENGTH_SHORT).show();
                }
                break;
            case PAD: case AIR: pointerPage(); break;
        }
    }

    private void speedButton(String key, int x) {
        float now = getPreferences(0).getFloat(key, 1f);
        float next = now == 1 ? 1.5f : now == 1.5f ? 2 : now == 2 ? .5f : 1;
        dial.button((now+"").replace(".0","").replace('.',',')+"×",x,149,88,40,PANEL,16,() -> {
            getPreferences(0).edit().putFloat(key,next).apply();
            show(page);
        });
    }

    private void command(String text, String description, int x, int y, int w, int color, Action action) {
        dial.button(text,x,y,w,40,color,14,() -> command(action)).setContentDescription(description);
    }

    private void openTabs() {
        tabsFrom = page == Page.PAD ? Page.PAD : Page.MORE;
        show(Page.TABS);
    }

    private void title(String text) { dial.label(text,120,33,145,16,MINT); }
    private void icon(Icon icon, String name, int x, int y, int size, Action action) {
        dial.icon(icon,name,x,y,size,() -> command(action));
    }
    private void settingsButton(int y) {
        dial.button("Зв’язок",120,y,112,40,GREEN,15,() -> show(Page.SETTINGS));
    }
    private void backButton() {
        dial.icon(Icon.RETURN,"Назад",120,208,38,this::onBackPressed);
    }

    private void keypad() {
        boolean pin = page == Page.PIN;
        input = pin ? "" : host.isEmpty() ? "192.168." : host.replaceFirst(":8765$", "");
        status = dial.label("",120,19,120,11,MINT);
        field = dial.label("",120,40,164,14,WHITE);
        hint("");
        for (int i=0; i<12; i++) {
            String key = i == 9 ? (pin ? "×" : ".") : i == 10 ? "0" : i == 11 ? "⌫" : ""+(i+1);
            dial.button(key,72+(i%3)*48,69+(i/3)*36,45,34,PANEL,18,() -> {
                if (busy) return;
                if (key.equals("⌫")) input = input.substring(0, Math.max(0,input.length()-1));
                else if (key.equals("×")) input = "";
                else if (input.length() < (pin ? 6 : 21)) input += key;
                hint("");
            });
        }
        if (!pin) dial.button(":",81,211,38,30,GREEN,18,() -> {
            if (!input.contains(":")) input += ":";
            hint("");
        });
        if (pin) dial.icon(Icon.RETURN,"Назад",77,211,32,this::onBackPressed);
        dial.button(pin ? "Підключити" : "Далі",pin ? 141 : 142,211,pin ? 88 : 74,32,MINT,13,() -> {
            if (pin) pair();
            else {
                String ip = Remote.address(input);
                if (ip == null) hint("Перевір IP і порт");
                else { host = ip; show(Page.PIN); }
            }
        });
    }

    private void hint(String text) {
        status.setText(text.isEmpty() ? (page == Page.IP ? "IP комп’ютера" : "PIN з ПК") : text);
        field.setText(page == Page.IP ? (input.isEmpty() ? "192.168.…" : input) :
            "● ● ● ● ● ●".substring(0, Math.max(0,input.length()*2-1)));
    }

    private void pointerPage() {
        boolean touch = page == Page.PAD;
        title(touch ? "Тачпад" : "Air Mouse");
        status = dial.label("Підключення…",120,59,194,14,SOFT);
        dial.label(touch ? "Веди для руху" : "Наводь рукою",120,87,206,17,WHITE);
        dial.label("Безель • прокрутка",120,110,206,14,SOFT);
        dial.label("Дотик • клік",120,130,195,13,SOFT);
        dial.label("Утримай • правий клік",120,148,195,13,SOFT);
        View surface = new View(this);
        surface.setFocusableInTouchMode(true);
        surface.setContentDescription("Тачпад, обертай безель для прокрутки");
        surface.setOnTouchListener((v,e) -> touch(v,e));
        dial.addView(surface);
        surface.requestFocus();
        // A swipe across the pad moves the cursor instead of closing the app.
        surface.addOnLayoutChangeListener((v,l,t,r,b,ol,ot,or,ob) -> v.setSystemGestureExclusionRects(
            java.util.Collections.singletonList(new android.graphics.Rect(0,0,r-l,b-t))));
        if (touch) {
            dial.icon(Icon.RETURN,"Назад",92,204,38,this::onBackPressed);
            dial.button("Вкладки",152,204,68,36,PANEL,13,this::openTabs);
        } else {
            airButton = dial.button("Старт",146,192,94,40,MINT,16,() -> { if (air == null) airStart(); else airPause(); });
            dial.icon(Icon.RETURN,"Назад",76,192,40,this::onBackPressed);
        }
        pointerStart = SystemClock.elapsedRealtime();
        if (remote == null) { offline("Немає Wi-Fi"); return; }
        lowLatency.acquire();
        padUsed();
        final long session = ++pointerSession;
        pointer = remote.pointer(host, token, new Remote.PointerStatus() {
            @Override public void changed(boolean ready) {
                ui.post(() -> { if (session == pointerSession) pointerChanged(ready); });
            }
            @Override public void clicked() {
                ui.post(() -> { if (session == pointerSession) buzz(28); });
            }
        });
    }

    private void pointerChanged(boolean ready) {
        if (!ready) { pointerLost(); return; }
        pointerReady = true;
        pointerReadyAt = SystemClock.elapsedRealtime();
        status.setText("●  На зв’язку");
        status.setTextColor(MINT);
        pad = new Pad(ring(), speed(), scroll(), this::move);
        dial.postOnAnimation(frame);
    }

    private boolean move(int dx, int dy, int wheel) {
        if (wheel != 0) status.setText(wheel > 0 ? "↓  Прокрутка" : "↑  Прокрутка");
        return pointer.move(dx,dy,wheel,SystemClock.elapsedRealtime());
    }

    private boolean pointing() { return page == Page.PAD || page == Page.AIR; }

    // Air Mouse is the touchpad plus the arm: it always starts paused and moves only after «Старт».
    private void airStart() {
        if (!pointerReady) return;
        air = new Motion.Air(getPreferences(0).getFloat("air", 1f), flipped());
        frozenUntil = SystemClock.elapsedRealtime()+250;
        if (!listen(Sensor.TYPE_ACCELEROMETER) || !listen(Sensor.TYPE_GYROSCOPE)) {
            airPause();
            status.setText("Датчики недоступні");
            return;
        }
        padUsed();
        airButton.setText("Пауза");
        dial.surface(airButton, RED, 20);
    }

    private void airPause() {
        sensors.unregisterListener(this);
        air = null;
        if (airButton == null) return;
        airButton.setText("Старт");
        dial.surface(airButton, MINT, 20);
    }

    private void freezeAir(int ms) { frozenUntil = SystemClock.elapsedRealtime()+ms; }
    private boolean flipped() { return getPreferences(0).getBoolean("flipped", false); }

    private void padUsed() {
        lastInput = SystemClock.elapsedRealtime();
        dial.setKeepScreenOn(true);
    }

    private void openPointer(Page kind) {
        pointerFailures = 0;
        show(kind);
    }

    private void click(Action action) {
        if (pointer == null || !pointer.click(action, SystemClock.elapsedRealtime()))
            status.setText("Клік не надіслано");
    }

    private void dropTap() {
        if (tap != null) ui.removeCallbacks(tap);
        tap = null;
    }

    private Pad pad;
    private long pointerSession;
    private Runnable tap;
    private final Runnable frame = new Runnable() {
        public void run() {
            if (pad != null) {
                long now = SystemClock.uptimeMillis();
                pad.flush(now);
                if (air != null) air.flush(MainActivity.this::move);
                Action hold = pad.held(now);
                if (hold != null) click(hold);
                dial.postOnAnimation(this);
            }
        }
    };

    private boolean ring() { return getPreferences(0).getBoolean("ring", false); }
    private float speed() { return getPreferences(0).getFloat("speed", 1f); }
    private float scroll() { return getPreferences(0).getFloat("scroll", 1f); }

    // Stay in the mode the user chose and reconnect a few times. Old input is never replayed.
    private void pointerLost() {
        if (pointerReady && SystemClock.elapsedRealtime()-pointerReadyAt > 5000) pointerFailures = 0;
        if (++pointerFailures > 6) { offline("Курсор недоступний"); return; }
        stopInput();
        status.setText("З’єднуюсь знову…");
        status.setTextColor(RED);
        ui.postDelayed(reopen, 700);
        check();
    }
    private final Runnable reopen = () -> {
        if (foreground && remote != null && pointing()) show(page);
    };
    private final Runnable twoFingers = () -> { if (pointing()) onBackPressed(); };

    private boolean touch(View v, MotionEvent e) {
        // Works while disconnected too: there is always a way out without a hardware button.
        int act = e.getActionMasked();
        if (act == MotionEvent.ACTION_POINTER_DOWN) ui.postDelayed(twoFingers, 450);
        else if (act != MotionEvent.ACTION_MOVE) ui.removeCallbacks(twoFingers);
        touching = act != MotionEvent.ACTION_UP && act != MotionEvent.ACTION_CANCEL;
        if (!touching) freezeAir(200);
        padUsed();
        if (pad == null) return true;
        float scale = 240f/Math.min(v.getWidth(),v.getHeight());
        float x = (e.getX()-v.getWidth()/2f)*scale;
        float y = (e.getY()-v.getHeight()/2f)*scale;
        long now = e.getEventTime();
        switch (e.getActionMasked()) {
            case MotionEvent.ACTION_DOWN:
                pad.down(x,y,now);
                status.setText("●  На зв’язку");
                break;
            case MotionEvent.ACTION_MOVE:
                for (int i=0; i<e.getHistorySize(); i++) {
                    pad.move((e.getHistoricalX(i)-v.getWidth()/2f)*scale,
                        (e.getHistoricalY(i)-v.getHeight()/2f)*scale,e.getHistoricalEventTime(i));
                }
                pad.move(x,y,now);
                break;
            case MotionEvent.ACTION_UP:
                Action click = pad.up(x,y,now);
                if (click != null) {
                    // Let an overlapping system bezel event cancel the click.
                    tap = () -> { if (pad != null) click(click); };
                    ui.postDelayed(tap,65);
                }
                break;
            default:
                pad.cancel();
                dropTap();
        }
        return true;
    }

    @Override public boolean dispatchGenericMotionEvent(MotionEvent e) {
        if (pointing() && e.getActionMasked() == MotionEvent.ACTION_SCROLL &&
            e.isFromSource(InputDevice.SOURCE_ROTARY_ENCODER)) {
            dropTap();
            padUsed();
            freezeAir(250);
            InputDevice device = e.getDevice();
            InputDevice.MotionRange range = device == null ? null
                : device.getMotionRange(MotionEvent.AXIS_SCROLL, InputDevice.SOURCE_ROTARY_ENCODER);
            if (pad != null) pad.rotary(e.getAxisValue(MotionEvent.AXIS_SCROLL),
                Pad.notch(range == null ? 0 : range.getResolution()), e.getEventTime());
            return true;
        }
        return super.dispatchGenericMotionEvent(e);
    }

    private boolean listen(int type) {
        Sensor sensor = sensors.getDefaultSensor(type);
        return sensor != null && sensors.registerListener(this, sensor, 20000, 0);
    }

    @Override public void onAccuracyChanged(Sensor s, int accuracy) {}
    @Override public void onSensorChanged(SensorEvent event) {
        long time = event.timestamp/1000000;
        long now = SystemClock.elapsedRealtime();
        if (!online || !foreground || !hasWindowFocus() || now-time > 100) return;
        float[] v = event.values;
        if (page == Page.ACTIVE && now < expires) {
            if (event.sensor.getType() == Sensor.TYPE_ACCELEROMETER) {
                ax = v[0]; ay = v[1]; az = v[2];
                accelTime = time;
            } else if (Math.abs(time-accelTime) < 60) {
                Action a = motion.sample(time,ax,ay,az,v[0],v[1],v[2]);
                if (a != null) command(a);
            }
        } else if (page == Page.AIR && air != null && pointerReady) {
            if (event.sensor.getType() == Sensor.TYPE_ACCELEROMETER) air.accelerometer(v[0],v[1],v[2]);
            else air.gyroscope(time,v[0],v[1],v[2],touching || now < frozenUntil);
        }
    }

    @Override public void onWindowFocusChanged(boolean focus) {
        super.onWindowFocusChanged(focus);
        if (focus || !foreground) return;
        if (page == Page.ACTIVE) show(Page.HELP);
        else if (pointing()) { // a notification on top: drop the gesture, keep the mode
            if (air != null) airPause();
            touching = false;
            if (pad != null) pad.cancel();
            dropTap();
            ui.removeCallbacks(twoFingers);
        }
    }

    @Override public void onBackPressed() {
        switch (page) {
            case IP: case MAIN: case WAIT: case OFFLINE: super.onBackPressed(); break;
            case PIN: if (!busy) show(Page.IP); break;
            case PAD: case MORE: show(Page.MAIN); break;
            case TABS: if (tabsFrom == Page.PAD) openPointer(Page.PAD); else show(Page.MORE); break;
            case OPTIONS: case AIR_OPTIONS: show(Page.SETUP); break;
            case SETTINGS: show(online ? Page.SETUP : Page.WAIT); break;
            case ACTIVE: show(Page.HELP); break;
            default: show(Page.MORE);
        }
    }
}
