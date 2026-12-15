package local.aircast;

import android.accessibilityservice.AccessibilityService;
import android.accessibilityservice.GestureDescription;
import android.app.KeyguardManager;
import android.graphics.Path;
import android.media.AudioManager;
import android.os.PowerManager;
import android.util.DisplayMetrics;
import android.view.WindowManager;
import android.view.accessibility.AccessibilityEvent;
import org.json.JSONObject;

public final class Control extends AccessibilityService {
    static Control enabled;

    protected void onServiceConnected() { enabled = this; }
    public void onAccessibilityEvent(AccessibilityEvent event) {}
    public void onInterrupt() { Remote.cancel(); }
    public void onDestroy() {
        if (enabled == this) {
            enabled = null;
            Remote.cancel();
        }
        super.onDestroy();
    }

    static float coordinate(JSONObject message, String key, int pixels) throws Exception {
        double n = message.getDouble(key);
        if (!(n >= 0 && n <= 1)) throw new IllegalArgumentException();
        return (float)(n * (pixels - 1));
    }

    void handle(Remote session, String input) {
        if (session != Remote.current || session.closed || session.cast == null ||
            session.capture == null || !Cast.active) return;
        if (getSystemService(KeyguardManager.class).isKeyguardLocked() ||
            !getSystemService(PowerManager.class).isInteractive()) {
            session.finish("手机已锁定，远程控制结束");
            return;
        }
        try {
            JSONObject data = new JSONObject(input);
            DisplayMetrics m = new DisplayMetrics();
            getSystemService(WindowManager.class).getDefaultDisplay().getRealMetrics(m);
            if (m.widthPixels != session.screenWidth || m.heightPixels != session.screenHeight) {
                session.finish("屏幕方向已变化，请重新连接");
                return;
            }
            switch (data.getString("action")) {
                case "back": performGlobalAction(GLOBAL_ACTION_BACK); return;
                case "home": performGlobalAction(GLOBAL_ACTION_HOME); return;
                case "recents": performGlobalAction(GLOBAL_ACTION_RECENTS); return;
                case "volume_up":
                case "volume_down":
                case "mute":
                    String action=data.getString("action");
                    int change=action.equals("mute")?AudioManager.ADJUST_TOGGLE_MUTE:
                        action.equals("volume_up")?AudioManager.ADJUST_RAISE:AudioManager.ADJUST_LOWER;
                    getSystemService(AudioManager.class).adjustStreamVolume(
                        AudioManager.STREAM_MUSIC,change,AudioManager.FLAG_SHOW_UI);
                    return;
                case "gesture":
                    Path path = new Path();
                    path.moveTo(coordinate(data,"x",m.widthPixels),coordinate(data,"y",m.heightPixels));
                    path.lineTo(coordinate(data,"endX",m.widthPixels),coordinate(data,"endY",m.heightPixels));
                    int duration = Math.max(45,Math.min(1500,data.getInt("ms")));
                    dispatchGesture(new GestureDescription.Builder()
                        .addStroke(new GestureDescription.StrokeDescription(path,0,duration))
                        .build(),null,null);
                    return;
                default: session.finish("不支持的控制指令");
            }
        } catch(Exception e) { session.finish("控制指令无效"); }
    }
}
