package app.lobby.tv;

import android.content.Context;
import android.util.Log;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.Iterator;
import java.util.concurrent.Callable;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

/**
 * Lê o uso dos planos do Claude (claude.ai) e do Grok (grok.com), direto da TV.
 *
 * Nenhum dos dois tem API oficial para isso: a TV consulta os mesmos endereços que os
 * sites usam para mostrar "uso" ao usuário logado, com o cookie de sessão de cada um.
 * Os cookies ficam só no SecureStore (cifrados pelo Keystore). Se o site mudar o
 * formato, o cartão mostra "indisponível" e o resto do painel segue normal.
 */
final class AiUsageClient {
    private static final String TAG = "LobbyAI";
    private static final long EVERY_MS = 5 * 60_000;
    private static final String UA =
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36";

    static final String CLAUDE = "claude_session";
    static final String GROK = "grok_cookie";

    private static AiUsageClient instance;

    static synchronized AiUsageClient get(Context c) {
        if (instance == null) instance = new AiUsageClient(c.getApplicationContext());
        return instance;
    }

    private final SecureStore store;
    private final ScheduledExecutorService exec = Executors.newSingleThreadScheduledExecutor();
    private ScheduledFuture<?> loop;
    private volatile String stateJson = "{}";
    private String claudeOrg;
    private JSONObject claude, grok;
    private String claudeErr, grokErr;

    private AiUsageClient(Context ctx) {
        store = new SecureStore(ctx);
    }

    String state() { return stateJson; }

    synchronized void start() {
        if (loop == null) {
            loop = exec.scheduleWithFixedDelay(new Runnable() {
                public void run() { tick(); }
            }, 0, EVERY_MS, TimeUnit.MILLISECONDS);
        }
    }

    synchronized void stop() {
        if (loop != null) { loop.cancel(false); loop = null; }
    }

    /** Grava o segredo, testa e responde "ok: ..." ou "erro: ...". */
    String setSecret(final String key, final String raw) throws Exception {
        return exec.submit(new Callable<String>() {
            public String call() throws Exception {
                String v = raw == null ? "" : raw.trim();
                if (v.startsWith("\"") && v.endsWith("\"") && v.length() > 1) v = v.substring(1, v.length() - 1);
                if (CLAUDE.equals(key)) {
                    if (v.startsWith("sessionKey=")) v = v.substring("sessionKey=".length());
                    if (!v.startsWith("sk-ant-")) return "erro: o sessionKey do Claude começa com sk-ant-. Nada foi gravado.";
                    store.put(CLAUDE, v);
                    claudeOrg = null;
                    tickClaude();
                    publish();
                    return claudeErr == null ? "ok: Claude conectado — " + summary(claude) : "erro: Claude — " + claudeErr;
                } else {
                    if (v.length() < 20) return "erro: cookie do Grok curto demais. Nada foi gravado.";
                    store.put(GROK, v);
                    tickGrok();
                    publish();
                    return grokErr == null ? "ok: Grok conectado — " + summary(grok) : "erro: Grok — " + grokErr;
                }
            }
        }).get(30, TimeUnit.SECONDS);
    }

    String clear(final String key) throws Exception {
        return exec.submit(new Callable<String>() {
            public String call() {
                store.remove(key);
                if (CLAUDE.equals(key)) { claude = null; claudeErr = null; claudeOrg = null; }
                else { grok = null; grokErr = null; }
                publish();
                return "ok: apagado desta TV";
            }
        }).get(10, TimeUnit.SECONDS);
    }

    String status() throws Exception {
        return exec.submit(new Callable<String>() {
            public String call() {
                tick();
                return "ok: Claude " + (store.has(CLAUDE) ? (claudeErr == null ? summary(claude) : "erro " + claudeErr) : "não configurado") +
                        " | Grok " + (store.has(GROK) ? (grokErr == null ? summary(grok) : "erro " + grokErr) : "não configurado");
            }
        }).get(40, TimeUnit.SECONDS);
    }

    private void tick() {
        if (store.has(CLAUDE)) tickClaude(); else { claude = null; claudeErr = null; }
        if (store.has(GROK)) tickGrok(); else { grok = null; grokErr = null; }
        publish();
    }

    // ---------------------------------------------------------------- Claude

