package ua.mediaremote.wear;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.*;
import javax.net.SocketFactory;
import org.json.JSONObject;
import static ua.mediaremote.wear.Remote.Action;

/** Plain-JVM checks, run by build.sh with -ea. Pass HOST:PORT PIN to also drive a --dummy server. */
public final class Tests {
    public static void main(String[] args) throws Exception {
        boolean on = false;
        assert on = true;
        if (!on) throw new IllegalStateException("run with -ea");
        addresses();
        confirmations();
        taps();
        moves();
        rotary();
        ring();
        gestures();
        everyday();
        link();
        air();
        System.out.println("Unit tests passed");
        if (args.length == 2) {
            live(args[0], args[1]);
            System.out.println("Live server tests passed");
            System.exit(0); // do not wait for OkHttp's idle threads
        }
    }

    static void eq(Object want, Object got) {
        if (want == null ? got != null : !want.equals(got)) throw new AssertionError("want " + want + ", got " + got);
    }

    // -- Remote ---------------------------------------------------------------------------

    static void addresses() {
        eq("192.168.0.5:8765", Remote.address(" 192.168.0.5 "));
        eq("10.0.2.2:9000", Remote.address("http://10.0.2.2:9000/"));
        eq("172.31.1.1:8765", Remote.address("172.31.1.1"));
        for (String bad : new String[]{"", "8.8.8.8", "127.0.0.1", "172.32.0.1", "192.168.0.256", "192.168.01.5",
                "192.168.0.5:0", "192.168.0.5:65536", "192.168.0", "pc.local", "https://192.168.0.5",
                "192.168.0.5@evil.example", "192.168.0.5/x"}) eq(null, Remote.address(bad));
    }

    static void confirmations() {
        assert Remote.confirmed("pair", new JSONObject("{\"token\":\"abcdefghijklmnop\"}"));
        assert !Remote.confirmed("pair", new JSONObject("{\"token\":\"x\"}"));
        assert Remote.confirmed("media/next", new JSONObject("{\"ok\":true}"));
        assert !Remote.confirmed("media/next", new JSONObject("{\"ok\":\"true\"}"));
        assert Remote.confirmed("state", new JSONObject("{\"volume\":5,\"muted\":false,\"supported\":true}"));
        assert !Remote.confirmed("volume", new JSONObject("{\"ok\":true}"));
    }

    // -- Pad ------------------------------------------------------------------------------

    static final class Rig implements Pad.Sink {
        int x, y, wheel, sends;
        boolean open = true;
        final Pad pad;
        Rig(boolean ring, double speed, double scroll) { pad = new Pad(ring, speed, scroll, this); }
        Rig() { this(false, 1, 1); }
        public boolean send(int dx, int dy, int w) {
            if (!open) return false;
            x += dx; y += dy; wheel += w; sends++;
            return true;
        }
        void still() { eq(0, x); eq(0, y); eq(0, wheel); }
    }

    static void taps() {
        Rig r = new Rig();
        r.pad.down(0, 0, 1000);
        r.pad.move(3, 2, 1040);                     // finger wobble
        eq(null, r.pad.held(1060));
        eq(Action.CLICK, r.pad.up(3, 2, 1080));
        r.pad.flush(1090);
        r.still();

        r.pad.down(0, 0, 2000);                     // hold: right click once, then nothing on release
        eq(null, r.pad.held(2500));
        eq(Action.RIGHT, r.pad.held(2560));
        eq(null, r.pad.held(2600));
        r.pad.move(60, 0, 2650);
        eq(null, r.pad.up(60, 0, 2700));
        r.pad.flush(2705);
        r.still();

        r.pad.down(0, 0, 3000);                     // drag, even back to the start, is not a click
        r.pad.move(30, 0, 3050);
        eq(null, r.pad.held(3700));
        eq(null, r.pad.up(0, 0, 3750));

        r.pad.down(0, 0, 5000);                     // cancelled stroke
        r.pad.cancel();
        eq(null, r.pad.held(5600));
        eq(null, r.pad.up(0, 0, 5601));
        eq(null, r.pad.up(0, 0, 5700));             // stray up
    }

