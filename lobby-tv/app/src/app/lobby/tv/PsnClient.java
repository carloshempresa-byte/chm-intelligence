package app.lobby.tv;

import android.content.Context;
import android.content.SharedPreferences;
import android.util.Log;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.net.URLEncoder;
import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;
import java.util.TimeZone;
import java.util.concurrent.Callable;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Lê presença, jogo atual, tempo de jogo e troféus da conta PSN.
 *
 * Autenticação: NPSSO -> código OAuth -> access token (1 h) + refresh token (~2 meses).
 * O NPSSO e o refresh token ficam só no SecureStore (cifrados pelo Keystore da TV).
 * Nada disso é exposto à página web: ela só recebe o resultado já pronto (JSON).
 * Nenhum segredo é escrito no log.
 */
final class PsnClient {
    private static final String TAG = "LobbyPSN";

    private static final String AUTH = "https://ca.account.sony.com/api/authz/v3/oauth";
    private static final String CLIENT_ID = "09515159-7237-4370-9b40-3806e67c0891";
    private static final String REDIRECT = "com.scee.psxandroid.scecompcall://redirect";
    private static final String SCOPE = "psn:mobile.v2.core psn:clientapp";
    // Credencial pública do app oficial (não é segredo da sua conta).
    private static final String BASIC =
            "Basic MDk1MTUxNTktNzIzNy00MzcwLTliNDAtMzgwNmU2N2MwODkxOnVjUGprYTV0bnRCMktxc1A=";
    private static final String API = "https://m.np.playstation.com/api";

    private static final long FAST_MS = 20_000;          // presença
    private static final long SLOW_MS = 10 * 60_000;     // troféus e tempo de jogo
    private static final long SESSION_GAP_MS = 15 * 60_000;

    private static PsnClient instance;

    static synchronized PsnClient get(Context ctx) {
        if (instance == null) instance = new PsnClient(ctx.getApplicationContext());
        return instance;
    }

    private final SecureStore store;
    private final SharedPreferences prefs;
    private final ScheduledExecutorService exec = Executors.newSingleThreadScheduledExecutor();
    private ScheduledFuture<?> loop;

    private volatile String stateJson;

    // Estado (só tocado na thread do exec)
    private String access;
    private long accessExp;
    private String accountId, onlineId, avatar;
    private JSONObject trophySummary;
    private JSONArray titles;
    private JSONObject gameTrophies;
    private String gameTrophiesFor;
    private long lastSlow;
    private int errors;
    private long backoffUntil;
    private String error;
    private JSONObject lastPresence;
    private long lastOkTick;

    private PsnClient(Context ctx) {
        store = new SecureStore(ctx);
        prefs = ctx.getSharedPreferences("lobby_psn", Context.MODE_PRIVATE);
        accountId = prefs.getString("accountId", null);
        onlineId = prefs.getString("onlineId", null);
        avatar = prefs.getString("avatar", null);
        stateJson = configured() ? "{\"configured\":true,\"loading\":true}" : "{\"configured\":false}";
    }

    // ---------------------------------------------------------------- API pública

    String state() { return stateJson; }

    synchronized void start() {
        if (loop == null) {
            loop = exec.scheduleWithFixedDelay(new Runnable() {
                public void run() { tick(); }
            }, 0, FAST_MS, TimeUnit.MILLISECONDS);
        }
    }

    synchronized void stop() {
        if (loop != null) { loop.cancel(false); loop = null; }
    }

    void refreshSoon() {
        exec.execute(new Runnable() {
            public void run() { lastSlow = 0; backoffUntil = 0; tick(); }
        });
    }

    /** Grava um NPSSO novo e testa a conexão. Retorna "ok: ..." ou "erro: ...". */
    String setNpsso(final String raw) throws Exception {
        return exec.submit(new Callable<String>() {
            public String call() {
                String npsso = raw == null ? "" : raw.trim();
                if (!npsso.matches("[A-Za-z0-9]{64}")) {
                    return "erro: o NPSSO deve ter 64 letras/números (confira se copiou só o valor entre aspas)";
                }
                try {
                    resetSession();
                    store.put("npsso", npsso);
                    ensureAccess();
                    loadProfile();
                    lastSlow = 0;
                    tick();
                    return "ok: conectado como " + (onlineId != null ? onlineId : "(conta PSN)");
                } catch (AuthException e) {
                    store.remove("npsso");
                    return "erro: a PSN recusou este NPSSO (expirado ou copiado errado). Pegue um novo.";
                } catch (Exception e) {
                    return "erro: sem resposta da PSN (" + e.getClass().getSimpleName() + "). O NPSSO foi guardado; vou tentar de novo sozinho.";
                }
            }
        }).get(25, TimeUnit.SECONDS);
    }