    private void tickClaude() {
        try {
            String key = store.get(CLAUDE);
            if (key == null) throw new IOException("sem sessão");
            String cookie = "sessionKey=" + key;
            if (claudeOrg == null) {
                String body = http("GET", "https://claude.ai/api/organizations", cookie, null, null);
                JSONArray orgs = new JSONArray(body);
                // Prefere a organização com plano de chat (a pessoal), senão a primeira.
                for (int i = 0; i < orgs.length() && claudeOrg == null; i++) {
                    JSONObject o = orgs.getJSONObject(i);
                    JSONArray caps = o.optJSONArray("capabilities");
                    if (caps != null && caps.toString().contains("chat")) claudeOrg = o.optString("uuid", null);
                }
                if (claudeOrg == null && orgs.length() > 0) claudeOrg = orgs.getJSONObject(0).optString("uuid", null);
                if (claudeOrg == null) throw new IOException("nenhuma organização na conta");
            }
            JSONObject u = new JSONObject(http("GET", "https://claude.ai/api/organizations/" + claudeOrg + "/usage", cookie, null, null));
            JSONArray limits = new JSONArray();
            addClaude(limits, u, "five_hour", "Sessão · 5 h");
            addClaude(limits, u, "seven_day", "Semana");
            addClaude(limits, u, "seven_day_opus", "Semana · Opus");
            addClaude(limits, u, "seven_day_sonnet", "Semana · Sonnet");
            Iterator<String> it = u.keys();
            while (it.hasNext()) {
                String k = it.next();
                if (k.equals("five_hour") || k.startsWith("seven_day")) continue;
                addClaude(limits, u, k, k.replace('_', ' '));
            }
            if (limits.length() == 0) throw new IOException("formato desconhecido");
            JSONObject c = new JSONObject();
            c.put("limits", limits);
            c.put("updatedAt", System.currentTimeMillis());
            claude = c;
            claudeErr = null;
        } catch (HttpErr e) {
            claudeErr = e.code == 401 || e.code == 403 ? "sessão expirada ou bloqueada (HTTP " + e.code + ")" : "HTTP " + e.code;
            if (e.code == 404) claudeOrg = null;
        } catch (Exception e) {
            claudeErr = e.getClass().getSimpleName() + (e.getMessage() != null ? ": " + e.getMessage() : "");
            Log.w(TAG, "claude: " + claudeErr);
        }
    }

    private static void addClaude(JSONArray out, JSONObject u, String key, String label) throws Exception {
        JSONObject o = u.optJSONObject(key);
        if (o == null || !o.has("utilization") || o.isNull("utilization")) return;
        double pct = o.optDouble("utilization", 0);
        JSONObject l = new JSONObject();
        l.put("label", label);
        l.put("pct", Math.max(0, Math.min(100, pct)));
        l.put("resetsAt", o.optString("resets_at", null));
        out.put(l);
    }

    // ---------------------------------------------------------------- Grok

    private void tickGrok() {
        try {
            String raw = store.get(GROK);
            if (raw == null) throw new IOException("sem sessão");
            String cookie = raw.contains("=") ? raw : "sso=" + raw + "; sso-rw=" + raw;
            JSONObject r = null;
            HttpErr last = null;
            String[] models = {"grok-4", "grok-3"};
            for (String m : models) {
                try {
                    r = new JSONObject(http("POST", "https://grok.com/rest/rate-limits", cookie,
                            "{\"requestKind\":\"DEFAULT\",\"modelName\":\"" + m + "\"}", "application/json"));
                    break;
                } catch (HttpErr e) {
                    last = e;
                    if (e.code == 401 || e.code == 403) throw e;
                }
            }
            if (r == null) throw last != null ? last : new IOException("sem resposta");
            JSONArray limits = new JSONArray();
            if (r.has("remainingQueries") && r.has("totalQueries")) {
                double total = Math.max(1, r.optDouble("totalQueries", 1));
                double rem = r.optDouble("remainingQueries", 0);
                JSONObject l = new JSONObject();
                long win = r.optLong("windowSizeSeconds", 0);
                l.put("label", win > 0 ? "Janela · " + human(win) : "Consultas");
                l.put("pct", Math.max(0, Math.min(100, (total - rem) * 100 / total)));
                l.put("remaining", (long) rem);
                l.put("total", (long) total);
                long wait = r.optLong("waitTimeSeconds", 0);
                if (wait > 0) l.put("resetsAt", isoIn(wait));
                limits.put(l);
            }
            if (r.has("remainingTokens") && r.has("totalTokens")) {
                double total = Math.max(1, r.optDouble("totalTokens", 1));
                JSONObject l = new JSONObject();
                l.put("label", "Tokens");
                l.put("pct", Math.max(0, Math.min(100, (total - r.optDouble("remainingTokens", 0)) * 100 / total)));
                limits.put(l);
            }
            if (limits.length() == 0) throw new IOException("formato desconhecido");
            JSONObject g = new JSONObject();
            g.put("limits", limits);
            g.put("updatedAt", System.currentTimeMillis());
            grok = g;
            grokErr = null;
        } catch (HttpErr e) {
            grokErr = e.code == 401 || e.code == 403 ? "sessão expirada ou bloqueada (HTTP " + e.code + ")" : "HTTP " + e.code;
        } catch (Exception e) {
            grokErr = e.getClass().getSimpleName() + (e.getMessage() != null ? ": " + e.getMessage() : "");
            Log.w(TAG, "grok: " + grokErr);
        }
    }

