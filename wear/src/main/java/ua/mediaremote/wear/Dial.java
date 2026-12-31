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
    static final int MINT = 0xff81f4ca, WHITE = 0xfff0f7ff, SOFT = 0xffb1c2ce,
        INK = 0xff0a1716, PANEL = 0xff1d2b37, GREEN = 0xff163a34, RED = 0xffffb29d;
    private final float scale;

    Dial(Context c, int diameter) {
        super(c);
        scale = diameter / 240f;
        setBackground(new GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM,
            new int[]{0xff0f1c24, 0xff04080c, 0xff070e13}));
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
        t.setTypeface(Typeface.create("sans-serif-medium", Typeface.NORMAL));
        t.setText(name);
        t.setSingleLine();
        t.setEllipsize(TextUtils.TruncateAt.END);
        place(t, x, y, width, size+8);
        return t;
    }

    void surface(View v, int color, int radius) {
        GradientDrawable bg = new GradientDrawable();
        bg.setColor(color);
        bg.setCornerRadius(px(radius));
        bg.setStroke(Math.max(1, px(.65f)), 0x22ffffff);
        v.setBackground(bg);
    }

    TextView button(String name, int x, int y, int w, int h, int color, int size, Runnable run) {
        TextView t = label(name, x, y, w, size, color == MINT || color == RED ? INK : WHITE);
        t.getLayoutParams().height = px(h);
        decorate(t, color, h, name, run);
        return t;
    }

    private void decorate(View view, int color, int h, String description, Runnable run) {
        surface(view, color, h/2);
        view.setContentDescription(description);
        view.setHapticFeedbackEnabled(false);
        view.setForeground(new RippleDrawable(android.content.res.ColorStateList.valueOf(0x4562eec4),
            null, view.getBackground().getConstantState().newDrawable()));
        view.setOnClickListener(v -> run.run());
        view.setFocusable(true);
    }

    enum Icon { PLAY, PREV, NEXT, BACK, FORWARD, LESS, MORE, HOME, FULL, RETURN }

    void icon(Icon kind, String title, int x, int y, int d, Runnable run) {
        boolean main = kind == Icon.PLAY;
        View v = new View(getContext()) {
            final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
            @Override protected void onDraw(Canvas c) {
                c.scale(getWidth()/48f, getHeight()/48f);
                paint.setColor(main ? INK : WHITE);
                paint.setStrokeWidth(3.2f);
                paint.setStrokeCap(Paint.Cap.ROUND);
                paint.setStyle(Paint.Style.FILL);
                if (kind == Icon.PREV || kind == Icon.BACK) c.scale(-1, 1, 24, 24);
                switch (kind) {
                    case MORE: c.drawLine(24,14,24,34,paint);
                    case LESS: c.drawLine(14,24,34,24,paint); break;
                    case NEXT: case PREV:
                        triangle(c, 14, 29);
                        c.drawLine(32,14,32,34,paint); break;
                    case FORWARD: case BACK:
                        triangle(c, 11, 24); triangle(c, 24, 37); break;
                    case PLAY:
                        triangle(c, 12, 26);
                        c.drawLine(28,15,28,33,paint);
                        c.drawLine(35,15,35,33,paint); break;
                    case HOME:
                        Path roof = new Path();
                        roof.moveTo(10,23); roof.lineTo(24,10); roof.lineTo(38,23); roof.close();
                        c.drawPath(roof, paint);
                        c.drawRect(14,22,34,36,paint);
                        paint.setColor(PANEL);
                        c.drawRect(21,27,27,37,paint); break;
                    case RETURN:
                        c.drawLine(13,24,36,24,paint);
                        c.drawLine(13,24,22,15,paint);
                        c.drawLine(13,24,22,33,paint); break;
                    case FULL:
                        for (int i=0; i<4; i++) {
                            c.drawLine(12,19,12,12,paint);
                            c.drawLine(12,12,19,12,paint);
                            c.rotate(90,24,24);
                        }
                }
            }
            private void triangle(Canvas c, int left, int right) {
                Path p = new Path();
                p.moveTo(left,13); p.lineTo(right,24); p.lineTo(left,35); p.close();
                c.drawPath(p, paint);
            }
        };
        place(v, x, y, d, d);
        decorate(v, main ? MINT : PANEL, d, title, run);
    }
}
