package ua.mediaremote.wear;

import java.io.IOException;
import java.net.InetAddress;
import java.net.Proxy;
import java.net.Socket;
import java.util.ArrayDeque;
import java.util.concurrent.TimeUnit;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import javax.net.SocketFactory;
import okhttp3.*;
import org.json.JSONObject;

/** One instance per foreground Wi-Fi connection. No retries, redirects or queued input. */
final class Remote {
    enum Action {
        PLAY("media/play_pause"), NEXT("media/next"), PREV("media/previous"),
        FORWARD("media/seek_forward"), BACK("media/seek_backward"),
        FULL("media/fullscreen"), HOME("home"), CLICK("mouse/click"), RIGHT("mouse/click", "{\"button\":\"right\"}"),
        TAB_PREV("browser/prev_tab"), TAB_NEXT("browser/next_tab"), TAB_CLOSE("browser/close_tab"),
        TAB_RESTORE("keyboard/key", "{\"key\":\"t\",\"modifiers\":[\"ctrl\",\"shift\"]}"),
        PAGE_BACK("browser/back"), PAGE_FORWARD("browser/forward"),
        UP("volume", "{\"delta\":4}"), DOWN("volume", "{\"delta\":-4}");
        final String path, body;
        Action(String path) { this(path, "{}"); }
        Action(String path, String body) { this.path = path; this.body = body; }
    }

    interface Result {
        void done(int status, JSONObject data);
    }

    private static final Pattern IP = Pattern.compile(
        "(?:http://)?([0-9]{1,3})\\.([0-9]{1,3})\\.([0-9]{1,3})\\.([0-9]{1,3})(?::([0-9]{1,5}))?/?");
    static String address(String input) {
        Matcher m = IP.matcher(input.trim());
        if (!m.matches()) return null;
        int a = Integer.parseInt(m.group(1)), b = Integer.parseInt(m.group(2));
        if (!(a == 10 || a == 172 && b >= 16 && b <= 31 || a == 192 && b == 168)) return null;
        for (int i = 1; i <= 4; i++) {
            String part = m.group(i);
            if (Integer.parseInt(part) > 255 || part.length() > 1 && part.startsWith("0")) return null;
        }
        int port = m.group(5) == null ? 8765 : Integer.parseInt(m.group(5));
        if (port == 0 || port > 65535) return null;
        return a + "." + b + "." + m.group(3) + "." + m.group(4) + ":" + port;
    }

    private final OkHttpClient client;
    // The background state poll has its own slot, so it never swallows a button press.
    private Call pending, poll;
    private boolean closed;
    private Pointer pointer;

    Remote(SocketFactory wifi) {
        client = new OkHttpClient.Builder().socketFactory(new Prompt(wifi)).proxy(Proxy.NO_PROXY)
            .connectTimeout(2500, TimeUnit.MILLISECONDS).callTimeout(4, TimeUnit.SECONDS)
            .readTimeout(3, TimeUnit.SECONDS).writeTimeout(1, TimeUnit.SECONDS)
            // The server closes idle connections after 5 s. Drop them first: a request on a
            // connection the server just closed would fail and is never retried.
            .connectionPool(new ConnectionPool(2, 3, TimeUnit.SECONDS))
            .retryOnConnectionFailure(false).followRedirects(false).followSslRedirects(false).build();
    }

    /**
     * Turns off Nagle's algorithm, as browsers do and OkHttp does not. With it every second small
     * packet waits until the PC confirms the first one, which Windows may delay by 200 ms.
     */
    private static final class Prompt extends SocketFactory {
        private final SocketFactory base;
        Prompt(SocketFactory base) { this.base = base; }
        private static Socket tune(Socket s) throws IOException { s.setTcpNoDelay(true); return s; }
        @Override public Socket createSocket() throws IOException { return tune(base.createSocket()); }
        @Override public Socket createSocket(String h, int p) throws IOException { return tune(base.createSocket(h,p)); }
        @Override public Socket createSocket(String h, int p, InetAddress l, int lp) throws IOException {
            return tune(base.createSocket(h,p,l,lp));
        }
        @Override public Socket createSocket(InetAddress h, int p) throws IOException { return tune(base.createSocket(h,p)); }
        @Override public Socket createSocket(InetAddress h, int p, InetAddress l, int lp) throws IOException {
            return tune(base.createSocket(h,p,l,lp));
        }
    }

    boolean pair(String host, String pin, Result result) {
        if (!pin.matches("[0-9]{6}")) return false;
        return request(host, null, "pair", "{\"pin\":\"" + pin + "\"}", result);
    }

    boolean send(String host, String token, Action action, Result result) {
        return request(host, token, action == null ? "state" : action.path,
            action == null ? null : action.body, result);
    }

    boolean volume(String host, String token, int delta, Result result) {
        return request(host, token, "volume", "{\"delta\":" + Math.max(-100, Math.min(100, delta)) + "}", result);
    }