    // ---------------------------------------------------------------- estado

    private void publish() {
        try {
            JSONObject s = new JSONObject();
            s.put("claude", provider(CLAUDE, claude, claudeErr));
            s.put("grok", provider(GROK, grok, grokErr));
            stateJson = s.toString();
        } catch (Exception e) {
            Log.w(TAG, "publish: " + e);
        }
    }

    private JSONObject provider(String key, JSONObject data, String err) throws Exception {
        JSONObject p = new JSONObject();
        p.put("configured", store.has(key));
        if (data != null) p.put("limits", data.getJSONArray("limits"));
        if (err != null) p.put("error", err);
        return p;
    }

    private static String summary(JSONObject d) {
        if (d == null) return "sem dados";
        JSONArray a = d.optJSONArray("limits");
        StringBuilder sb = new StringBuilder();
        for (int i = 0; a != null && i < a.length(); i++) {
            JSONObject l = a.optJSONObject(i);
            if (sb.length() > 0) sb.append(", ");
            sb.append(l.optString("label")).append(' ').append(Math.round(l.optDouble("pct"))).append('%');
        }
        return sb.toString();
    }

    private static String human(long s) {
        if (s % 86400 == 0) return (s / 86400) + " d";
        if (s % 3600 == 0) return (s / 3600) + " h";
        return (s / 60) + " min";
    }

    private static String isoIn(long seconds) {
        java.text.SimpleDateFormat f = new java.text.SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss'Z'", java.util.Locale.US);
        f.setTimeZone(java.util.TimeZone.getTimeZone("UTC"));
        return f.format(new java.util.Date(System.currentTimeMillis() + seconds * 1000));
    }

    // ---------------------------------------------------------------- HTTP

    static final class HttpErr extends IOException {
        final int code;
        HttpErr(int c) { super("HTTP " + c); code = c; }
    }

    private static String http(String method, String url, String cookie, String body, String type) throws IOException {
        HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
        c.setConnectTimeout(8000);
        c.setReadTimeout(12000);
        c.setUseCaches(false);
        c.setRequestMethod(method);
        c.setRequestProperty("Cookie", cookie);
        c.setRequestProperty("User-Agent", UA);
        c.setRequestProperty("Accept", "application/json");
        c.setRequestProperty("Accept-Language", "pt-BR,pt;q=0.9,en;q=0.8");
        try {
            if (body != null) {
                c.setDoOutput(true);
                c.setRequestProperty("Content-Type", type);
                c.setRequestProperty("Origin", url.substring(0, url.indexOf('/', 8)));
                OutputStream os = c.getOutputStream();
                os.write(body.getBytes("UTF-8"));
                os.close();
            }
            int code = c.getResponseCode();
            if (code >= 300) throw new HttpErr(code);
            InputStream in = c.getInputStream();
            ByteArrayOutputStream bo = new ByteArrayOutputStream();
            byte[] buf = new byte[8192];
            int n;
            while ((n = in.read(buf)) > 0) bo.write(buf, 0, n);
            in.close();
            return bo.toString("UTF-8");
        } finally {
            c.disconnect();
        }
    }
}