    static void moves() {
        Rig r = new Rig();
        r.pad.down(0, 0, 1000);
        r.pad.move(7, 0, 1016);
        r.pad.flush(1017);
        assert r.x >= 1 && r.x < 5 : "no jump when leaving the tap zone: " + r.x;
        for (int i = 1; i <= 10; i++) { r.pad.move(7+i*4, 0, 1016+i*16); r.pad.flush(1017+i*16); }
        assert r.x > 60 && r.y == 0 : r.x;

        Rig fast = new Rig(false, 2, 1), slow = new Rig(false, .5, 1);
        for (Rig s : new Rig[]{fast, slow}) {
            s.pad.down(0, 0, 1000); s.pad.move(0, -40, 1016); s.pad.flush(1017);
        }
        assert fast.y < 3*slow.y && slow.y < 0;

        int[] swipe = new int[2];                   // the same swipe at 60 and 120 samples a second
        for (int k = 0; k < 2; k++) {
            Rig s = new Rig();
            int n = 12*(k+1);
            s.pad.down(-90, 0, 1000);
            for (int i = 1; i <= n; i++) { s.pad.move(-90+180.0*i/n, 0, 1000+192*i/n); s.pad.flush(1000+192*i/n); }
            swipe[k] = s.x;
        }
        assert swipe[0] > 700 && Math.abs(swipe[0]-swipe[1]) < swipe[0]/8 : swipe[0] + " " + swipe[1];
        Rig aim = new Rig();                        // slow aiming stays precise
        aim.pad.down(0, 0, 1000);
        for (int i = 1; i <= 100; i++) { aim.pad.move(i*.2, 0, 1000+i*16); aim.pad.flush(1000+i*16); }
        assert aim.x > 14 && aim.x < 28 : aim.x;

        Rig stall = new Rig();                      // movement gathered during a stall is dropped
        stall.open = false;
        stall.pad.down(0, 0, 1000); stall.pad.move(50, 0, 1016); stall.pad.flush(1017);
        stall.open = true;
        stall.pad.flush(1016+Pad.MOVE_TTL+1);
        stall.still();
    }

    /** The link as the phone uses it: moves flow, a late pong stops them, a click never waits in line. */
    static void link() {
        List<String> sent = new ArrayList<>();
        okhttp3.WebSocket ws = new okhttp3.WebSocket() {
            public okhttp3.Request request() { return null; }
            public long queueSize() { return 0; }
            public boolean send(String s) { sent.add(s); return true; }
            public boolean send(okio.ByteString b) { return false; }
            public boolean close(int code, String reason) { return true; }
            public void cancel() {}
        };
        int[] clicks = {0};
        Remote.Pointer p = new Remote.Pointer("t", new Remote.PointerStatus() {
            public void changed(boolean ready) {}
            public void clicked() { clicks[0]++; }
        });
        p.attach(ws);
        assert !p.move(1, 0, 0, 1000) : "not greeted yet";
        p.onMessage(ws, "{\"t\":\"hello\"}");
        for (int i = 0; i <= 15; i++) assert p.move(1, 0, 0, 1000+i*16);
        eq(17, sent.size());                        // 16 moves, a single ping
        assert !p.move(1, 0, 0, 1000+Remote.Pointer.LATE+1) : "a stalled link takes no moves";
        assert p.click(Action.CLICK, 1300);
        assert !p.click(Action.CLICK, 1401) : "nor late clicks";
        assert p.healthy(2900) && !p.healthy(3001);
        p.onMessage(ws, "{\"t\":\"pong\"}");
        eq(0, clicks[0]);
        p.onMessage(ws, "{\"t\":\"pong\"}");
        eq(1, clicks[0]);
        assert p.move(1, 0, 0, 1500);
    }

