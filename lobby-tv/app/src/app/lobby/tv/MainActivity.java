package app.lobby.tv;

import android.app.Activity;
import android.content.Intent;
import android.graphics.Color;
import android.os.Bundle;
import android.view.KeyEvent;
import android.view.View;
import android.view.WindowManager;
import android.webkit.JavascriptInterface;
import android.webkit.WebChromeClient;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

/** Tela inicial: um WebView em tela cheia com o painel, mais a ponte para os dados nativos. */
public class MainActivity extends Activity {
    private static final String PAGE = "file:///android_asset/web/index.html";

    private WebView web;
    private AppCatalog apps;
    private PsnClient psn;
    private AiUsageClient ai;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON
                | WindowManager.LayoutParams.FLAG_FULLSCREEN);
        apps = new AppCatalog(this);
        psn = PsnClient.get(this);
        ai = AiUsageClient.get(this);

        web = new WebView(this);
        web.setBackgroundColor(Color.BLACK);
        web.setFocusable(true);
        web.setFocusableInTouchMode(true);
        web.setVerticalScrollBarEnabled(false);
        web.setHorizontalScrollBarEnabled(false);
        web.setOverScrollMode(View.OVER_SCROLL_NEVER);

        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setSupportZoom(false);
        s.setBuiltInZoomControls(false);
        s.setTextZoom(100);
        s.setMediaPlaybackRequiresUserGesture(true);
        s.setAllowContentAccess(false);
        s.setAllowFileAccess(false); // assets continuam acessíveis

        web.setWebChromeClient(new WebChromeClient());
        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView v, String url) {
                return !url.startsWith("file:///android_asset/");
            }
        });
        web.addJavascriptInterface(new Bridge(), "Lobby");
        setContentView(web);
        web.loadUrl(PAGE);
        web.requestFocus();
        immersive();
    }

    private void immersive() {
        getWindow().getDecorView().setSystemUiVisibility(
                View.SYSTEM_UI_FLAG_FULLSCREEN | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                        | View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY | View.SYSTEM_UI_FLAG_LAYOUT_STABLE);
    }

    @Override
    protected void onStart() {
        super.onStart();
        psn.start();
        ai.start();
        apps.refreshAsync(new Runnable() {
            public void run() { js("window.lobbyAppsChanged && lobbyAppsChanged()"); }
        });
    }

    @Override
    protected void onResume() {
        super.onResume();
        immersive();
        web.onResume();
        web.requestFocus();
        js("window.lobbyResume && lobbyResume()");
    }

    @Override
    protected void onPause() {
        web.onPause();
        super.onPause();
    }

    @Override
    protected void onStop() {
        // Fora da tela, não consome rede nem CPU.
        psn.stop();
        ai.stop();
        super.onStop();
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        // Botão Home pressionado com o painel já aberto: fecha a faixa de apps.
        js("window.lobbyHome && lobbyHome()");
    }

    @Override
    public void onBackPressed() {
        // Somos a tela inicial: o Voltar só fecha a faixa de apps, nunca sai.
        js("window.lobbyBack && lobbyBack()");
    }

    @Override
    public boolean dispatchKeyEvent(KeyEvent e) {
        if (e.getKeyCode() == KeyEvent.KEYCODE_BACK) {
            if (e.getAction() == KeyEvent.ACTION_UP) onBackPressed();
            return true;
        }
        return super.dispatchKeyEvent(e);
    }

    @Override
    protected void onDestroy() {
        if (web != null) {
            web.removeJavascriptInterface("Lobby");
            web.destroy();
        }
        super.onDestroy();
    }

    private void js(final String code) {
        if (web == null) return;
        web.post(new Runnable() {
            public void run() { web.evaluateJavascript(code, null); }
        });
    }

    /** Métodos que a página pode chamar. Nenhum deles expõe credenciais. */
    final class Bridge {
        @JavascriptInterface public String psn() { return psn.state(); }

        @JavascriptInterface public String ai() { return ai.state(); }

        @JavascriptInterface public String apps() { return apps.json(); }

        @JavascriptInterface public void launch(final String id) {
            runOnUiThread(new Runnable() {
                public void run() { apps.launch(MainActivity.this, id); }
            });
        }

        @JavascriptInterface public void refreshPsn() { psn.refreshSoon(); }

        @JavascriptInterface public String version() { return "1.0"; }
    }
}
