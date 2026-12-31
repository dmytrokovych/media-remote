package ua.mediaremote.wear;

import static java.lang.Math.*;
import static ua.mediaremote.wear.Remote.Action;

/** Coordinates relative to the centre, radius = 120. One owner per stroke. */
final class Pad {
    interface Sink {
        boolean send(int dx, int dy, int wheel);
    }
    private enum Mode { IDLE, TAP, MOVE, RING, BLOCKED }
    private Mode mode = Mode.IDLE;
    private double startX, startY, x, y, angle, dx, dy, wheel;
    private long downAt, lastRotary = -1000, lastSample;
    private final boolean fallback;
    private final double speed;
    private final Sink sink;
    private boolean edge;

    Pad(boolean fallback, double speed, Sink sink) {
        this.fallback = fallback;
        this.speed = speed;
        this.sink = sink;
    }

    void down(double px, double py, long now) {
        mode = now - lastRotary < 260 ? Mode.BLOCKED : Mode.TAP;
        downAt = now;
        startX = x = px;
        startY = y = py;
        edge = fallback && hypot(px,py) >= 107;
        angle = atan2(py,px);
    }

    void move(double px, double py, long now) {
        if (mode == Mode.IDLE || mode == Mode.BLOCKED) return;
        if (mode == Mode.TAP) {
            double distance = hypot(px-startX, py-startY);
            if (distance < 4) return;
            double radius = hypot(px,py);
            double radial = abs(radius - hypot(startX,startY));
            mode = edge && radius > 98 && radial < .62*distance ? Mode.RING : Mode.MOVE;
        }
        expire(now);
        if (mode == Mode.RING) {
            if (hypot(px,py) < 92) { mode = Mode.BLOCKED; return; }
            double a = atan2(py,px);
            double turn = atan2(sin(a-angle), cos(a-angle));
            if (abs(turn) < .7) wheel += turn*120/toRadians(18);
            angle = a;
        } else {
            double gain = speed * (1.45 + min(hypot(px-x, py-y), 14)*.23);
            dx += (px-x)*gain;
            dy += (py-y)*gain;
        }
        x = px;
        y = py;
        lastSample = now;
    }

    Action up(double px, double py, long now) {
        move(px,py,now);
        boolean tap = mode == Mode.TAP && !edge && now-lastRotary >= 260;
        mode = Mode.IDLE;
        if (!tap) return null;
        long duration = now-downAt;
        if (duration >= 520) return Action.RIGHT;
        return duration <= 300 ? Action.CLICK : null;
    }

    void rotary(float axis, long now) {
        if (!Float.isFinite(axis) || axis == 0) return;
        expire(now);
        // Android reports positive for up. Server dy is positive for down.
        if (mode == Mode.RING) wheel = 0;
        mode = Mode.BLOCKED;
        lastRotary = lastSample = now;
        dx = dy = 0;
        wheel -= axis*120;
    }

    void cancel() {
        mode = Mode.IDLE;
        dx = dy = wheel = 0;
    }

    private void expire(long now) {
        if (now-lastSample > 85) dx = dy = wheel = 0;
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
