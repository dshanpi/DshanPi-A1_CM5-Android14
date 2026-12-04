package org.dshanpi.display;

import android.app.ActivityOptions;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.hardware.display.DisplayManager;
import android.os.Handler;
import android.os.Looper;
import android.os.RemoteException;
import android.os.SystemClock;
import android.os.UserHandle;
import android.provider.Settings;
import android.util.Log;
import android.view.Display;
import android.view.IWindowManager;
import android.view.WindowManagerGlobal;
import java.util.ArrayList;
import java.util.List;

/** All saved state is keyed by Display unique ID, never by a transient logical display number. */
final class DisplayController implements DisplayManager.DisplayListener {
    static final String TAG = "CM5Display";
    private static DisplayController instance;
    final Context context;
    final DisplayManager dm;
    final IWindowManager wm = WindowManagerGlobal.getWindowManagerService();
    final Handler handler = new Handler(Looper.getMainLooper());
    final SharedPreferences prefs;
    final List<Runnable> observers = new ArrayList<>();
    String pendingId;
    String pendingMode;
    int pendingDensity = -1;
    long deadline;
    String error = "";
    private final Runnable timeout = () -> rollback();

    static synchronized DisplayController get(Context context) {
        if (instance == null) instance = new DisplayController(context.getApplicationContext());
        return instance;
    }

    private DisplayController(Context ctx) {
        context = ctx;
        dm = ctx.getSystemService(DisplayManager.class);
        prefs = ctx.getSharedPreferences("displays", Context.MODE_PRIVATE);
        // A killed process or a power loss must never commit a mode that was not confirmed.
        recoverPending();
        Settings.Global.putInt(ctx.getContentResolver(), "enable_freeform_support", 1);
        Settings.Global.putInt(ctx.getContentResolver(), "force_desktop_mode_on_external_displays", 1);
        dm.registerDisplayListener(this, handler);
        for (Display d : screens()) configure(d);
    }

    List<Display> screens() {
        List<Display> result = new ArrayList<>();
        for (Display d : dm.getDisplays()) {
            if (d.getType() == Display.TYPE_INTERNAL || d.getType() == Display.TYPE_EXTERNAL) result.add(d);
        }
        return result;
    }
    Display find(String uniqueId) {
        for (Display d : screens()) if (d.getUniqueId().equals(uniqueId)) return d;
        return null;
    }
    static String title(Display d) {
        return d.getDisplayId() == Display.DEFAULT_DISPLAY ? "内置屏幕" : d.getName();
    }
    static String encode(Display.Mode m) {
        return m == null ? "auto" : m.getPhysicalWidth() + "x" + m.getPhysicalHeight() + "@" + m.getRefreshRate();
    }
    static String label(Display.Mode m) {
        return m.getPhysicalWidth() + " × " + m.getPhysicalHeight() + "  ·  "
            + String.format(java.util.Locale.ROOT, "%.2f Hz", m.getRefreshRate());
    }
    Display.Mode match(Display d, String mode) {
        for (Display.Mode m : d.getSupportedModes()) if (encode(m).equals(mode)) return m;
        return null;
    }
    String savedMode(Display d) { return prefs.getString(d.getUniqueId() + ".mode", "auto"); }
    int density(Display d) throws RemoteException { return wm.getBaseDisplayDensity(d.getDisplayId()); }
    int baseDensity(Display d) throws RemoteException { return wm.getInitialDisplayDensity(d.getDisplayId()); }

