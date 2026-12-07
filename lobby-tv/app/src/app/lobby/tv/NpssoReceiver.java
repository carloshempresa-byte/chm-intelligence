package app.lobby.tv;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;

/**
 * Recebe o NPSSO enviado do PC por adb. Protegido pela permissão DUMP no manifesto:
 * só o shell do adb a possui, então nenhum app instalado na TV consegue chamar isto.
 * A resposta volta para o PC no "Broadcast completed: ... data=".
 */
public class NpssoReceiver extends BroadcastReceiver {
    @Override
    public void onReceive(Context context, Intent intent) {
        final PendingResult pr = goAsync();
        final Context app = context.getApplicationContext();
        final String action = intent.getAction();
        final String npsso = intent.getStringExtra("npsso");
        new Thread(new Runnable() {
            public void run() {
                String msg;
                try {
                    PsnClient psn = PsnClient.get(app);
                    if ("app.lobby.tv.CLEAR_NPSSO".equals(action)) msg = psn.clear();
                    else if ("app.lobby.tv.STATUS".equals(action)) msg = psn.status();
                    else msg = psn.setNpsso(npsso);
                } catch (Throwable t) {
                    msg = "erro: " + t.getClass().getSimpleName();
                }
                pr.setResultCode(msg.startsWith("ok") ? 1 : 0);
                pr.setResultData(msg);
                pr.finish();
            }
        }, "lobby-npsso").start();
    }
}
