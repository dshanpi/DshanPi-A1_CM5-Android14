package org.dshanpi.display;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.os.Bundle;
import android.os.Handler;
import android.os.SystemClock;
import android.view.Display;
import android.view.View;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import java.util.ArrayList;
import java.util.List;

public class DisplaySettingsActivity extends Activity {
    private DisplayController controller;
    private LinearLayout content;
    private String selected;
    private TextView status;
    private AlertDialog confirmation;
    private final Handler handler = new Handler();
    private final Runnable observer = this::refresh;
    private final Runnable tick = new Runnable() {
        @Override public void run() {
            if (controller.pendingId != null) {
                if (confirmation == null) {
                    confirmation = new AlertDialog.Builder(DisplaySettingsActivity.this)
                        .setTitle("保留显示设置？")
                        .setMessage("")
                        .setPositiveButton("保留", (dialog, which) -> controller.confirm())
                        .setNegativeButton("恢复", (dialog, which) -> controller.rollback())
                        .setOnCancelListener(dialog -> controller.rollback()).create();
                    confirmation.setOnDismissListener(dialog -> confirmation = null);
                    confirmation.show();
                }
                long seconds = Math.max(0, (controller.deadline - SystemClock.elapsedRealtime() + 999) / 1000);
                confirmation.setMessage("请确认目标屏幕画面正常。" + seconds + " 秒后自动恢复。");
            } else if (confirmation != null) confirmation.dismiss();
            handler.postDelayed(this, 1000);
        }
    };
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        controller = DisplayController.get(this);
        startService(new Intent(this, DisplayService.class));
        selected = state == null ? getDisplay().getUniqueId() : state.getString("selected");
        build();
    }
    private int dp(int value) { return Math.round(value * getResources().getDisplayMetrics().density); }
    private TextView text(String value, int size) {
        TextView view = new TextView(this); view.setText(value); view.setTextSize(size);
        view.setPadding(0, dp(8), 0, dp(8)); content.addView(view); return view;
    }
    private void button(String label, View.OnClickListener listener) {
        Button button = new Button(this); button.setText(label); button.setAllCaps(false);
        button.setMinHeight(dp(48)); button.setOnClickListener(listener); content.addView(button);
    }
    private Display current() { return controller.find(selected); }
    private void build() {
        ScrollView scroll = new ScrollView(this);
        content = new LinearLayout(this); content.setOrientation(LinearLayout.VERTICAL);
        content.setPadding(dp(24), dp(16), dp(24), dp(24)); scroll.addView(content); setContentView(scroll);
        text("显示与桌面", 28);
        text("选择屏幕后，单独调整输出分辨率和界面大小。", 16);
        Display display = current();
        if (display == null && !controller.screens().isEmpty()) {
            display = controller.screens().get(0); selected = display.getUniqueId();
        }
        button("选择屏幕 · " + (display == null ? "未连接" : DisplayController.title(display)), v -> selectScreen());
        status = text("", 16);
        button("分辨率与刷新率", v -> selectMode());
        button("界面缩放", v -> selectDensity());
        button("打开此屏幕桌面", v -> {
            Display d = current(); if (d != null) run(() -> controller.showHome(d));
        });
        text("外接屏采用独立桌面，应用从所在屏幕打开。鼠标由系统桌面模式分配到外屏，内屏仍可触摸操作。", 15);
        text("断开外屏后，Android 将可保留的应用任务移回内屏。屏幕排列与连续跨屏拖动不在本版功能内。", 15);
        refresh();
    }
    private void refresh() {
        Display d = current();
        if (status == null) return;
        if (d == null) { status.setText("该屏幕已断开，请重新选择屏幕。"); return; }
        try {
            String mode = controller.savedMode(d);
            status.setText(DisplayController.title(d) + "\n当前输出  " + DisplayController.label(d.getMode())
                + "\n分辨率策略  " + (mode.equals("auto") ? "自动（显示器首选）" : mode)
                + "\n界面密度  " + controller.density(d) + " dpi"
                + (d.getSupportedModes().length == 1 ? "\n此屏幕当前仅提供一种输出模式。" : "")
                + (controller.error.isEmpty() ? "" : "\n" + controller.error));
        } catch (Exception e) { status.setText("无法读取显示状态：" + e.getMessage()); }
    }
    private void selectScreen() {
        List<Display> displays = controller.screens();
        String[] labels = new String[displays.size()];
        for (int i = 0; i < labels.length; i++) labels[i] = DisplayController.title(displays.get(i))
            + " · " + DisplayController.label(displays.get(i).getMode());
        new AlertDialog.Builder(this).setTitle("选择屏幕").setItems(labels, (dialog, which) -> {
            selected = displays.get(which).getUniqueId(); build();
        }).setNegativeButton("取消", null).show();
    }
    private void selectMode() {
        Display d = current(); if (d == null) return;
        if (d.getType() != Display.TYPE_EXTERNAL) {
            new AlertDialog.Builder(this).setMessage("内置屏幕使用面板固定时序，请用界面缩放调整显示大小。")
                .setPositiveButton("确定", null).show(); return;
        }
        List<String> values = new ArrayList<>(); List<String> labels = new ArrayList<>();
        values.add("auto"); labels.add("自动 · 显示器首选模式");
        for (Display.Mode mode : d.getSupportedModes()) {
            if (!values.contains(DisplayController.encode(mode))) {
                values.add(DisplayController.encode(mode)); labels.add(DisplayController.label(mode));
            }
        }
        new AlertDialog.Builder(this).setTitle("分辨率与刷新率")
            .setSingleChoiceItems(labels.toArray(new String[0]), values.indexOf(controller.savedMode(d)), (dialog, which) -> {
                dialog.dismiss(); run(() -> controller.preview(d, values.get(which), -1));
            }).setNegativeButton("取消", null).show();
    }
    private void selectDensity() {
        Display d = current(); if (d == null) return;
        run(() -> {
            int initial = controller.baseDensity(d);
            int[] percentages = {75, 100, 125, 150, 175, 200};
            List<Integer> values = new ArrayList<>(); List<String> labels = new ArrayList<>();
            values.add(0); labels.add("系统默认 · " + initial + " dpi");
            for (int percent : percentages) {
                int dpi = Math.round(initial * percent / 100f);
                // Keep enough logical space to render and operate the settings page.
                if (dpi >= 120 && Math.min(d.getMode().getPhysicalWidth(), d.getMode().getPhysicalHeight()) * 160 / dpi >= 320) {
                    values.add(dpi); labels.add(percent + "% · " + dpi + " dpi");
                }
            }
            new AlertDialog.Builder(this).setTitle("界面缩放 · 数值越大，文字和图标越大")
                .setItems(labels.toArray(new String[0]), (dialog, which) ->
                    run(() -> controller.preview(d, null, values.get(which))))
                .setNegativeButton("取消", null).show();
        });
    }
    interface Action { void run() throws Exception; }
    private void run(Action action) {
        try { controller.error = ""; action.run(); }
        catch (Exception e) {
            controller.failed(e);
            new AlertDialog.Builder(this).setTitle("未能应用设置").setMessage(controller.error).setPositiveButton("确定", null).show();
        }
        refresh();
    }
    @Override protected void onStart() { super.onStart(); controller.observers.add(observer); handler.post(tick); refresh(); }
    @Override protected void onStop() {
        controller.observers.remove(observer); handler.removeCallbacks(tick);
        if (confirmation != null) { confirmation.setOnCancelListener(null); confirmation.dismiss(); }
        super.onStop();
    }
    @Override protected void onSaveInstanceState(Bundle out) { out.putString("selected", selected); super.onSaveInstanceState(out); }
}
