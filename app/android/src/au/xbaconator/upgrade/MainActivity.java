package au.xbaconator.upgrade;

import android.Manifest;
import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.ContentValues;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.provider.MediaStore;
import android.view.View;
import android.view.WindowInsets;
import android.webkit.RenderProcessGoneDetail;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.util.UUID;

public final class MainActivity extends Activity implements Server.Phone {
    private static final int PICK = 1;
    private Server server;
    private Page page;
    private ValueCallback<Uri[]> picking;
    private volatile boolean busy;
    private boolean front, again;
    private int cut;                                                      // times Android closed the page in the middle of a game
    private int died;                                                     // times the page's process was closed while it had nothing to do

    /** The web engine freezes a page some minutes after it goes out of sight, helpers and all. While a game is in the works it isn't told. */
    private final class Page extends WebView {
        private int seen = View.VISIBLE;

        Page() {
            super(MainActivity.this);
        }

        @Override protected void onWindowVisibilityChanged(int now) {
            seen = now;
            super.onWindowVisibilityChanged(busy ? View.VISIBLE : now);
        }

        /** The work is over: now it may know. */
        void truth() {
            super.onWindowVisibilityChanged(seen);
        }
    }

    @Override protected void onCreate(Bundle old) {
        super.onCreate(old);
        try {
            server = new Server(this, UUID.randomUUID().toString().replace("-", ""));
        } catch (IOException e) {
            throw new IllegalStateException(e);
        }
        open();
        // the notification is for long work: an app without it doesn't ask
        if (Build.VERSION.SDK_INT >= 33 && getResources().getBoolean(R.bool.long_work) && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED)
            requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, 0);
        else if (Build.VERSION.SDK_INT <= 28 && checkSelfPermission(Manifest.permission.WRITE_EXTERNAL_STORAGE) != PackageManager.PERMISSION_GRANTED)
            requestPermissions(new String[]{Manifest.permission.WRITE_EXTERNAL_STORAGE}, 0);
    }

    private void open() {
        page = new Page();
        page.setBackgroundColor(getColor(R.color.page));
        page.setOverScrollMode(View.OVER_SCROLL_NEVER);
        page.setOnApplyWindowInsetsListener((v, in) -> {                 // Android 15 draws the app under the bars
            if (Build.VERSION.SDK_INT >= 30) {
                android.graphics.Insets bars = in.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout());
                ((View) v.getParent()).setPadding(bars.left, bars.top, bars.right, bars.bottom);
                return WindowInsets.CONSUMED;
            }
            return v.onApplyWindowInsets(in);
        });
        WebSettings s = page.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setTextZoom(100);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        page.setRendererPriorityPolicy(WebView.RENDERER_PRIORITY_IMPORTANT, false);          // the work goes on when another app is in front
        page.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
                if ("127.0.0.1".equals(r.getUrl().getHost())) return false;
                try {
                    startActivity(new Intent(Intent.ACTION_VIEW, r.getUrl()));
                } catch (ActivityNotFoundException ignored) {
                    // no browser
                }
                return true;
            }

            @Override public boolean onRenderProcessGone(WebView v, RenderProcessGoneDetail d) {
                boolean idle = !busy;
                if (busy && ++cut > 3) working(false);
                ((android.view.ViewGroup) v.getParent()).removeView(v);
                v.destroy();
                if (idle && ++died >= 3) {
                    broken();
                    return true;
                }
                again = busy;                                            // the page goes on by itself; the service keeps running, it can't be started from behind another app
                open();
                if (idle || busy) return true;
                android.widget.Toast.makeText(MainActivity.this, "Android closed the upgrade, most likely because memory ran out. Close other apps and try again.", android.widget.Toast.LENGTH_LONG).show();
                return true;
            }
        });
        page.setWebChromeClient(new WebChromeClient() {
            @Override public boolean onShowFileChooser(WebView v, ValueCallback<Uri[]> answer, FileChooserParams p) {
                if (picking != null) picking.onReceiveValue(null);
                picking = answer;
                try {                                                            // any type: phones don't know what a .gba is
                    startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*"), PICK);
                } catch (ActivityNotFoundException e) {
                    picking = null;
                    return false;
                }
                return true;
            }
        });
        android.widget.FrameLayout all = new android.widget.FrameLayout(this);
        all.setBackgroundColor(getColor(R.color.bars));
        all.addView(page);
        setContentView(all);
        page.loadUrl(server.address() + (again ? "&again" : ""));
        again = false;
    }

    /** The page won't stay open on this phone: say so, rather than try for ever. */
    private void broken() {
        page = null;
        android.widget.TextView t = new android.widget.TextView(this);
        t.setText("The page this app runs in keeps closing on this phone.\n\nUpdate “Android System WebView” and Chrome in the Play Store, then open the app again.");
        t.setTextSize(18);
        t.setTextColor(0xFFFFFFFF);
        t.setBackgroundColor(0xFF30506E);
        t.setGravity(android.view.Gravity.CENTER);
        int edge = (int) (32 * getResources().getDisplayMetrics().density);
        t.setPadding(edge, edge, edge, edge);
        setContentView(t);
    }

    @Override protected void onActivityResult(int what, int result, Intent data) {
        super.onActivityResult(what, result, data);
        if (what != PICK || picking == null) return;
        picking.onReceiveValue(result == RESULT_OK && data != null && data.getData() != null ? new Uri[]{data.getData()} : null);
        picking = null;
    }

    @Override protected void onStart() {
        super.onStart();
        front = true;
    }

    @Override protected void onStop() {
        front = false;
        super.onStop();
    }

    @Override public void onBackPressed() {
        if (busy) moveTaskToBack(true);
        else super.onBackPressed();
    }

    @Override protected void onDestroy() {
        working(false);
        server.stop();
        if (page != null) page.destroy();
        super.onDestroy();
    }

    // ---- Server.Phone ----

    @Override public InputStream file(String path) {
        try {
            return getAssets().open("site/" + path);
        } catch (IOException e) {
            return null;
        }
    }

    @Override public String keep(String name, InputStream in, long size) throws IOException {
        if (Build.VERSION.SDK_INT >= 29) {
            ContentValues v = new ContentValues();
            v.put(MediaStore.Downloads.DISPLAY_NAME, name);
            v.put(MediaStore.Downloads.MIME_TYPE, name.endsWith(".txt") ? "text/plain" : "application/octet-stream");
            v.put(MediaStore.Downloads.IS_PENDING, 1);
            Uri to = getContentResolver().insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, v);
            if (to == null) throw new IOException("no place in Downloads");
            try (OutputStream out = getContentResolver().openOutputStream(to)) {
                copy(in, out, size);
            } catch (IOException e) {
                getContentResolver().delete(to, null, null);
                throw e;
            }
            v.clear();
            v.put(MediaStore.Downloads.IS_PENDING, 0);
            getContentResolver().update(to, v, null, null);
            return name + " in Downloads";
        }
        File dir = Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOWNLOADS), f = new File(dir, name);
        int dot = name.lastIndexOf('.');
        for (int i = 1; f.exists(); i++) f = new File(dir, (dot > 0 ? name.substring(0, dot) : name) + " (" + i + ")" + (dot > 0 ? name.substring(dot) : ""));
        if (!dir.exists() && !dir.mkdirs()) throw new IOException("no Downloads folder");
        try (OutputStream out = new FileOutputStream(f)) {
            copy(in, out, size);
        }
        return f.getName() + " in Downloads";
    }

    private static void copy(InputStream in, OutputStream out, long size) throws IOException {
        byte[] b = new byte[1 << 16];
        long n = 0;
        for (int k; (k = in.read(b)) > 0; n += k) out.write(b, 0, k);
        if (n != size) throw new IOException("only " + n + " of " + size + " bytes came");
    }

    @Override public void working(boolean on) {
        if (on == busy) return;
        busy = on;
        if (on) cut = 0;
        if (on) Working.start(this);
        else {
            Working.stop(this);
            runOnUiThread(() -> {
                if (page != null && !busy && !isDestroyed()) page.truth();
            });
            if (!front && !isFinishing()) Working.done(this);
        }
    }

    @Override public void progress(int part) {
        if (busy) Working.progress(this, part);
    }
}
