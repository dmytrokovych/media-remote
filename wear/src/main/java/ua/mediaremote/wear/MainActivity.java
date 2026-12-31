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
    private enum Page { IP, PIN, WAIT, OFFLINE, MAIN, MORE, SETTINGS, OPTIONS, HELP, ACTIVE, PAD, AIR }
    private final Handler ui = new Handler(Looper.getMainLooper());
    private ConnectivityManager connectivity;
    private ConnectivityManager.NetworkCallback callback;
    private Network network;
    private SensorManager sensors;
    private Remote remote;
    private Vault vault;
    private String host, token, input = "", message = "";
    private Page page, resume = Page.MAIN;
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
    private boolean pointerReady;
    private Motion.Air air;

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
            } else if (page == Page.PAD && time-lastInput > 60000) {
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
                // A short Wi-Fi stall: the touchpad has its own retries, do not leave it here.
                if (code != 0 || page != Page.PAD && page != Page.AIR) failed(code);
                return;
            }
            online = true;
            nextCheck = SystemClock.elapsedRealtime()+6000;
            // A volume press made meanwhile knows better than this older answer.
            if (before == commands) updateVolume(data);
            if (page == Page.WAIT || page == Page.OFFLINE) {
                if (resume == Page.PAD) openPointer(Page.PAD); else show(Page.MAIN);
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
        // After a lost connection go back to the touchpad: a finger that is still moving
        // there must not land on the buttons of the main screen.
        if (next != Page.WAIT && next != Page.OFFLINE) resume = Page.MAIN;
        else if (page == Page.PAD) resume = Page.PAD;
        page = next;
        dial.removeAllViews();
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
                dial.button("Жести",82,193,74,42,GREEN,15,() -> show(Page.HELP));
                dial.button("Ще",159,193,68,42,PANEL,15,() -> show(Page.MORE));
                break;
            case MORE:
                title("Дії");
                icon(Icon.BACK,"Перемотати назад",52,79,46,Action.BACK);
                icon(Icon.FORWARD,"Перемотати вперед",103,79,46,Action.FORWARD);
                icon(Icon.HOME,"Головна",154,79,46,Action.HOME);
                icon(Icon.FULL,"Весь екран",201,92,42,Action.FULL);
                dial.button("Тачпад",73,138,88,45,PANEL,15,() -> openPointer(Page.PAD));
                dial.button("Air Mouse",168,138,94,45,PANEL,14,() -> openPointer(Page.AIR));
                dial.button("Безель",82,188,76,40,GREEN,14,() -> show(Page.OPTIONS));
                dial.button("Зв’язок",161,188,75,40,GREEN,14,() -> show(Page.SETTINGS));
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
                dial.label("Праворуч / ліворуч",120,63,200,15,WHITE);
                dial.label("Наступне / попереднє",120,82,210,13,SOFT);
                dial.label("Поворот — гучність",120,109,215,15,WHITE);
                dial.label("Двічі струсни — пауза",120,132,215,15,WHITE);
                dial.label("або відтворення",120,151,190,13,SOFT);
                dial.button("Почати на 30 с",120,190,140,44,MINT,15,() -> show(Page.ACTIVE));
                break;
            case ACTIVE:
                title("Жести");
                status = dial.label("Не рухайся",120,80,209,19,MINT);
                dial.label("←  Треки  →",120,113,188,15,WHITE);
                dial.label("Поворот • звук",120,135,180,14,SOFT);
                dial.label("2 струси • пуск / пауза",120,155,183,12,SOFT);
                dial.button("Стоп",120,194,110,42,RED,16,() -> show(Page.MAIN));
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
            show(Page.OPTIONS);
        });
    }

    private void title(String text) { dial.label(text,120,33,145,16,MINT); }
    private void icon(Icon icon, String name, int x, int y, int size, Action action) {
        dial.icon(icon,name,x,y,size,() -> command(action));
    }
    private void settingsButton(int y) {
        dial.button("Зв’язок",120,y,112,40,GREEN,15,() -> show(Page.SETTINGS));
    }
    private void backButton() {
        dial.button("Назад",120,199,102,40,PANEL,15,this::onBackPressed);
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
        dial.button(pin ? "Підключити" : "Далі",pin ? 120 : 142,211,pin ? 104 : 74,32,MINT,13,() -> {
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
        title(touch ? "Тачпад" : "Air Mouse • β");
        status = dial.label("Підключення…",120,65,194,14,SOFT);
        if (touch) {
            dial.label("Веди для руху",120,100,206,17,WHITE);
            dial.label("Безель • прокрутка",120,124,206,15,SOFT);
            dial.label("Дотик • лівий клік",120,150,195,13,SOFT);
            dial.label("Утримай • правий",120,168,180,13,SOFT);
            dial.label("Вихід: Назад",120,192,150,12,MINT);
            dial.label("або 2 пальці",120,207,120,12,MINT);
            View surface = new View(this);
            surface.setFocusableInTouchMode(true);
            surface.setContentDescription("Тачпад, обертай безель для прокрутки");
            surface.setOnTouchListener((v,e) -> touch(v,e));
            dial.addView(surface);
            surface.requestFocus();
            // A swipe across the pad moves the cursor instead of closing the app.
            surface.addOnLayoutChangeListener((v,l,t,r,b,ol,ot,or,ob) -> v.setSystemGestureExclusionRects(
                java.util.Collections.singletonList(new android.graphics.Rect(0,0,r-l,b-t))));
        } else {
            dial.label("Нахиляй, доки тримаєш",120,91,208,14,SOFT);
            TextView hold = dial.button("Утримуй",120,135,154,56,GREEN,17,() -> {});
            hold.setOnTouchListener((v,e) -> {
                if (e.getActionMasked() == MotionEvent.ACTION_DOWN && pointerReady) {
                    air = new Motion.Air();
                    if (listen(Sensor.TYPE_GYROSCOPE)) hold.setText("Рухай");
                    else hold.setText("Немає датчика");
                } else if (e.getActionMasked() != MotionEvent.ACTION_MOVE || e.getX() < 0 ||
                           e.getY() < 0 || e.getX() > v.getWidth() || e.getY() > v.getHeight()) {
                    air = null;
                    sensors.unregisterListener(this);
                    hold.setText("Утримуй");
                }
                return true;
            });
            dial.button("Клік",120,192,104,42,PANEL,16,() -> click(Action.CLICK));
        }
        pointerStart = SystemClock.elapsedRealtime();
        if (remote == null) { offline("Немає Wi-Fi"); return; }
        lowLatency.acquire();
        padUsed();
        final long session = ++pointerSession;
        pointer = remote.pointer(host, token, new Remote.PointerStatus() {
            @Override public void changed(boolean ready) {
                ui.post(() -> { if (session == pointerSession) pointerChanged(ready, touch); });
            }
            @Override public void clicked() {
                ui.post(() -> { if (session == pointerSession) buzz(28); });
            }
        });
    }

    private void pointerChanged(boolean ready, boolean touch) {
        if (!ready) { pointerLost(); return; }
        pointerReady = true;
        pointerReadyAt = SystemClock.elapsedRealtime();
        status.setText("●  На зв’язку");
        status.setTextColor(MINT);
        if (touch) {
            pad = new Pad(ring(), speed(), scroll(), (dx,dy,wheel) -> {
                if (wheel != 0) status.setText(wheel > 0 ? "↓  Прокрутка" : "↑  Прокрутка");
                return pointer.move(dx,dy,wheel,SystemClock.elapsedRealtime());
            });
            dial.postOnAnimation(frame);
        }
    }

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
        if (foreground && remote != null && (page == Page.PAD || page == Page.AIR)) show(page);
    };
    private final Runnable twoFingers = () -> { if (page == Page.PAD) show(Page.MORE); };

    private boolean touch(View v, MotionEvent e) {
        // Works while disconnected too: there is always a way out without a hardware button.
        int act = e.getActionMasked();
        if (act == MotionEvent.ACTION_POINTER_DOWN) ui.postDelayed(twoFingers, 450);
        else if (act != MotionEvent.ACTION_MOVE) ui.removeCallbacks(twoFingers);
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
        if (page == Page.PAD && e.getActionMasked() == MotionEvent.ACTION_SCROLL &&
            e.isFromSource(InputDevice.SOURCE_ROTARY_ENCODER)) {
            dropTap();
            padUsed();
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
        } else if (page == Page.AIR && air != null && pointerReady &&
                   event.sensor.getType() == Sensor.TYPE_GYROSCOPE) {
            air.sample(time,v[0],v[1]);
            air.flush((dx,dy,wheel) -> pointer.move(dx,dy,wheel,now));
        }
    }

    @Override public void onWindowFocusChanged(boolean focus) {
        super.onWindowFocusChanged(focus);
        if (focus || !foreground) return;
        if (page == Page.ACTIVE) show(Page.HELP);
        else if (page == Page.AIR) show(Page.MORE);
        else if (page == Page.PAD) { // a notification on top: drop the gesture, keep the mode
            if (pad != null) pad.cancel();
            dropTap();
            ui.removeCallbacks(twoFingers);
        }
    }

    @Override public void onBackPressed() {
        switch (page) {
            case IP: case MAIN: case WAIT: case OFFLINE: super.onBackPressed(); break;
            case PIN: if (!busy) show(Page.IP); break;
            case PAD: case AIR: case OPTIONS: show(Page.MORE); break;
            case SETTINGS: show(online ? Page.MORE : Page.WAIT); break;
            default: show(Page.MAIN);
        }
    }
}
