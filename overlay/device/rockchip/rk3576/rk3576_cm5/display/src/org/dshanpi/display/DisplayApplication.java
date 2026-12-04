package org.dshanpi.display;

import android.app.Application;

/** A system-only persistent process restores unconfirmed changes even after a process crash. */
public class DisplayApplication extends Application {
    @Override public void onCreate() { super.onCreate(); DisplayController.get(this); }
}