    String clear() throws Exception {
        return exec.submit(new Callable<String>() {
            public String call() {
                resetSession();
                store.clearAll();
                prefs.edit().clear().commit();
                accountId = onlineId = avatar = null;
                publish();
                return "ok: credenciais da PSN apagadas desta TV";
            }
        }).get(10, TimeUnit.SECONDS);
    }

    String status() throws Exception {
        return exec.submit(new Callable<String>() {
            public String call() {
                if (!configured()) return "ok: PSN não configurada";
                return "ok: PSN configurada" + (onlineId != null ? " (" + onlineId + ")" : "") +
                        (error != null ? " — último erro: " + error : " — funcionando");
            }
        }).get(10, TimeUnit.SECONDS);
    }

    // ---------------------------------------------------------------- ciclo

    private boolean configured() {
        return store.has("npsso") || store.has("refresh");
    }

    private void resetSession() {
        access = null; accessExp = 0;
        store.remove("refresh");
        prefs.edit().remove("refreshExp").commit();
        trophySummary = null; titles = null; gameTrophies = null; gameTrophiesFor = null;
        lastPresence = null; error = null; errors = 0; backoffUntil = 0; lastSlow = 0;
    }

    private void tick() {
        try {
            if (!configured()) { publish(); return; }
            long now = System.currentTimeMillis();
            if (now < backoffUntil) return;

            ensureAccess();
            if (accountId == null) loadProfile();

            JSONObject pres = getJson(API + "/userProfile/v1/internal/users/" + accountId +
                    "/basicPresences?type=primary");
            lastPresence = pres.optJSONObject("basicPresence");

            String titleId = currentTitleId();
            boolean changed = titleId != null && !titleId.equals(gameTrophiesFor);
            if (changed || now - lastSlow > SLOW_MS) {
                loadSlow(titleId);
                lastSlow = now;
            }
            trackSession(titleId, now);
            error = null;
            errors = 0;
        } catch (AuthException e) {
            Log.w(TAG, "auth: " + e.getMessage());
            error = "auth";
            errors++;
            backoffUntil = System.currentTimeMillis() + 10 * 60_000;
        } catch (Exception e) {
            Log.w(TAG, "falha: " + e.getClass().getSimpleName() + " " + safe(e.getMessage()));
            error = "net";
            errors++;
            long wait = Math.min(10 * 60_000L, FAST_MS * (1L << Math.min(errors, 5)));
            backoffUntil = System.currentTimeMillis() + wait;
        }
        publish();
    }

    // ---------------------------------------------------------------- autenticação

    private void ensureAccess() throws Exception {
        long now = System.currentTimeMillis();
        if (access != null && now < accessExp - 60_000) return;

        String refresh = store.get("refresh");
        long refreshExp = prefs.getLong("refreshExp", 0);
        if (refresh != null && now < refreshExp - 60_000) {
            try {
                token("refresh_token=" + enc(refresh) + "&grant_type=refresh_token&token_format=jwt&scope=" + enc(SCOPE));
                return;
            } catch (AuthException e) {
                store.remove("refresh");
            }
        }

        String npsso = store.get("npsso");
        if (npsso == null) throw new AuthException("sem NPSSO");
        String code = authorize(npsso);
        token("code=" + enc(code) + "&redirect_uri=" + enc(REDIRECT) + "&grant_type=authorization_code&token_format=jwt");
    }

    private String authorize(String npsso) throws Exception {
        String url = AUTH + "/authorize?access_type=offline&client_id=" + CLIENT_ID +
                "&redirect_uri=" + enc(REDIRECT) + "&response_type=code&scope=" + enc(SCOPE);
        HttpURLConnection c = open(url);
        c.setInstanceFollowRedirects(false);
        c.setRequestProperty("Cookie", "npsso=" + npsso);
        try {
            int code = c.getResponseCode();
            String loc = c.getHeaderField("Location");
            if (loc == null) {
                if (code >= 500) throw new IOException("auth HTTP " + code);
                throw new AuthException("authorize HTTP " + code);
            }
            Matcher m = Pattern.compile("[?&]code=([^&]+)").matcher(loc);
            if (!m.find()) throw new AuthException("NPSSO recusado");
            return m.group(1);
        } finally {
            c.disconnect();
        }
    }

