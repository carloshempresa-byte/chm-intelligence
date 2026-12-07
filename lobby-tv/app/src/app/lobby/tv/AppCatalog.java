package app.lobby.tv;

import android.app.Activity;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.pm.ActivityInfo;
import android.content.pm.PackageManager;
import android.content.pm.ResolveInfo;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.drawable.Drawable;
import android.media.tv.TvContract;
import android.media.tv.TvInputInfo;
import android.media.tv.TvInputManager;
import android.provider.Settings;
import android.util.Base64;
import android.util.Log;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;

/** Lista os apps da TV (com o banner de cada um), as entradas HDMI e abre o que for escolhido. */
final class AppCatalog {
    private static final String TAG = "LobbyApps";

    /** Ordem preferida: o que mais se usa vem primeiro. O resto segue em ordem alfabética. */
    private static final String[] PRIORITY = {
            "com.netflix", "com.google.android.youtube.tv", "com.google.android.youtube",
            "com.amazon.amazonvideo", "com.disney.disneyplus", "com.globo.globotv",
            "com.wbd.stream", "com.hbo", "com.spotify", "tv.twitch", "com.apple.atve",
            "com.plexapp", "com.crunchyroll", "com.google.android.youtube.tvmusic",
    };

    private final Context ctx;
    private volatile String json = "[]";

    AppCatalog(Context ctx) { this.ctx = ctx.getApplicationContext(); }

    String json() { return json; }

    void refreshAsync(final Runnable done) {
        new Thread(new Runnable() {
            public void run() {
                try { json = build().toString(); } catch (Throwable t) { Log.w(TAG, "build: " + t); }
                if (done != null) done.run();
            }
        }, "lobby-apps").start();
    }

    private JSONArray build() throws Exception {
        PackageManager pm = ctx.getPackageManager();
        List<ResolveInfo> found = new ArrayList<ResolveInfo>();
        Intent q = new Intent(Intent.ACTION_MAIN).addCategory("android.intent.category.LEANBACK_LAUNCHER");
        found.addAll(pm.queryIntentActivities(q, 0));
        if (found.isEmpty()) {
            found.addAll(pm.queryIntentActivities(new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER), 0));
        }

        final List<JSONObject> apps = new ArrayList<JSONObject>();
        Set<String> seen = new HashSet<String>();
        for (ResolveInfo ri : found) {
            ActivityInfo ai = ri.activityInfo;
            if (ai == null || ctx.getPackageName().equals(ai.packageName) || !seen.add(ai.packageName)) continue;
            try {
                JSONObject o = new JSONObject();
                o.put("id", "app:" + ai.packageName + "/" + ai.name);
                o.put("pkg", ai.packageName);
                o.put("label", String.valueOf(ri.loadLabel(pm)));
                Drawable banner = ai.loadBanner(pm);
                if (banner == null) banner = ai.applicationInfo.loadBanner(pm);
                if (banner != null) {
                    o.put("banner", true);
                    o.put("img", render(banner, 320, 180));
                } else {
                    o.put("banner", false);
                    o.put("img", render(ri.loadIcon(pm), 144, 144));
                }
                o.put("kind", "app");
                apps.add(o);
            } catch (Throwable t) {
                Log.w(TAG, "app " + ai.packageName + ": " + t);
            }
        }
        Collections.sort(apps, new Comparator<JSONObject>() {
            public int compare(JSONObject a, JSONObject b) {
                int pa = rank(a.optString("pkg")), pb = rank(b.optString("pkg"));
                if (pa != pb) return pa - pb;
                return a.optString("label").toLowerCase(Locale.ROOT).compareTo(b.optString("label").toLowerCase(Locale.ROOT));
            }
        });

        JSONArray out = new JSONArray();
        for (JSONObject o : apps) out.put(o);
        for (JSONObject o : inputs()) out.put(o);

        JSONObject settings = new JSONObject();
        settings.put("id", "settings");
        settings.put("label", "Configurações");
        settings.put("kind", "settings");
        out.put(settings);
        return out;
    }

    private static int rank(String pkg) {
        for (int i = 0; i < PRIORITY.length; i++) if (pkg.startsWith(PRIORITY[i])) return i;
        return PRIORITY.length;
    }

    /** Entradas HDMI (ex.: o PS5), quando a TV expõe pela API padrão. */
    private List<JSONObject> inputs() {
        List<JSONObject> list = new ArrayList<JSONObject>();
        try {
            TvInputManager tim = (TvInputManager) ctx.getSystemService(Context.TV_INPUT_SERVICE);
            if (tim == null) return list;
            for (TvInputInfo info : tim.getTvInputList()) {
                if (!info.isPassthroughInput() || hidden(info)) continue;
                String label = null;
                try {
                    Object custom = TvInputInfo.class.getMethod("loadCustomLabel", Context.class).invoke(info, ctx);
                    if (custom != null && custom.toString().trim().length() > 0) label = custom.toString();
                } catch (Throwable ignored) { }
                if (label == null) label = String.valueOf(info.loadLabel(ctx));
                JSONObject o = new JSONObject();
                o.put("id", "input:" + info.getId());
                o.put("label", label);
                o.put("kind", "input");
                o.put("hdmi", info.getType() == TvInputInfo.TYPE_HDMI);
                list.add(o);
            }
        } catch (Throwable t) {
            Log.w(TAG, "inputs: " + t);
        }
        return list;
    }

    private boolean hidden(TvInputInfo info) {
        try {
            Object h = TvInputInfo.class.getMethod("isHidden", Context.class).invoke(info, ctx);
            return Boolean.TRUE.equals(h);
        } catch (Throwable t) {
            return false;
        }
    }

    private static String render(Drawable d, int w, int h) {
        Bitmap b = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888);
        Canvas c = new Canvas(b);
        d.setBounds(0, 0, w, h);
        d.draw(c);
        ByteArrayOutputStream bo = new ByteArrayOutputStream();
        b.compress(Bitmap.CompressFormat.WEBP, 88, bo);
        b.recycle();
        return "data:image/webp;base64," + Base64.encodeToString(bo.toByteArray(), Base64.NO_WRAP);
    }

    void launch(Activity a, String id) {
        try {
            Intent i;
            if (id.startsWith("app:")) {
                String rest = id.substring(4);
                int slash = rest.indexOf('/');
                String pkg = rest.substring(0, slash);
                i = new Intent(Intent.ACTION_MAIN)
                        .addCategory("android.intent.category.LEANBACK_LAUNCHER")
                        .setComponent(new ComponentName(pkg, rest.substring(slash + 1)));
                i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_RESET_TASK_IF_NEEDED);
                try {
                    a.startActivity(i);
                    return;
                } catch (Exception e) {
                    i = a.getPackageManager().getLeanbackLaunchIntentForPackage(pkg);
                    if (i == null) i = a.getPackageManager().getLaunchIntentForPackage(pkg);
                }
            } else if (id.startsWith("input:")) {
                i = new Intent(Intent.ACTION_VIEW, TvContract.buildChannelUriForPassthroughInput(id.substring(6)));
            } else {
                i = new Intent(Settings.ACTION_SETTINGS);
            }
            if (i != null) {
                i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                a.startActivity(i);
            }
        } catch (Throwable t) {
            Log.w(TAG, "launch " + id + ": " + t);
        }
    }
}
