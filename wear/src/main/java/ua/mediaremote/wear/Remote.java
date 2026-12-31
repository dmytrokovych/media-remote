package ua.mediaremote.wear;

import java.io.IOException;
import java.net.Proxy;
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
    private Call pending;
    private boolean closed;
    private Pointer pointer;

    Remote(SocketFactory wifi) {
        client = new OkHttpClient.Builder().socketFactory(wifi).proxy(Proxy.NO_PROXY)
            .connectTimeout(1500, TimeUnit.MILLISECONDS).callTimeout(2600, TimeUnit.MILLISECONDS)
            .readTimeout(2, TimeUnit.SECONDS).writeTimeout(1, TimeUnit.SECONDS)
            .retryOnConnectionFailure(false).followRedirects(false).followSslRedirects(false).build();
    }

    boolean pair(String host, String pin, Result result) {
        if (!pin.matches("[0-9]{6}")) return false;
        return request(host, null, "pair", "{\"pin\":\"" + pin + "\"}", result);
    }

    boolean send(String host, String token, Action action, Result result) {
        return request(host, token, action == null ? "state" : action.path,
            action == null ? null : action.body, result);
    }

    private synchronized boolean request(String host, String token, String path, String body, Result result) {
        if (closed || pending != null || !host.equals(address(host))) return false;
        Request.Builder req = new Request.Builder().url("http://" + host + "/api/" + path);
        if (token != null) req.header("Authorization", "Bearer " + token);
        if (body != null) req.post(RequestBody.create(body, MediaType.get("application/json")));
        pending = client.newCall(req.build());
        pending.enqueue(new Callback() {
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
                    if (closed || pending != call) return;
                    pending = null;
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
        if (pointer != null) pointer.stop();
        client.connectionPool().evictAll();
    }

    // One move at a time. The server processes WS messages in order, so pong
    // releases the gate. Late samples are lost, including while reconnecting.
    interface PointerStatus { void changed(boolean ready); }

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
        private boolean ready, stopped;
        private long waitingSince;

        Pointer(String token, PointerStatus listener) {
            this.token = token;
            this.listener = listener;
        }
        synchronized void open(OkHttpClient client, String host) {
            socket = client.newWebSocket(new Request.Builder().url("ws://" + host + "/ws").build(), this);
        }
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
                    waitingSince = 0;
                } else if ("error".equals(type)) fail();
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
            socket.cancel();
        }
        synchronized boolean healthy(long now) {
            return ready && !stopped && (waitingSince == 0 || now - waitingSince < 600);
        }
        synchronized boolean move(int x, int y, int wheel, long now) {
            if (!healthy(now) || waitingSince != 0 || (x == 0 && y == 0 && wheel == 0)) return false;
            waitingSince = now;
            String event = wheel == 0
                ? "{\"t\":\"move\",\"dx\":" + limit(x) + ",\"dy\":" + limit(y) + "}"
                : "{\"t\":\"scroll\",\"dy\":" + Math.max(-480, Math.min(480, wheel)) + "}";
            if (socket.send(event)
                && socket.send("{\"t\":\"ping\"}")) return true;
            fail();
            return false;
        }
        private static int limit(int n) { return Math.min(140, Math.max(-140, n)); }
    }
}
