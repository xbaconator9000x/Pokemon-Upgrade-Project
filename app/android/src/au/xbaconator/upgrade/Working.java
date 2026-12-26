package au.xbaconator.upgrade;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.os.Build;
import android.os.IBinder;
import android.os.PowerManager;

/** Lets the upgrade go on while the player does something else, with a notification that says how far it is. */
public final class Working extends Service {
    private static final String CHANNEL = "upgrade";
    private static final int ID = 1;
    private PowerManager.WakeLock awake;

    static void start(Context c) {
        c.startForegroundService(new Intent(c, Working.class));
    }

    static void stop(Context c) {
        c.stopService(new Intent(c, Working.class));
    }

    static void progress(Context c, int part) {
        c.getSystemService(NotificationManager.class).notify(ID, note(c, part));
    }

    private static Notification note(Context c, int part) {
        c.getSystemService(NotificationManager.class).createNotificationChannel(new NotificationChannel(CHANNEL, "Upgrades", NotificationManager.IMPORTANCE_LOW));
        PendingIntent back = PendingIntent.getActivity(c, 0, new Intent(c, MainActivity.class).setFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP), PendingIntent.FLAG_IMMUTABLE);
        return new Notification.Builder(c, CHANNEL).setSmallIcon(R.drawable.small).setContentTitle("Upgrading your game").setContentText(part + "%")
                .setProgress(100, part, part == 0).setOngoing(true).setOnlyAlertOnce(true).setContentIntent(back).build();
    }

    static void done(Context c) {
        PendingIntent back = PendingIntent.getActivity(c, 0, new Intent(c, MainActivity.class).setFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP), PendingIntent.FLAG_IMMUTABLE);
        c.getSystemService(NotificationManager.class).notify(ID + 1, new Notification.Builder(c, CHANNEL).setSmallIcon(R.drawable.small).setContentTitle("Your upgrade is finished")
                .setContentText("Open the app to see how it went.").setAutoCancel(true).setContentIntent(back).build());
    }

    @Override public int onStartCommand(Intent intent, int flags, int id) {
        if (Build.VERSION.SDK_INT >= 34) startForeground(ID, note(this, 0), ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE);
        else startForeground(ID, note(this, 0));
        if (awake == null) {
            awake = getSystemService(PowerManager.class).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "upgrade:working");
            awake.acquire(3 * 60 * 60 * 1000L);
        }
        return START_NOT_STICKY;
    }

    @Override public void onDestroy() {
        if (awake != null && awake.isHeld()) awake.release();
        super.onDestroy();
    }

    @Override public IBinder onBind(Intent intent) {
        return null;
    }
}