    static void rotary() {
        Rig r = new Rig();
        r.pad.rotary(-1, 120, 1000);                     // clockwise: Android gives a negative axis, page goes down
        r.pad.flush(1010);
        eq(120, r.wheel);
        r.pad.flush(1020);
        eq(120, r.wheel);                           // once
        r.pad.rotary(1, 120, 1100); r.pad.flush(1110);
        eq(0, r.wheel);
        r.pad.rotary(Float.NaN, 120, 1120); r.pad.rotary(0, 120, 1130); r.pad.flush(1140);
        eq(0, r.wheel);

        r.pad.down(110, 0, 1200);                   // touch right after a turn is the bezel, not a click
        r.pad.move(100, 40, 1230);
        eq(null, r.pad.held(1900));
        eq(null, r.pad.up(100, 40, 1240));
        r.pad.flush(1241);
        eq(0, r.x);

        r.pad.down(112, 0, 3000);                   // touch that begins on the bezel, before its event
        r.pad.move(111, 12, 3020); r.pad.flush(3021);
        eq(0, r.x); eq(0, r.y);
        r.pad.rotary(-1, 120, 3030);
        r.pad.move(100, 40, 3050); r.pad.flush(3051);
        eq(0, r.x); eq(0, r.y); eq(120, r.wheel);
        eq(null, r.pad.up(100, 40, 3500));

        Rig busy = new Rig();                       // steps survive a slow acknowledgement, in one message
        busy.open = false;
        busy.pad.rotary(-1, 120, 1000); busy.pad.flush(1001);
        busy.pad.rotary(-1, 120, 1150); busy.pad.flush(1151);
        busy.open = true;
        busy.pad.flush(1300);
        eq(240, busy.wheel); eq(1, busy.sends);
        busy.open = false;                          // but not a lost link
        busy.pad.rotary(-1, 120, 2000); busy.pad.flush(2001);
        busy.open = true;
        busy.pad.flush(2000+Pad.WHEEL_TTL+1);
        eq(240, busy.wheel);

        eq(120.0, Pad.notch(0)); eq(120.0, Pad.notch(Float.NaN)); eq(120.0, Pad.notch(99));
        eq(240.0, Pad.notch(.791f));                // the emulator: 1 degree is 0.0138
        assert Math.abs(Pad.notch(24/(2*(float)Math.PI))-120) < .01;   // 24 whole steps per turn
        Rig fine = new Rig();                       // tiny steps add up without rounding loss
        for (int i = 0; i < 100; i++) { fine.pad.rotary(-.0138f, 240, 1000+i*10); fine.pad.flush(1001+i*10); }
        assert Math.abs(fine.wheel-331) <= 1 : fine.wheel;

        Rig half = new Rig(false, 1, .5);
        half.pad.rotary(-1, 120, 1000); half.pad.flush(1001);
        eq(60, half.wheel);
    }

    static void ring() {
        Rig r = new Rig(true, 1, 1);
        r.pad.down(112, 0, 1000);
        for (int deg = 3; deg <= 90; deg += 3) {
            double a = Math.toRadians(deg);
            r.pad.move(112*Math.cos(a), 112*Math.sin(a), 1000+deg*5);
            r.pad.flush(1001+deg*5);
        }
        eq(null, r.pad.up(0, 112, 1460));
        assert r.wheel > 500 && r.wheel <= 610 && r.x == 0 && r.y == 0 : r.wheel;

        r = new Rig(true, 1, 1);                    // inward from the rim is a normal drag
        r.pad.down(112, 0, 1000); r.pad.move(80, 0, 1016); r.pad.flush(1017);
        assert r.x < 0 && r.wheel == 0;

        r = new Rig(true, 1, 1);                    // a real bezel event wins over the touch ring
        r.pad.down(112, 0, 1000); r.pad.move(108, 30, 1016);
        r.pad.rotary(-1, 120, 1018); r.pad.move(90, 66, 1030); r.pad.flush(1031);
        eq(120, r.wheel);
    }

    // -- Motion: synthetic, 50 Hz. Real wrists are not simulated by this. --------------------

    static final class Wrist {
        final Motion m = new Motion();
        final List<Action> seen = new ArrayList<>();
        long t = 1000;
        void go(int n, double ax, double ay, double az, double gx, double gy, double gz) {
            for (int i = 0; i < n; i++) {
                Action a = m.sample(t += 20, (float)ax, (float)ay, (float)(9.81+az), (float)gx, (float)gy, (float)gz);
                if (a != null) seen.add(a);
            }
        }
        Wrist rest() { go(110, 0, 0, 0, 0, 0, 0); return this; }
        void expect(Action... want) { eq(java.util.Arrays.asList(want), seen); }
    }

    static void gestures() {
        for (int s : new int[]{1, -1}) {
            Wrist w = new Wrist().rest();
            assert w.m.calibrated();
            w.go(4, 11*s, 0, 0, 0, 0, 0); w.go(3, -7*s, 0, 0, 0, 0, 0);
            w.rest();
            w.expect(s > 0 ? Action.NEXT : Action.PREV);

            w = new Wrist().rest();
            w.go(12, 0, 0, 0, 3*s, 0, 0);
            w.expect(s > 0 ? Action.UP : Action.DOWN);
            w.go(12, 0, 0, 0, -3*s, 0, 0);          // the way back is swallowed by the cooldown
            w.rest();
            w.expect(s > 0 ? Action.UP : Action.DOWN);
        }
        Wrist w = new Wrist().rest();
        w.go(3, 0, 0, 13, 0, 0, 0); w.go(6, 0, 0, 0, 0, 0, 0); w.go(3, 0, 0, 13, 0, 0, 0);
        w.rest();
        w.expect(Action.PLAY);
    }

