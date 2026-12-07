package app.lobby.tv;

import android.content.Context;
import android.content.SharedPreferences;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import android.util.Base64;

import java.nio.charset.Charset;
import java.security.KeyStore;

import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

/**
 * Guarda segredos (NPSSO e refresh token da PSN) cifrados com AES-256-GCM.
 * A chave vive no Android Keystore da TV: não pode ser exportada, não vai para
 * backup e não sai do aparelho. Sem ela, o arquivo de preferências é ilegível.
 */
final class SecureStore {
    private static final String ALIAS = "lobby_secrets_v1";
    private static final String PREFS = "lobby_secure";
    private static final Charset UTF8 = Charset.forName("UTF-8");

    private final SharedPreferences prefs;

    SecureStore(Context ctx) {
        prefs = ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
    }

    private SecretKey key() throws Exception {
        KeyStore ks = KeyStore.getInstance("AndroidKeyStore");
        ks.load(null);
        if (ks.containsAlias(ALIAS)) {
            return ((KeyStore.SecretKeyEntry) ks.getEntry(ALIAS, null)).getSecretKey();
        }
        KeyGenerator kg = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore");
        kg.init(new KeyGenParameterSpec.Builder(ALIAS,
                KeyProperties.PURPOSE_ENCRYPT | KeyProperties.PURPOSE_DECRYPT)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                .setKeySize(256)
                .build());
        return kg.generateKey();
    }

    synchronized void put(String name, String value) throws Exception {
        if (value == null) { remove(name); return; }
        Cipher c = Cipher.getInstance("AES/GCM/NoPadding");
        c.init(Cipher.ENCRYPT_MODE, key());
        byte[] ct = c.doFinal(value.getBytes(UTF8));
        String packed = Base64.encodeToString(c.getIV(), Base64.NO_WRAP) + ":" +
                Base64.encodeToString(ct, Base64.NO_WRAP);
        prefs.edit().putString(name, packed).commit();
    }

    synchronized String get(String name) {
        String packed = prefs.getString(name, null);
        if (packed == null) return null;
        try {
            int i = packed.indexOf(':');
            byte[] iv = Base64.decode(packed.substring(0, i), Base64.NO_WRAP);
            byte[] ct = Base64.decode(packed.substring(i + 1), Base64.NO_WRAP);
            Cipher c = Cipher.getInstance("AES/GCM/NoPadding");
            c.init(Cipher.DECRYPT_MODE, key(), new GCMParameterSpec(128, iv));
            return new String(c.doFinal(ct), UTF8);
        } catch (Exception e) {
            // Chave perdida/corrompida: descarta o valor em vez de travar.
            remove(name);
            return null;
        }
    }

    synchronized boolean has(String name) {
        return prefs.contains(name);
    }

    synchronized void remove(String name) {
        prefs.edit().remove(name).commit();
    }

    synchronized void clearAll() {
        prefs.edit().clear().commit();
    }
}