    void applyMode(Display d, String value) {
        Display.Mode mode = match(d, value);
        if (mode == null) {
            d.clearUserPreferredDisplayMode();
            mode = d.getSystemPreferredDisplayMode();
            // Rockchip HWC exposes the EDID preferred mode first when boot-mode support is absent.
            if (mode == null && d.getSupportedModes().length > 0) mode = d.getSupportedModes()[0];
        }
        if (mode != null) d.setUserPreferredDisplayMode(mode);
    }
    void applyDensity(Display d, int dpi) throws RemoteException {
        if (dpi <= 0) wm.clearForcedDisplayDensityForUser(d.getDisplayId(), UserHandle.myUserId());
        else wm.setForcedDisplayDensityForUser(d.getDisplayId(), dpi, UserHandle.myUserId());
    }
    private void configure(Display d) {
        try {
            if (d.getType() == Display.TYPE_EXTERNAL) {
                wm.setShouldShowSystemDecors(d.getDisplayId(), true);
                wm.setWindowingMode(d.getDisplayId(), 5 /* FREEFORM */);
                wm.setDisplayImePolicy(d.getDisplayId(), 0 /* LOCAL */);
                applyMode(d, savedMode(d));
            }
            String key = d.getUniqueId() + ".density";
            if (prefs.contains(key)) applyDensity(d, prefs.getInt(key, 0));
        } catch (Exception e) { failed(e); }
    }
    void preview(Display d, String mode, int dpi) throws RemoteException {
        if (pendingId != null) rollback();
        if (!d.isValid() || find(d.getUniqueId()) == null) throw new IllegalStateException("屏幕已断开");
        pendingId = d.getUniqueId();
        pendingMode = mode;
        pendingDensity = dpi;
        // Capture the effective setting before making either change, synchronously on disk.
        if (!prefs.edit().putString("pending.id", pendingId)
                .putString("pending.oldMode", encode(d.getUserPreferredDisplayMode()))
                .putInt("pending.oldDensity", density(d)).commit()) {
            pendingId = null;
            throw new IllegalStateException("无法保存恢复配置，未更改显示设置");
        }
        deadline = SystemClock.elapsedRealtime() + 20000;
        handler.postDelayed(timeout, 20000);
        try {
            if (mode != null) applyMode(d, mode);
            if (dpi >= 0) applyDensity(d, dpi);
            changed();
        } catch (Exception e) { rollback(); throw e; }
    }
    void confirm() {
        if (pendingId == null) return;
        SharedPreferences.Editor edit = prefs.edit();
        if (pendingMode != null) edit.putString(pendingId + ".mode", pendingMode);
        if (pendingDensity >= 0) edit.putInt(pendingId + ".density", pendingDensity);
        if (!edit.remove("pending.id").remove("pending.oldMode").remove("pending.oldDensity").commit()) {
            rollback(); return;
        }
        pendingId = null;
        handler.removeCallbacks(timeout);
        changed();
    }
    private void recoverPending() {
        String id = prefs.getString("pending.id", null);
        if (id == null) return;
        Display d = find(id);
        if (d == null) {
            // The committed mode is already unchanged. Preserve a previously unmanaged density
            // for reconnection before another screen starts a preview and replaces the journal.
            SharedPreferences.Editor edit = prefs.edit();
            if (!prefs.contains(id + ".density")) edit.putInt(id + ".density", prefs.getInt("pending.oldDensity", 0));
            edit.remove("pending.id").remove("pending.oldMode").remove("pending.oldDensity").commit();
            return;
        }
        try {
            applyMode(d, prefs.getString("pending.oldMode", "auto"));
            applyDensity(d, prefs.getInt("pending.oldDensity", 0));
            prefs.edit().remove("pending.id").remove("pending.oldMode").remove("pending.oldDensity").commit();
        } catch (Exception e) { failed(e); }
    }
    void rollback() {
        recoverPending();
        pendingId = null;
        handler.removeCallbacks(timeout);
        changed();
    }
    void showHome(Display d) {
        Intent intent = new Intent(Intent.ACTION_MAIN);
        if (d.getDisplayId() == Display.DEFAULT_DISPLAY) intent.addCategory(Intent.CATEGORY_HOME);
        else intent.setClass(context, ExternalHomeActivity.class).addCategory(Intent.CATEGORY_SECONDARY_HOME);
        intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        ActivityOptions opts = ActivityOptions.makeBasic().setLaunchDisplayId(d.getDisplayId());
        opts.setLaunchWindowingMode(1);
        context.startActivity(intent, opts.toBundle());
    }
    void failed(Exception e) { error = e.getMessage() == null ? e.toString() : e.getMessage(); Log.e(TAG, error, e); }
    void changed() { for (Runnable observer : new ArrayList<>(observers)) observer.run(); }
    @Override public void onDisplayAdded(int id) {
        recoverPending();
        Display d = dm.getDisplay(id);
        if (d != null && (d.getType() == Display.TYPE_EXTERNAL || d.getType() == Display.TYPE_INTERNAL)) configure(d);
        changed();
    }
    @Override public void onDisplayRemoved(int id) { if (pendingId != null && find(pendingId) == null) rollback(); changed(); }
    @Override public void onDisplayChanged(int id) { changed(); }
}
