#!/usr/bin/env bash
# Compila o Lobby sem Gradle (só aapt + javac + dx + apksigner).
# Requisitos (Ubuntu): android-sdk-platform-23 aapt dalvik-exchange zipalign apksigner, JDK 17+.
set -euo pipefail
cd "$(dirname "$0")"

ANDROID_JAR=${ANDROID_JAR:-/usr/lib/android-sdk/platforms/android-23/android.jar}
VERSION_CODE=${VERSION_CODE:-1}
VERSION_NAME=${VERSION_NAME:-1.0}
KEYSTORE=${KEYSTORE:-$HOME/.lobby/lobby-release.jks}
OUT=build
rm -rf "$OUT" && mkdir -p "$OUT/gen" "$OUT/classes"

echo "> recursos"
aapt package -f -m -J "$OUT/gen" -M app/AndroidManifest.xml -S app/res -I "$ANDROID_JAR"

echo "> java"
find app/src "$OUT/gen" -name '*.java' > "$OUT/sources.txt"
javac -nowarn -Xlint:-options -source 8 -target 8 -encoding UTF-8 \
  -bootclasspath "$ANDROID_JAR" -d "$OUT/classes" @"$OUT/sources.txt"

echo "> dex"
dalvik-exchange --dex --min-sdk-version=23 --output="$OUT/classes.dex" "$OUT/classes"

echo "> apk"
aapt package -f -0 arsc -M app/AndroidManifest.xml -S app/res -A app/assets -I "$ANDROID_JAR" \
  --min-sdk-version 23 --target-sdk-version 34 \
  --version-code "$VERSION_CODE" --version-name "$VERSION_NAME" \
  -F "$OUT/unsigned.apk"
(cd "$OUT" && aapt add -f unsigned.apk classes.dex >/dev/null)
zipalign -f -p 4 "$OUT/unsigned.apk" "$OUT/aligned.apk"

if [ ! -f "$KEYSTORE" ]; then
  echo "> criando chave de assinatura em $KEYSTORE (guarde-a: atualizações precisam da mesma)"
  mkdir -p "$(dirname "$KEYSTORE")"
  keytool -genkeypair -keystore "$KEYSTORE" -alias lobby -keyalg RSA -keysize 3072 -validity 20000 \
    -storepass lobbylocal -keypass lobbylocal -dname "CN=Lobby TV" >/dev/null 2>&1
fi
apksigner sign --ks "$KEYSTORE" --ks-key-alias lobby --ks-pass pass:lobbylocal --key-pass pass:lobbylocal \
  --out "$OUT/lobby.apk" "$OUT/aligned.apk"
apksigner verify "$OUT/lobby.apk"
ls -l "$OUT/lobby.apk"