    private synchronized boolean request(String host, String token, String path, String body, Result result) {
        boolean state = "state".equals(path);
        if (closed || (state ? poll : pending) != null || !host.equals(address(host))) return false;
        Request.Builder req = new Request.Builder().url("http://" + host + "/api/" + path);
        if (token != null) req.header("Authorization", "Bearer " + token);
        if (body != null) req.post(RequestBody.create(body, MediaType.get("application/json")));
        Call started = client.newCall(req.build());
        if (state) poll = started; else pending = started;
        started.enqueue(new Callback() {
            public void onFailure(Call call, IOException e) { finish(call, 0, null); }
            public void onResponse(Call call, Response response) {
                int status = response.code();
                JSONObject object = null;
                try (Response r = response) {
                    if (status == 200) {
                        object = new JSONObject(r.peekBody(8192).string());
                        if (!confirmed(path, object)) status = 0;
                    }
                } catch (Exception e) { status = 0; }
                finish(call, status, object);
            }
            private void finish(Call call, int code, JSONObject data) {
                synchronized (Remote.this) {
                    if (closed) return;
                    if (state) poll = null; else pending = null;
                }
                result.done(code, data);
            }
        });
        return true;
    }

    static boolean confirmed(String path, JSONObject obj) {
        if ("pair".equals(path)) return obj.optString("token").matches("[A-Za-z0-9_-]{16,256}");
        if ("volume".equals(path) || "state".equals(path)) {
            int volume = obj.optInt("volume", -1);
            return volume >= 0 && volume <= 100 && obj.opt("supported") instanceof Boolean
                && obj.opt("muted") instanceof Boolean;
        }
        return Boolean.TRUE.equals(obj.opt("ok"));
    }

    synchronized void close() {
        closed = true;
        if (pending != null) pending.cancel();
        if (poll != null) poll.cancel();
        if (pointer != null) pointer.stop();
        client.connectionPool().evictAll();
    }

    // Moves are streamed like from the phone, without waiting for an answer to each one. A ping
    // now and then measures the link: once its pong is late, new moves are held back and dropped,
    // so a stall never ends in a long replay. Clicks use the same socket, in order.
    interface PointerStatus {
        void changed(boolean ready);
        default void clicked() {}
    }

    synchronized Pointer pointer(String host, String token, PointerStatus listener) {
        if (closed || !host.equals(address(host))) throw new IllegalStateException();
        if (pointer != null) pointer.stop();
        pointer = new Pointer(token, listener);
        pointer.open(client, host);
        return pointer;
    }

    static final class Pointer extends WebSocketListener {
        private final String token;
        private final PointerStatus listener;
        private WebSocket socket;
        private boolean ready, stopped, rejected;
        private static final class Ping {
            final long at;
            final boolean click;
            Ping(long at, boolean click) { this.at = at; this.click = click; }
        }
        static final long LATE = 250, PING_EVERY = 100;
        private long lastPing = -PING_EVERY;
        private final ArrayDeque<Ping> pings = new ArrayDeque<>();

        Pointer(String token, PointerStatus listener) {
            this.token = token;
            this.listener = listener;
        }
        synchronized void open(OkHttpClient client, String host) {
            attach(client.newWebSocket(new Request.Builder().url("ws://" + host + "/ws").build(), this));
        }
        synchronized void attach(WebSocket ws) { socket = ws; }
        @Override public synchronized void onOpen(WebSocket ws, Response r) {
            if (!stopped) ws.send("{\"t\":\"auth\",\"token\":" + JSONObject.quote(token) + "}");
        }
        @Override public synchronized void onMessage(WebSocket ws, String text) {
            if (stopped) return;
            try {
                String type = new JSONObject(text).getString("t");
                if ("hello".equals(type)) {
                    ready = true;
                    listener.changed(true);
                } else if ("pong".equals(type)) {
                    Ping done = pings.poll();
                    if (done != null && done.click && !rejected) listener.clicked();
                    rejected = false;
                } else if ("error".equals(type)) rejected = true; // one command, the link is fine
            } catch (Exception e) { fail(); }
        }
        @Override public void onClosing(WebSocket ws, int code, String reason) { fail(); }
        @Override public void onFailure(WebSocket ws, Throwable e, Response r) { fail(); }
        private synchronized void fail() {
            if (!stopped) {
                stop();
                listener.changed(false);
            }
        }
        synchronized void stop() {
            stopped = true;
            if (socket != null) socket.cancel();
        }
        synchronized boolean healthy(long now) {
            return ready && !stopped && waiting(now) < 2000;
        }
        private long waiting(long now) { return pings.isEmpty() ? 0 : now - pings.peek().at; }
        private boolean transmit(String event, boolean click, long now) {
            boolean ping = click || pings.isEmpty() && now-lastPing >= PING_EVERY;
            if (ping) { pings.add(new Ping(now, click)); lastPing = now; }
            if (socket.send(event) && (!ping || socket.send("{\"t\":\"ping\"}"))) return true;
            fail();
            return false;
        }
        /** A click is refused, not delayed, when the link stalls. */
        synchronized boolean click(Action action, long now) {
            if (!ready || stopped || pings.size() > 3 || waiting(now) > 400) return false;
            return transmit("{\"t\":\"click\",\"button\":\"" + (action == Action.RIGHT ? "right" : "left") + "\"}",
                true, now);
        }
        synchronized boolean move(int x, int y, int wheel, long now) {
            if (!ready || stopped || waiting(now) > LATE || (x == 0 && y == 0 && wheel == 0)) return false;
            return transmit(wheel == 0
                ? "{\"t\":\"move\",\"dx\":" + limit(x, 600) + ",\"dy\":" + limit(y, 600) + "}"
                : "{\"t\":\"scroll\",\"dy\":" + limit(wheel, 1200) + "}", false, now);
        }
        private static int limit(int n, int max) { return Math.min(max, Math.max(-max, n)); }
    }
}