    static void everyday() {
        Wrist w = new Wrist();                      // never still: never armed
        w.go(300, 11, 0, 0, 1, 0, 0);
        assert !w.m.calibrated();
        w.expect();
        w = new Wrist().rest(); w.go(3, 0, 0, 13, 0, 0, 0); w.rest(); w.expect();     // one knock
        w = new Wrist().rest(); w.go(40, 7, 0, -3, 0, 0, 0); w.rest(); w.expect();    // sustained tilt
        w = new Wrist().rest(); w.go(20, 0, 0, 0, 2, 2, 2); w.rest(); w.expect();     // raising the arm
        w = new Wrist().rest(); w.go(60, 0, 0, 0, .5, 0, 0); w.expect();              // slow turn
        java.util.Random random = new java.util.Random(8);
        w = new Wrist().rest();                     // walking-like sway
        for (int i = 0; i < 3000; i++) {
            double p = i*.02*2*Math.PI;
            w.go(1, 2.5*Math.sin(p)+random.nextGaussian()*.4, 1.5*Math.cos(p), 3*Math.sin(2*p),
                .8*Math.sin(p), 1.2*Math.cos(p), .7*Math.sin(p));
        }
        w.expect();
    }

    /** A forearm in the room: x = forward to the PC, y = left, z = up. Turns are about room axes. */
    static final class Arm {
        double[] X, Y, Z;                           // the watch axes, in room coordinates
        final Rig r = new Rig();
        final Motion.Air air;
        final int hand;
        long t = 1000;
        Arm(double speed, boolean flipped, double rollDegrees) {
            hand = flipped ? -1 : 1;
            X = new double[]{hand, 0, 0}; Y = new double[]{0, hand, 0}; Z = new double[]{0, 0, 1};
            air = new Motion.Air(speed, flipped);
            turn(new double[]{1, 0, 0}, Math.toRadians(rollDegrees));
            go(20, new double[3], false);
            r.still();
        }
        static double dot(double[] a, double[] b) { return a[0]*b[0]+a[1]*b[1]+a[2]*b[2]; }
        double[] spin(double[] v, double[] k, double a) {
            double c = Math.cos(a), s = Math.sin(a), d = dot(k, v)*(1-c);
            return new double[]{v[0]*c+(k[1]*v[2]-k[2]*v[1])*s+k[0]*d, v[1]*c+(k[2]*v[0]-k[0]*v[2])*s+k[1]*d,
                v[2]*c+(k[0]*v[1]-k[1]*v[0])*s+k[2]*d};
        }
        void turn(double[] axis, double a) { X = spin(X, axis, a); Y = spin(Y, axis, a); Z = spin(Z, axis, a); }
        /** w: angular velocity in room coordinates, rad/s. */
        Arm go(int samples, double[] w, boolean frozen) {
            double n = Math.sqrt(dot(w, w));
            for (int i = 0; i < samples; i++) {
                if (n > 0) turn(new double[]{w[0]/n, w[1]/n, w[2]/n}, n*.02);
                air.accelerometer(9.81*X[2], 9.81*Y[2], 9.81*Z[2]);
                air.gyroscope(t += 20, dot(w, X), dot(w, Y), dot(w, Z), frozen);
                air.flush(r);
            }
            return this;
        }
        Arm go(int samples, double x, double y, double z) { return go(samples, new double[]{x, y, z}, false); }
    }