    private void token(String form) throws Exception {
        HttpURLConnection c = open(AUTH + "/token");
        c.setRequestMethod("POST");
        c.setDoOutput(true);
        c.setRequestProperty("Authorization", BASIC);
        c.setRequestProperty("Content-Type", "application/x-www-form-urlencoded");
        try {
            OutputStream os = c.getOutputStream();
            os.write(form.getBytes("UTF-8"));
            os.close();
            int code = c.getResponseCode();
            String body = read(c, code);
            if (code == 400 || code == 401 || code == 403) throw new AuthException("token HTTP " + code);
            if (code >= 300) throw new IOException("token HTTP " + code);
            JSONObject j = new JSONObject(body);
            long now = System.currentTimeMillis();
            access = j.getString("access_token");
            accessExp = now + j.optLong("expires_in", 3600) * 1000L;
            String refresh = j.optString("refresh_token", null);
            if (refresh != null && refresh.length() > 0) {
                store.put("refresh", refresh);
                prefs.edit().putLong("refreshExp",
                        now + j.optLong("refresh_token_expires_in", 5_000_000L) * 1000L).commit();
            }
        } finally {
            c.disconnect();
        }
    }

    // ---------------------------------------------------------------- dados

    private void loadProfile() throws Exception {
        try {
            JSONObject p = getJson("https://us-prof.np.community.playstation.net/userProfile/v1/users/me/profile2" +
                    "?fields=onlineId,accountId,avatarUrls").getJSONObject("profile");
            accountId = p.getString("accountId");
            onlineId = p.optString("onlineId", null);
            JSONArray av = p.optJSONArray("avatarUrls");
            if (av != null && av.length() > 0) {
                avatar = av.getJSONObject(av.length() - 1).optString("avatarUrl", null);
            }
        } catch (AuthException e) {
            throw e;
        } catch (Exception e) {
            // Caminho alternativo
            JSONObject me = getJson("https://dms.api.playstation.com/api/v1/devices/accounts/me");
            accountId = me.getString("accountId");
            try {
                JSONObject p = getJson(API + "/userProfile/v1/internal/users/" + accountId + "/profiles");
                onlineId = p.optString("onlineId", onlineId);
                JSONArray av = p.optJSONArray("avatars");
                if (av != null && av.length() > 0) {
                    avatar = av.getJSONObject(av.length() - 1).optString("url", avatar);
                }
            } catch (Exception ignored) { }
        }
        prefs.edit().putString("accountId", accountId).putString("onlineId", onlineId)
                .putString("avatar", avatar).commit();
    }

    private void loadSlow(String currentTitleId) {
        try {
            trophySummary = getJson(API + "/trophy/v1/users/me/trophySummary");
        } catch (Exception e) { Log.w(TAG, "trophySummary: " + e.getClass().getSimpleName()); }
        try {
            titles = getJson(API + "/gamelist/v2/users/me/titles?categories=ps4_game,ps5_native_game&limit=12&offset=0")
                    .optJSONArray("titles");
        } catch (Exception e) { Log.w(TAG, "gamelist: " + e.getClass().getSimpleName()); }

        String tid = currentTitleId;
        if (tid == null && titles != null && titles.length() > 0) {
            tid = titles.optJSONObject(0).optString("titleId", null);
        }
        if (tid != null) {
            try {
                JSONObject j = getJson(API + "/trophy/v1/users/me/titles/trophyTitles?npTitleIds=" + enc(tid));
                JSONArray ts = j.optJSONArray("titles");
                JSONObject t = ts != null && ts.length() > 0 ? ts.getJSONObject(0) : null;
                JSONArray tt = t != null ? t.optJSONArray("trophyTitles") : null;
                gameTrophies = tt != null && tt.length() > 0 ? tt.getJSONObject(0) : null;
            } catch (Exception e) {
                gameTrophies = null;
            }
            gameTrophiesFor = tid;
        }
    }

    private String currentTitleId() {
        JSONObject g = currentGame();
        return g == null ? null : g.optString("npTitleId", null);
    }

    private JSONObject currentGame() {
        if (lastPresence == null) return null;
        JSONArray list = lastPresence.optJSONArray("gameTitleInfoList");
        if (list == null || list.length() == 0) return null;
        return list.optJSONObject(0);
    }

