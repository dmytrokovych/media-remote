package ua.mediaremote.wear;

import static java.lang.Math.*;
import static ua.mediaremote.wear.Remote.Action;

/** Coordinates relative to the centre, radius = 120. One owner per stroke. */
final class Pad {
    interface Sink {
        boolean send(int dx, int dy, int wheel);
    }
    private enum Mode { IDLE, TAP, MOVE, RING, BLOCKED }
    // 120 units = the radius. Fingers wobble on a small screen, so a tap may drift by SLOP.
    private static final double SLOP = 6, RIM_SLOP = 16, RIM = 107;
    static final long TAP_MS = 450, HOLD_MS = 550, ROTARY_GUARD_MS = 260, MOVE_TTL = 150, WHEEL_TTL = 400;
    private Mode mode = Mode.IDLE;
    private double startX, startY, x, y, angle, dx, dy, wheel;
    private double pace; // smoothed finger speed, units per ms
    private long sampleAt;
    private long downAt, lastRotary = -1000, lastMove, lastWheel;
    private final boolean fallback;
    private final double speed, scroll;
    private final Sink sink;
    private boolean edge, rim;

    Pad(boolean fallback, double speed, double scroll, Sink sink) {
        this.fallback = fallback;
        this.speed = speed;
        this.scroll = scroll;
        this.sink = sink;
    }

    void down(double px, double py, long now) {
        mode = now - lastRotary < ROTARY_GUARD_MS ? Mode.BLOCKED : Mode.TAP;
        downAt = now;
        startX = x = px;
        startY = y = py;
        rim = hypot(px,py) >= RIM;
        edge = fallback && rim;
        angle = atan2(py,px);
        pace = 0;
        sampleAt = now;
    }

    void move(double px, double py, long now) {
        if (mode == Mode.IDLE || mode == Mode.BLOCKED) return;
        double way = hypot(px-x, py-y);
        if (mode == Mode.TAP) {
            double distance = hypot(px-startX, py-startY);
            if (distance < SLOP) return;
            double radius = hypot(px,py);
            boolean along = radius > 98 && abs(radius - hypot(startX,startY)) < .62*distance;
            // Sliding along the rim is probably the start of a bezel turn: wait for its event.
            if (rim && !edge && along && distance < RIM_SLOP) return;
            mode = edge && along ? Mode.RING : Mode.MOVE;
            if (mode == Mode.MOVE) {
                // Continue from the slop boundary so the cursor does not jump.
                double slop = rim && !edge && along ? RIM_SLOP : SLOP;
                x = startX + (px-startX)*slop/distance;
                y = startY + (py-startY)*slop/distance;
            }
        }
        expire(now);
        if (mode == Mode.RING) {
            if (hypot(px,py) < 92) { mode = Mode.BLOCKED; return; }
            double a = atan2(py,px);
            double turn = atan2(sin(a-angle), cos(a-angle));
            if (abs(turn) < .7) wheel += scroll*turn*120/toRadians(18);
            angle = a;
            lastWheel = now;
        } else {
            // By speed, not by distance per sample: the result must not depend on how often the
            // screen reports. Slow is precise, one quick swipe crosses most of the desktop.
            pace += (way/max(4, min(now-sampleAt, 50)) - pace)*.5;
            double gain = speed * (1.4 + 5*min(pace/1.1, 1));
            dx += (px-x)*gain;
            dy += (py-y)*gain;
            lastMove = now;
            sampleAt = now;
        }
        x = px;
        y = py;
    }

    Action up(double px, double py, long now) {
        move(px,py,now);
        boolean tap = mode == Mode.TAP && !edge && now-lastRotary >= ROTARY_GUARD_MS;
        mode = Mode.IDLE;
        return tap && now-downAt <= TAP_MS ? Action.CLICK : null;
    }

    /** Fires once while the finger is still down, so the vibration tells when to let go. */
    Action held(long now) {
        if (mode != Mode.TAP || edge || now-downAt < HOLD_MS) return null;
        mode = Mode.BLOCKED;
        return Action.RIGHT;
    }

    /**
     * Wheel units for one AXIS_SCROLL unit. Resolution is axis units per radian; 15 degrees (one
     * Galaxy bezel step) should be one wheel notch, 120. The bounds keep a device that reports
     * whole steps as 1.0 usable even if its resolution is missing or wrong.
     */
    static double notch(float resolution) {
        if (!(resolution > 0)) return 120;
        return max(120, min(240, 120*24/(2*PI)/resolution));
    }

    void rotary(float axis, double notch, long now) {
        if (!Float.isFinite(axis) || axis == 0) return;
        expire(now);
        // Android reports positive for up. Server dy is positive for down.
        if (mode == Mode.RING) wheel = 0;
        mode = Mode.BLOCKED;
        lastRotary = lastWheel = now;
        dx = dy = 0;
        wheel -= scroll*axis*notch;
    }

    void cancel() {
        mode = Mode.IDLE;
        dx = dy = wheel = 0;
    }

    private void expire(long now) {
        // A bezel step is one event, so it may wait longer for a slow link than a cursor sample.
        if (now-lastMove > MOVE_TTL) dx = dy = 0;
        if (now-lastWheel > WHEEL_TTL) wheel = 0;
    }

    // One bounded delta per frame. Never carry movement past a stalled link.
    void flush(long now) {
        expire(now);
        int sx = (int)round(dx), sy = (int)round(dy), sw = (int)round(wheel);
        if (sx == 0 && sy == 0 && sw == 0) return;
        if (sink.send(sx,sy,sw)) {
            dx -= sx;
            dy -= sy;
            wheel -= sw;
        }
    }
}