    static void air() {
        for (boolean flipped : new boolean[]{false, true})
            for (int roll : new int[]{0, 45, 90, -60}) {           // watch up, tilted, sideways
                Arm a = new Arm(1, flipped, roll);
                a.go(20, 0, 0, -1);                                // turn the arm to the right
                assert a.r.x > 300 && Math.abs(a.r.y) < a.r.x/10 : flipped+" "+roll+" "+a.r.x+" "+a.r.y;
                a = new Arm(1, flipped, roll);
                a.go(20, 0, -1, 0);                                // raise the hand
                assert a.r.y < -300 && Math.abs(a.r.x) < -a.r.y/10 : flipped+" "+roll+" "+a.r.x+" "+a.r.y;
                a = new Arm(1, flipped, roll);
                a.go(20, 2, 0, 0);                                 // roll the wrist only
                assert Math.abs(a.r.x)+Math.abs(a.r.y) < 25 : a.r.x+" "+a.r.y;
            }
        new Arm(1, false, 0).go(100, .01, .01, .01).r.still();     // tremor and drift
        Arm tap = new Arm(1, false, 0);
        tap.go(10, new double[]{0, 2, 2}, true);                   // shaken by a finger
        tap.r.still();
        Arm down = new Arm(1, false, 0);
        down.go(75, 0, 1, 0);                                      // lower the arm: 86 degrees
        int x = down.r.x, y = down.r.y;
        down.go(20, 0, 0, 1);
        eq(x, down.r.x); eq(y, down.r.y);
        Arm stall = new Arm(1, false, 0);
        stall.r.open = false; stall.go(150, 0, 0, -2);
        stall.r.open = true; stall.air.flush(stall.r);
        assert stall.r.x <= 500 : "a stall must not fling the cursor";
        Arm fast = new Arm(2, false, 0).go(20, 0, 0, -1), slow = new Arm(1, false, 0).go(20, 0, 0, -1);
        assert Math.abs(fast.r.x-2*slow.r.x) < 5;
    }

    // -- Live -------------------------------------------------------------------------------

    static JSONObject call(int want, java.util.function.Function<Remote.Result, Boolean> start) throws Exception {
        BlockingQueue<Object[]> answers = new LinkedBlockingQueue<>();
        assert start.apply((code, data) -> answers.add(new Object[]{code, data}));
        Object[] a = answers.poll(6, TimeUnit.SECONDS);
        assert a != null : "no answer";
        eq(want, a[0]);
        return (JSONObject) a[1];
    }

    static void live(String host, String pin) throws Exception {
        Remote r = new Remote(SocketFactory.getDefault());
        call(401, done -> r.pair(host, pin.equals("000000") ? "000001" : "000000", done));
        String token = call(200, done -> r.pair(host, pin, done)).getString("token");
        call(401, done -> r.send(host, "not-the-right-token", null, done));
        call(200, done -> r.send(host, token, null, done));
        Thread.sleep(6200);                         // the server has closed its idle connection by now
        call(200, done -> r.send(host, token, null, done));

        // A poll in flight must not swallow a button.
        CountDownLatch polled = new CountDownLatch(1);
        assert r.send(host, token, null, (c, d) -> polled.countDown());
        int volume = call(200, done -> r.send(host, token, Action.UP, done)).getInt("volume");
        assert polled.await(5, TimeUnit.SECONDS);
        eq(volume-4, call(200, done -> r.send(host, token, Action.DOWN, done)).getInt("volume"));
        for (Action a : new Action[]{Action.PLAY, Action.NEXT, Action.PREV, Action.FORWARD, Action.BACK, Action.FULL,
                Action.TAB_PREV, Action.TAB_NEXT, Action.TAB_CLOSE, Action.TAB_RESTORE, Action.PAGE_BACK, Action.PAGE_FORWARD})
            call(200, done -> r.send(host, token, a, done));

        BlockingQueue<String> events = new LinkedBlockingQueue<>();
        Remote.PointerStatus listener = new Remote.PointerStatus() {
            public void changed(boolean ready) { events.add(ready ? "ready" : "lost"); }
            public void clicked() { events.add("clicked"); }
        };
        Remote.Pointer p = r.pointer(host, token, listener);
        eq("ready", events.poll(5, TimeUnit.SECONDS));
        assert p.move(11, -7, 0, now());
        for (int i = 0; i < 20; i++) assert p.move(1, 1, 0, now()) : "moves are streamed";
        assert p.click(Action.CLICK, now()) : "a click may follow a move at once";
        eq("clicked", events.poll(5, TimeUnit.SECONDS));
        assert p.move(0, 0, 120, now());
        assert p.click(Action.RIGHT, now());
        eq("clicked", events.poll(5, TimeUnit.SECONDS));
        Remote.Pointer second = r.pointer(host, token, listener);   // replaces the first
        eq("ready", events.poll(5, TimeUnit.SECONDS));
        assert !p.move(99, 99, 0, now()) && !p.click(Action.CLICK, now()) : "old session is dead";
        second.stop();
        r.pointer(host, "not-the-right-token", listener);
        eq("lost", events.poll(5, TimeUnit.SECONDS));
        r.close();
        assert !r.send(host, token, null, (c, d) -> {}) : "closed";
    }
    static long now() { return System.nanoTime()/1000000; }
}
