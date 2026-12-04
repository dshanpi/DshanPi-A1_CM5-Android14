package org.dshanpi.display;

import android.app.Service;
import android.content.Intent;
import android.os.IBinder;

/** Keeps the rollback timer independent of Activity recreation during density/mode changes. */
public class DisplayService extends Service {
    @Override public void onCreate() { super.onCreate(); DisplayController.get(this); }
    @Override public int onStartCommand(Intent intent, int flags, int id) { return START_STICKY; }
    @Override public IBinder onBind(Intent intent) { return null; }
}
