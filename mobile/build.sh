#!/bin/bash
set -eu
cd "$(dirname "$0")"
b=${BT:-$ANDROID_HOME/build-tools/35.0.0}
a=${API:-$ANDROID_HOME/platforms/android-35/android.jar}
out=$PWD/Recap-Myanmar.apk
if [[ ! -f native/out/librecap.so ]]; then bash native/build-native.sh; fi
if [[ ! -f edge/out/edge.zip ]]; then bash edge/build.sh; fi
tmp=$(mktemp -d)
"$b/aapt2" compile --dir res -o "$tmp/res.zip"
"$b/aapt2" link -I "$a" --manifest AndroidManifest.xml -o "$tmp/app.apk" "$tmp/res.zip"
compiler=(javac)
if [[ -n ${ECJ:-} ]]; then compiler=(java -jar "$ECJ"); fi
"${compiler[@]}" -encoding UTF-8 -source 8 -target 8 -classpath "$a" -d "$tmp" *.java
"$b/d8" --min-api 29 --lib "$a" --output "$tmp" "$tmp"/mm/recap/studio/*.class
mkdir -p "$tmp/lib/arm64-v8a" "$tmp/assets"
cp edge/out/libs/*.so "$tmp/lib/arm64-v8a/"
cp edge/out/edge.zip "$tmp/assets/"
cp native/out/librecap.so "$tmp/lib/arm64-v8a/"
cp native/WHISPER-LICENSE.txt "$tmp/assets/"
cd "$tmp"
zip -q app.apk classes.dex lib/arm64-v8a/*.so assets/edge.zip assets/WHISPER-LICENSE.txt
"$b/zipalign" -f 4 app.apk aligned.apk
key=${DEBUG_KEY:-$HOME/.recap-debug.jks}
if [[ ! -e "$key" ]]; then
 keytool -genkeypair -alias debug -keyalg RSA -keystore "$key" -storepass android -keypass android -dname CN=Debug -validity 10000
fi
"$b/apksigner" sign --ks "$key" --ks-pass pass:android --out "$out" aligned.apk
"$b/apksigner" verify --verbose "$out"
"$b/aapt2" dump badging "$out" | head
