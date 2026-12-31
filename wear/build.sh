#!/usr/bin/env bash
# Standalone SDK build for the sideloadable watch preview. JDK 17 or 21, Android SDK 35.
#   ./build.sh                     test, build and sign build/MediaRemote-Wear.apk
#   ./build.sh test                unit tests only (no Android SDK needed)
#   ./build.sh test 192.168.0.5:8765 123456
#                                  also drive a real server: only use one started with --dummy
set -euo pipefail
cd "$(dirname "$0")"
umask 077
out=build
mkdir -p "$out"/{lib,classes,test}
dep() {
  local file="$out/lib/${1##*/}.jar"
  if [[ ! -f $file ]]; then
    # Maven Central, then Google's official mirror of it. The checksum below decides either way.
    curl -fsSL "https://repo1.maven.org/maven2/$1.jar" -o "$file.part" ||
      curl -fsSL "https://maven-central.storage-download.googleapis.com/maven2/$1.jar" -o "$file.part"
    mv "$file.part" "$file"
  fi
  echo "$2  $file" | sha256sum --check --quiet
}
dep com/squareup/okhttp3/okhttp/4.12.0/okhttp-4.12.0 b1050081b14bb7a3a7e55a4d3ef01b5dcfabc453b4573a4fc019767191d5f4e0
dep com/squareup/okio/okio-jvm/3.6.0/okio-jvm-3.6.0 67543f0736fc422ae927ed0e504b98bc5e269fda0d3500579337cb713da28412
dep org/jetbrains/kotlin/kotlin-stdlib/1.9.22/kotlin-stdlib-1.9.22 6abe146c27864138b874ccccfe5f534e3eb923c99a1b7b5d45494ee5694f3e0a
dep org/json/json/20250517/json-20250517 3ea61b2a06e31edf1c91134fe9106b0ebb16628be169f3db75bc7a2b06b45796
src=src/main/java/ua/mediaremote/wear
find build/test -name '*.class' -delete
javac -Xlint:-options --release 8 -encoding UTF-8 -cp 'build/lib/*' -d build/test "$src"/{Remote,Motion,Pad}.java tests/*.java
java -ea -cp 'build/test:build/lib/*' ua.mediaremote.wear.Tests "${@:2}"
if [[ ${1:-} = test ]]; then exit; fi

sdk="${ANDROID_HOME:?Set ANDROID_HOME}"
tools="$sdk/build-tools/35.0.0"
api="$sdk/platforms/android-35/android.jar"
"$tools/aapt2" compile --dir src/main/res -o build/res.zip
"$tools/aapt2" link -I "$api" -A src/main/assets --manifest src/main/AndroidManifest.xml -o build/base.apk build/res.zip
find build/classes -name '*.class' -delete
javac -Xlint:-options -encoding UTF-8 -source 8 -target 8 -bootclasspath "$api:$tools/core-lambda-stubs.jar" \
  -cp 'build/lib/*' -d build/classes "$src"/*.java
jar cf build/app.jar -C build/classes .
"$tools/d8" --min-api 30 --lib "$api" --output build build/app.jar build/lib/{okhttp,okio,kotlin}*.jar
(cd build && zip -q base.apk classes.dex)
"$tools/zipalign" -f 4 build/base.apk build/aligned.apk
key=build/preview.jks
if [[ ! -f $key ]]; then
  keytool -genkeypair -keystore "$key" -storepass android -keypass android \
    -alias preview -keyalg RSA -keysize 3072 -validity 3650 -dname 'CN=Media Remote Wear Preview'
fi
apk=build/MediaRemote-Wear.apk
"$tools/apksigner" sign --ks "$key" --ks-pass pass:android --out "$apk" build/aligned.apk
"$tools/apksigner" verify --verbose "$apk"
sha256sum "$apk"
