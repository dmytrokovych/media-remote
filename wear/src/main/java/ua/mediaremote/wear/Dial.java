package ua.mediaremote.wear;

import android.content.Context;
import android.graphics.*;
import android.graphics.drawable.*;
import android.text.TextUtils;
import android.util.TypedValue;
import android.view.*;
import android.widget.*;

/** Coordinates are proportional to a 240-unit round watch face. */
final class Dial extends FrameLayout {
    // The palette of the phone remote on true black, which an OLED watch shows as unlit glass.
    static final int ACCENT = 0xfff2a65a, WHITE = 0xfff6f2ec, SOFT = 0xffb8afa3,
        INK = 0xff1d1208, PANEL = 0xff212127, TINT = 0xff3a2917, RED = 0xfff87171, OK = 0xff34d399;
    private final float scale;
    private final Typeface font;
    private final Paint arc = new Paint(Paint.ANTI_ALIAS_FLAG);
    private int level = -1;

    Dial(Context c, int diameter) {
        super(c);
        scale = diameter / 240f;
        font = Typeface.createFromAsset(c.getAssets(), "montserrat.ttf");
        setBackgroundColor(Color.BLACK);
        setWillNotDraw(false);
        setFocusableInTouchMode(true);
        setDefaultFocusHighlightEnabled(false);
        arc.setStyle(Paint.Style.STROKE);
        arc.setStrokeCap(Paint.Cap.ROUND);
        arc.setStrokeWidth(px(5));
    }

    /** Volume along the bezel that turns it; -1 hides the arc. */
    void level(int percent) {
        if (level == percent) return;
        level = percent;
        invalidate();
    }

    @Override protected void onDraw(Canvas c) {
        super.onDraw(c);
        if (level < 0) return;
        float r = px(115), x = getWidth()/2f, y = getHeight()/2f;
        arc.setColor(PANEL);
        c.drawArc(x-r, y-r, x+r, y+r, 200, 140, false, arc);
        arc.setColor(ACCENT);
        if (level > 0) c.drawArc(x-r, y-r, x+r, y+r, 200, 1.4f*level, false, arc);
    }

    // A swipe to the right goes back, as everywhere on the watch. Null on the touchpads.
    Runnable swipeBack;
    private float downX, downY;

    @Override public boolean onInterceptTouchEvent(MotionEvent e) {
        if (swipeBack == null) return false;
        if (e.getActionMasked() == MotionEvent.ACTION_DOWN) { downX = e.getX(); downY = e.getY(); }
        return e.getActionMasked() == MotionEvent.ACTION_MOVE && swiped(e, 22);
    }
    @Override public boolean onTouchEvent(MotionEvent e) {
        if (swipeBack == null) return false;
        if (e.getActionMasked() == MotionEvent.ACTION_UP && swiped(e, 55)) swipeBack.run();
        return true;
    }
    private boolean swiped(MotionEvent e, int least) {
        float dx = e.getX()-downX;
        return dx > px(least) && dx > 2*Math.abs(e.getY()-downY);
    }

    private int px(float n) { return Math.round(n*scale); }

    private void place(View v, int x, int y, int w, int h) {
        LayoutParams p = new LayoutParams(px(w), px(h), Gravity.CENTER);
        v.setTranslationX(px(x-120));
        v.setTranslationY(px(y-120));
        addView(v, p);
    }

    TextView label(String name, int x, int y, int width, int size, int color) {
        TextView t = new TextView(getContext());
        t.setGravity(Gravity.CENTER);
        t.setTextColor(color);
        t.setTextSize(TypedValue.COMPLEX_UNIT_PX, px(size));
        t.setIncludeFontPadding(false);
        t.setTypeface(font);
        t.setText(name);
        t.setSingleLine();
        t.setEllipsize(TextUtils.TruncateAt.END);
        place(t, x, y, width, size+8);
        return t;
    }

    void surface(View v, int color, int radius) {
        GradientDrawable bg = new GradientDrawable();
        if (color == ACCENT) {
            bg.setOrientation(GradientDrawable.Orientation.TOP_BOTTOM);
            bg.setColors(new int[]{0xfff9bd7c, 0xffe8893c});
        } else bg.setColor(color);
        bg.setCornerRadius(px(radius));
        v.setBackground(bg);
        if (v instanceof TextView) ((TextView)v).setTextColor(ink(color));
    }
    private static int ink(int color) { return color == ACCENT || color == RED ? INK : WHITE; }

    TextView button(String name, int x, int y, int w, int h, int color, int size, Runnable run) {
        TextView t = label(name, x, y, w, size, WHITE);
        t.getLayoutParams().height = px(h);
        decorate(t, color, h, name, run);
        return t;
    }

    private void decorate(View view, int color, int h, String description, Runnable run) {
        surface(view, color, h/2);
        view.setContentDescription(description);
        view.setHapticFeedbackEnabled(false);
        view.setForeground(new RippleDrawable(android.content.res.ColorStateList.valueOf(
            color == ACCENT || color == RED ? 0x40000000 : 0x66f2a65a),
            null, view.getBackground().getConstantState().newDrawable()));
        view.setOnClickListener(v -> run.run());
        view.setFocusable(true);
    }

    /** The phone remote's icons, res/drawable/ic_*.xml. */
    enum Icon { PLAY, PREV, NEXT, REWIND, FORWARD, LESS, MORE, HOME, FULL, BACK, PAGE_BACK, PAGE_FORWARD,
        TAB_PREV, TAB_NEXT, TAB_CLOSE, TAB_RESTORE, PAD, MENU }

    ImageView icon(Icon kind, String title, int x, int y, int d, int color, Runnable run) {
        ImageView v = new ImageView(getContext());
        String name = "ic_" + kind.name().toLowerCase(java.util.Locale.ROOT);
        Drawable image = getContext().getDrawable(getResources().getIdentifier(name, "drawable",
            getContext().getPackageName())).mutate();
        image.setTint(color == TINT ? ACCENT : ink(color));
        v.setImageDrawable(image);
        v.setScaleType(ImageView.ScaleType.FIT_CENTER);
        int pad = px(d*(kind == Icon.PLAY ? .24f : .26f));
        v.setPadding(pad, pad, pad, pad);
        place(v, x, y, d, d);
        decorate(v, color, d, title, run);
        return v;
    }

    Glow glow() { return new Glow(getContext(), px(41)); }

    /** The touch surface: a soft light under the finger answers at once, whatever the Wi-Fi does. */
    static final class Glow extends View {
        private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final float radius;
        private float x, y;
        private boolean on;
        Glow(Context c, float radius) {
            super(c);
            this.radius = radius;
            paint.setShader(new RadialGradient(0, 0, radius, new int[]{0xb0f2a65a, 0x38f2a65a, 0x00f2a65a},
                new float[]{0, .4f, 1}, Shader.TileMode.CLAMP));
        }
        void at(float px, float py, boolean down) {
            x = px; y = py; on = down;
            invalidate();
        }
        @Override protected void onDraw(Canvas c) {
            if (!on) return;
            c.translate(x, y);
            c.drawCircle(0, 0, radius, paint);
        }
    }
}
