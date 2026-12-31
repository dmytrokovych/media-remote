package ua.mediaremote.wear;

import static java.lang.Math.*;
import static ua.mediaremote.wear.Remote.Action;

/** Device coordinates: X across the face, Z out of the screen. Times in ms. */
final class Motion {
    private enum Phase { STILL, READY, FLICK, ROLL, SHAKE }
    private Phase phase = Phase.STILL;
    private long last, quietSince, cooldown, start;
    private float baseX, baseY, baseZ, bias, integral;
    private int count, direction;
    private boolean released;

    boolean calibrated() { return phase != Phase.STILL; }

    private Action rest(long time, Action result) {
        phase = Phase.STILL;
        cooldown = time + (result == null ? 180 : 850);
        quietSince = 0;
        count = 0;
        integral = 0;
        released = false;
        return result;
    }

    // One fresh accelerometer + gyro sample per tick, never integrate over gaps.
    Action sample(long time, float ax, float ay, float az, float gx, float gy, float gz) {
        long dt = time - last;
        last = time;
        if (time < cooldown) return null;
        if (dt <= 0 || dt > 100 && count > 0) return rest(time, null);
        float speed = (float) sqrt(gx*gx + gy*gy + gz*gz);
        if (phase == Phase.STILL) {
            double gravity = sqrt(ax*ax + ay*ay + az*az);
            if (speed > .24 || abs(gravity - 9.81) > .85 ||
                (count > 0 && (abs(ax-baseX) + abs(ay-baseY) + abs(az-baseZ) > 1.25))) {
                count = 0;
                return null;
            }
            if (count++ == 0) quietSince = time;
            baseX += (ax-baseX)/count;
            baseY += (ay-baseY)/count;
            baseZ += (az-baseZ)/count;
            bias += (gx-bias)/count;
            if (count >= 14 && time - quietSince >= 550) phase = Phase.READY;
            return null;
        }

        float x = ax-baseX, y = ay-baseY, z = az-baseZ, roll = gx-bias;
        if (speed > 8 || abs(y) > 9 || abs(x) > 25 || abs(z) > 28) return rest(time, null);
        if (phase == Phase.READY) {
            start = time;
            if (abs(z) > 10 && abs(z) > 1.6*abs(x) && speed < 3) {
                phase = Phase.SHAKE;
                direction = z > 0 ? 1 : -1;
                return null;
            }
            if (abs(x) > 5.5 && abs(x) > 1.6*(abs(y)+abs(z)) && speed < 2.4) {
                phase = Phase.FLICK;
                direction = x > 0 ? 1 : -1;
            } else if (abs(roll) > 1.8 && abs(roll) > 2*(abs(gy)+abs(gz)) && abs(x) < 3) {
                phase = Phase.ROLL;
                direction = roll > 0 ? 1 : -1;
            } else {
                if (speed > 1.8 || abs(x)+abs(y)+abs(z) > 7) return rest(time, null);
                return null;
            }
        }
        long age = time - start;
        if (phase == Phase.SHAKE) {
            if (age > 550 || abs(x) > 6 || speed > 3.5) return rest(time, null);
            if (abs(z) < 3) released = true;
            if (z*direction > 10 && released && age >= 170) return rest(time, Action.PLAY);
        } else if (phase == Phase.FLICK) {
            if (age > 210 || speed > 2.5 || abs(y)+abs(z) > 6) return rest(time, null);
            if (direction*x > 3) integral += abs(x)*min(dt, 30)/1000f;
            // Deliberate impulse followed by braking, not a sustained tilt.
            if (age >= 45 && integral > .32 && direction*x < -3)
                return rest(time, direction > 0 ? Action.NEXT : Action.PREV);
        } else if (phase == Phase.ROLL) {
            if (age > 380 || abs(gy)+abs(gz) > 1.6 || abs(x) > 4) return rest(time, null);
            integral += direction*roll*min(dt, 30)/1000f;
            if (age >= 90 && integral > .50)
                return rest(time, direction > 0 ? Action.UP : Action.DOWN);
        }
        return null;
    }

    /**
     * Points with the forearm, like a torch: turning the arm moves the cursor sideways, raising the
     * hand moves it up. Rolling the wrist does nothing. Gravity tells which way is up, so it does
     * not matter whether the watch faces the ceiling or the side.
     */
    static final class Air {
        private static final double STILL = .02, MAX = 500;
        private final double speed;
        private final int hand;                     // +1: device X points to the hand, -1: to the elbow
        private double ux, uy, uz;                  // up, in device coordinates
        private double bx, by, bz, vx, vy, dx, dy;
        private boolean level;
        private long last;

        Air(double speed, boolean flipped) {
            this.speed = speed;
            hand = flipped ? -1 : 1;
        }

        void accelerometer(double ax, double ay, double az) {
            double n = sqrt(ax*ax + ay*ay + az*az);
            if (n < 7 || n > 13) return;            // the arm is accelerating, not showing gravity
            double k = level ? .03 : 1;
            ux += k*(ax/n-ux); uy += k*(ay/n-uy); uz += k*(az/n-uz);
            level = true;
        }

        /** Frozen while a finger touches the watch: a tap shakes it and must not move the cursor. */
        void gyroscope(long time, double gx, double gy, double gz, boolean frozen) {
            long gap = time - last;
            last = time;
            if (gap <= 0 || gap > 90 || !level) { stop(); return; }
            double dt = gap/1000.;
            double wx = gx-bx, wy = gy-by, wz = gz-bz;
            if (sqrt(wx*wx + wy*wy + wz*wz) < .04) { bx += .02*wx; by += .02*wy; bz += .02*wz; }
            // Keep "up" fixed in the room while the watch turns.
            double nx = ux-(wy*uz-wz*uy)*dt, ny = uy-(wz*ux-wx*uz)*dt, nz = uz-(wx*uy-wy*ux)*dt;
            double n = sqrt(nx*nx + ny*ny + nz*nz);
            ux = nx/n; uy = ny/n; uz = nz/n;
            double flat = hypot(uy, uz);
            if (frozen || flat < .4) { stop(); return; }   // also when the arm hangs down
            double right = -(wy*uy + wz*uz)/flat, down = hand*(wy*uz - wz*uy)/flat;
            double rate = hypot(right, down);
            double keep = rate <= STILL ? 0 : (rate-STILL)/rate;
            double follow = min(.85, .25 + .6*rate);       // steady when slow, immediate when fast
            vx += follow*(right*keep-vx);
            vy += follow*(down*keep-vy);
            double pixels = speed*(900 + 1700*min(1, rate/1.5))*dt;
            dx = max(-MAX, min(MAX, dx + vx*pixels));
            dy = max(-MAX, min(MAX, dy + vy*pixels));
        }

        private void stop() { vx = vy = dx = dy = 0; }

        // Samples between two acknowledgements add up, but bounded, so a stall cannot fling the cursor.
        void flush(Pad.Sink sink) {
            int sx = (int)round(dx), sy = (int)round(dy);
            if ((sx != 0 || sy != 0) && sink.send(sx, sy, 0)) { dx -= sx; dy -= sy; }
        }
    }
}