    /**
     * Sessão = desde quando vemos este jogo aberto. Se o painel não estava olhando
     * (TV desligada ou em outro app) quando o jogo começou, o início é marcado como
     * aproximado ("pelo menos").
     */
    private void trackSession(String titleId, long now) {
        boolean watching = lastOkTick > 0 && now - lastOkTick <= SESSION_GAP_MS;
        lastOkTick = now;
        String prevTitle = prefs.getString("sessTitle", null);
        if (titleId == null) {
            if (prevTitle != null) prefs.edit().remove("sessTitle").remove("sessStart").remove("sessApprox").apply();
        } else if (!titleId.equals(prevTitle)) {
            prefs.edit().putString("sessTitle", titleId).putLong("sessStart", now)
                    .putBoolean("sessApprox", !watching).apply();
        }
    }

    // ---------------------------------------------------------------- estado para a página

    private void publish() {
        try {
            JSONObject s = new JSONObject();
            s.put("configured", configured());
            s.put("updatedAt", System.currentTimeMillis());
            if (error != null) s.put("error", error);
            if (!configured()) { stateJson = s.toString(); return; }

            JSONObject user = new JSONObject();
            user.put("onlineId", onlineId);
            user.put("avatar", avatar);
            s.put("user", user);

            String status = "unknown";
            JSONObject game = null;
            boolean isCurrent = false;
            if (lastPresence != null) {
                JSONObject ppi = lastPresence.optJSONObject("primaryPlatformInfo");
                String online = ppi != null ? ppi.optString("onlineStatus", "") : "";
                JSONObject cur = currentGame();
                status = cur != null ? "playing" : ("online".equals(online) ? "online" : "offline");
                if (ppi != null) {
                    s.put("platform", ppi.optString("platform", null));
                    s.put("lastOnline", ppi.optString("lastOnlineDate", null));
                }
                if (cur != null) {
                    isCurrent = true;
                    game = new JSONObject();
                    game.put("titleId", cur.optString("npTitleId", null));
                    game.put("name", cur.optString("titleName", null));
                    game.put("cover", firstNonEmpty(cur.optString("conceptIconUrl", ""), cur.optString("npTitleIconUrl", "")));
                    game.put("platform", cur.optString("launchPlatform", cur.optString("format", null)));
                    if (game.optString("titleId", "").equals(prefs.getString("sessTitle", null))) {
                        game.put("sessionStart", prefs.getLong("sessStart", 0));
                        game.put("sessionApprox", prefs.getBoolean("sessApprox", false));
                    }
                }
            }
            s.put("status", status);

            // Completa com a lista de jogos (capa e tempo total), ou usa o último jogado.
            JSONObject entry = null;
            if (titles != null) {
                String tid = game != null ? game.optString("titleId", "") : null;
                for (int i = 0; i < titles.length(); i++) {
                    JSONObject t = titles.optJSONObject(i);
                    if (t == null) continue;
                    if (tid == null || tid.equals(t.optString("titleId"))) { entry = t; break; }
                    if (game != null && game.optString("name", "").equalsIgnoreCase(t.optString("name"))) { entry = t; break; }
                }
            }
            if (game == null && entry != null) {
                game = new JSONObject();
                game.put("titleId", entry.optString("titleId", null));
                game.put("name", firstNonEmpty(entry.optString("localizedName", ""), entry.optString("name", "")));
            }
            if (game != null && entry != null) {
                String cover = firstNonEmpty(entry.optString("localizedImageUrl", ""), entry.optString("imageUrl", ""));
                if (cover != null) game.put("cover", cover);
                game.put("totalSeconds", isoDuration(entry.optString("playDuration", "")));
                game.put("lastPlayed", entry.optString("lastPlayedDateTime", null));
                game.put("playCount", entry.optInt("playCount", 0));
            }
            if (game != null && gameTrophies != null && game.optString("titleId", "").equals(gameTrophiesFor)) {
                JSONObject gt = new JSONObject();
                gt.put("progress", gameTrophies.optInt("progress", 0));
                gt.put("earned", gameTrophies.optJSONObject("earnedTrophies"));
                gt.put("defined", gameTrophies.optJSONObject("definedTrophies"));
                game.put("trophies", gt);
                if (!game.has("cover") || game.optString("cover", "").length() == 0) {
                    game.put("cover", gameTrophies.optString("trophyTitleIconUrl", null));
                }
            }
            if (game != null) {
                game.put("current", isCurrent);
                s.put("game", game);
            }

            if (trophySummary != null) {
                JSONObject t = new JSONObject();
                t.put("level", trophySummary.optInt("trophyLevel", 0));
                t.put("progress", trophySummary.optInt("progress", 0));
                t.put("tier", trophySummary.optInt("tier", 0));
                t.put("earned", trophySummary.optJSONObject("earnedTrophies"));
                s.put("trophies", t);
            }

            JSONArray recent = new JSONArray();
            if (titles != null) {
                for (int i = 0; i < titles.length() && recent.length() < 6; i++) {
                    JSONObject t = titles.optJSONObject(i);
                    if (t == null) continue;
                    JSONObject r = new JSONObject();
                    r.put("name", firstNonEmpty(t.optString("localizedName", ""), t.optString("name", "")));
                    r.put("image", firstNonEmpty(t.optString("localizedImageUrl", ""), t.optString("imageUrl", "")));
                    r.put("seconds", isoDuration(t.optString("playDuration", "")));
                    r.put("last", t.optString("lastPlayedDateTime", null));
                    recent.put(r);
                }
            }
            s.put("recent", recent);
            stateJson = s.toString();
        } catch (Exception e) {
            Log.w(TAG, "publish: " + e);
        }
    }

