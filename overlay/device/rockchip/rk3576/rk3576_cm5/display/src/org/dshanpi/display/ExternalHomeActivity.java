package org.dshanpi.display;

import android.app.Activity;
import android.app.ActivityOptions;
import android.content.ComponentName;
import android.content.Intent;
import android.content.pm.ResolveInfo;
import android.content.res.Configuration;
import android.graphics.Rect;
import android.graphics.drawable.Drawable;
import android.os.Bundle;
import android.view.Display;
import android.view.View;
import android.widget.Button;
import android.widget.GridLayout;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;
import java.util.Collections;
import java.util.List;

/** Each display has its own Home instance. Launch options always use that instance's display. */
public class ExternalHomeActivity extends Activity {
    private boolean windowed = true;
    private int dp(int value) { return Math.round(value * getResources().getDisplayMetrics().density); }
    @Override public void onCreate(Bundle state) { super.onCreate(state); build(); }
    @Override public void onConfigurationChanged(Configuration config) { super.onConfigurationChanged(config); build(); }
    @Override protected void onResume() { super.onResume(); build(); }
    private void build() {
        LinearLayout root = new LinearLayout(this); root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(dp(24), dp(16), dp(24), dp(16)); setContentView(root);
        LinearLayout toolbar = new LinearLayout(this); root.addView(toolbar);
        TextView heading = new TextView(this); heading.setText("CM5 桌面  ·  " + getDisplay().getName());
        heading.setTextSize(24); heading.setPadding(0, dp(8), dp(12), dp(12));
        toolbar.addView(heading, new LinearLayout.LayoutParams(0, -2, 1));
        Button setting = new Button(this); setting.setText("显示设置"); toolbar.addView(setting);
        setting.setOnClickListener(v -> launch(new Intent(this, DisplaySettingsActivity.class)));
        Button mode = new Button(this); mode.setText(windowed ? "以窗口打开" : "以全屏打开"); toolbar.addView(mode);
        mode.setOnClickListener(v -> { windowed = !windowed; mode.setText(windowed ? "以窗口打开" : "以全屏打开"); });
        ScrollView scroll = new ScrollView(this); root.addView(scroll, new LinearLayout.LayoutParams(-1, 0, 1));
        GridLayout grid = new GridLayout(this); scroll.addView(grid);
        int columns = Math.max(2, getResources().getConfiguration().screenWidthDp / 170);
        grid.setColumnCount(columns);
        Intent query = new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER);
        List<ResolveInfo> apps = getPackageManager().queryIntentActivities(query, 0);
        Collections.sort(apps, new ResolveInfo.DisplayNameComparator(getPackageManager()));
        for (ResolveInfo app : apps) {
            Button item = new Button(this); item.setAllCaps(false); item.setText(app.loadLabel(getPackageManager()));
            item.setMaxLines(2); item.setTextSize(14); item.setPadding(dp(8), dp(12), dp(8), dp(8));
            Drawable icon = app.loadIcon(getPackageManager()); icon.setBounds(0, 0, dp(40), dp(40));
            item.setCompoundDrawables(null, icon, null, null); item.setCompoundDrawablePadding(dp(8));
            GridLayout.LayoutParams lp = new GridLayout.LayoutParams(); lp.width = dp(154); lp.height = dp(112);
            lp.setMargins(dp(4), dp(4), dp(4), dp(4)); grid.addView(item, lp);
            item.setOnClickListener(v -> launch(new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER)
                .setComponent(new ComponentName(app.activityInfo.packageName, app.activityInfo.name))));
        }
        TextView help = new TextView(this); help.setText("应用在此屏幕打开  ·  Tab / 方向键选择，Enter 打开  ·  不兼容窗口的应用可切换为全屏");
        help.setPadding(0, dp(12), 0, 0); root.addView(help);
    }
    private void launch(Intent intent) {
        try {
            Display display = getDisplay();
            ActivityOptions options = ActivityOptions.makeBasic().setLaunchDisplayId(display.getDisplayId());
            options.setLaunchWindowingMode(windowed ? 5 : 1);
            if (windowed) {
                Rect bounds = getWindowManager().getMaximumWindowMetrics().getBounds();
                options.setLaunchBounds(new Rect(bounds.width() / 10, bounds.height() / 10,
                    bounds.width() * 9 / 10, bounds.height() * 9 / 10));
            }
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            startActivity(intent, options.toBundle());
        } catch (Exception e) { Toast.makeText(this, "无法打开应用：" + e.getMessage(), Toast.LENGTH_LONG).show(); }
    }
}
