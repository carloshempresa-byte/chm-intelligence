package app.lobby.tv;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;

/**
 * Ao ligar a TV, abre o painel. Quando o Lobby é a tela inicial (launcher de fábrica
 * desativado) o próprio sistema já faz isso; aqui é só um reforço para TVs mais antigas.
 */
public class BootReceiver extends BroadcastReceiver {
    @Override
    public void onReceive(Context context, Intent intent) {
        if (!Intent.ACTION_BOOT_COMPLETED.equals(intent.getAction())) return;
        try {
            Intent i = new Intent(context, MainActivity.class);
            i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            context.startActivity(i);
        } catch (Throwable ignored) {
            // Android 10+ pode bloquear abertura em segundo plano; o HOME cuida disso.
        }
    }
}