    // ---------------------------------------------------------------- HTTP

    private JSONObject getJson(String url) throws Exception {
        for (int attempt = 0; attempt < 2; attempt++) {
            HttpURLConnection c = open(url);
            c.setRequestProperty("Authorization", "Bearer " + access);
            try {
                int code = c.getResponseCode();
                if (code == 401 && attempt == 0) {
                    access = null;
                    ensureAccess();
                    continue;
                }
                String body = read(c, code);
                if (code == 401 || code == 403) throw new AuthException("HTTP " + code);
                if (code >= 300) throw new IOException("HTTP " + code + " " + path(url));
                return new JSONObject(body);
            } finally {
                c.disconnect();
            }
        }
        throw new AuthException("sem acesso");
    }

    private static HttpURLConnection open(String url) throws IOException {
        HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
        c.setConnectTimeout(8000);
        c.setReadTimeout(10000);
        c.setUseCaches(false);
        c.setRequestProperty("Accept", "application/json");
        c.setRequestProperty("Accept-Language", "pt-BR,pt;q=0.9,en;q=0.5");
        return c;
    }

    private static String read(HttpURLConnection c, int code) throws IOException {
        InputStream in = code >= 400 ? c.getErrorStream() : c.getInputStream();
        if (in == null) return "";
        ByteArrayOutputStream bo = new ByteArrayOutputStream();
        byte[] buf = new byte[8192];
        int n;
        while ((n = in.read(buf)) > 0) bo.write(buf, 0, n);
        in.close();
        return bo.toString("UTF-8");
    }

    // ---------------------------------------------------------------- util

    private static String enc(String s) {
        try { return URLEncoder.encode(s, "UTF-8").replace("+", "%20"); } catch (Exception e) { return s; }
    }

    private static String path(String url) {
        int q = url.indexOf('?');
        String p = q > 0 ? url.substring(0, q) : url;
        return p.replaceAll("users/[0-9]+", "users/…");
    }

    private static String safe(String s) {
        return s == null ? "" : s.replaceAll("[A-Za-z0-9]{40,}", "…");
    }

    private static String firstNonEmpty(String a, String b) {
        if (a != null && a.length() > 0) return a;
        if (b != null && b.length() > 0) return b;
        return null;
    }

    /** "PT228H56M33S" -> segundos */
    static long isoDuration(String s) {
        if (s == null) return 0;
        Matcher m = Pattern.compile("P(?:(\\d+)D)?T?(?:(\\d+)H)?(?:(\\d+)M)?(?:(\\d+)(?:\\.\\d+)?S)?").matcher(s);
        if (!m.matches()) return 0;
        long d = m.group(1) != null ? Long.parseLong(m.group(1)) : 0;
        long h = m.group(2) != null ? Long.parseLong(m.group(2)) : 0;
        long mi = m.group(3) != null ? Long.parseLong(m.group(3)) : 0;
        long se = m.group(4) != null ? Long.parseLong(m.group(4)) : 0;
        return ((d * 24 + h) * 60 + mi) * 60 + se;
    }

    static long parseIso(String s) {
        if (s == null) return 0;
        try {
            String clean = s.replaceAll("\\.\\d+", "").replace("Z", "+0000");
            SimpleDateFormat f = new SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ssZ", Locale.US);
            f.setTimeZone(TimeZone.getTimeZone("UTC"));
            Date d = f.parse(clean);
            return d.getTime();
        } catch (Exception e) {
            return 0;
        }
    }

    static final class AuthException extends Exception {
        AuthException(String m) { super(m); }
    }
}
