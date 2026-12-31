package ua.mediaremote.wear;

import android.content.Context;
import android.content.SharedPreferences;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import android.util.Base64;
import java.security.KeyStore;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import static java.nio.charset.StandardCharsets.UTF_8;

final class Vault {
    private static final String ALIAS = "remote-pairing";
    private final SharedPreferences prefs;

    Vault(Context context) { prefs = context.getSharedPreferences("pairing", 0); }
    String host() { return prefs.getString("host", ""); }
    // The address is not a secret: keep it so that pairing again only needs the PIN.
    void clear() { prefs.edit().remove("iv").remove("data").apply(); }

    private SecretKey key() throws Exception {
        KeyStore store = KeyStore.getInstance("AndroidKeyStore");
        store.load(null);
        if (store.containsAlias(ALIAS)) return (SecretKey) store.getKey(ALIAS, null);
        KeyGenerator g = KeyGenerator.getInstance("AES", "AndroidKeyStore");
        g.init(new KeyGenParameterSpec.Builder(ALIAS,
            KeyProperties.PURPOSE_ENCRYPT | KeyProperties.PURPOSE_DECRYPT)
            .setBlockModes("GCM").setEncryptionPaddings("NoPadding").build());
        return g.generateKey();
    }

    boolean save(String host, String token) {
        try {
            Cipher c = Cipher.getInstance("AES/GCM/NoPadding");
            c.init(Cipher.ENCRYPT_MODE, key());
            c.updateAAD(host.getBytes(UTF_8));
            prefs.edit().putString("host", host)
                .putString("iv", Base64.encodeToString(c.getIV(), Base64.NO_WRAP))
                .putString("data", Base64.encodeToString(c.doFinal(token.getBytes(UTF_8)), Base64.NO_WRAP))
                .apply();
            return true;
        } catch (Exception e) { return false; }
    }

    String read() {
        if (!prefs.contains("data") || !host().equals(Remote.address(host()))) return null;
        try {
            Cipher c = Cipher.getInstance("AES/GCM/NoPadding");
            byte[] iv = Base64.decode(prefs.getString("iv", ""), Base64.NO_WRAP);
            c.init(Cipher.DECRYPT_MODE, key(), new GCMParameterSpec(128, iv));
            c.updateAAD(host().getBytes(UTF_8));
            return new String(c.doFinal(Base64.decode(prefs.getString("data", ""), Base64.NO_WRAP)), UTF_8);
        } catch (Exception e) { clear(); return null; }
    }
}
