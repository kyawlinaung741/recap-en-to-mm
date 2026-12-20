#!/bin/bash
set -eu
cd "$(dirname "$0")"
work=${EDGE_WORK:-$PWD/out}
mkdir -p "$work" out/libs
if [ ! -e "$work/py.tar.gz" ]; then
 curl -fsSL https://www.python.org/ftp/python/3.14.2/python-3.14.2-aarch64-linux-android.tar.gz -o "$work/py.tar.gz"
fi
echo "d842ed92a662e41f8008ad2ec6b0cb36e5872c64f073f5abfce7f8279a1c761c  $work/py.tar.gz"|sha256sum -c -
[ -d "$work/prefix" ] || tar xzf "$work/py.tar.gz" -C "$work"
deps=${EDGE_DEPS:-$work/deps}
[ -e "$deps/edge_tts/version.py" ] || python -m pip install --target "$deps" -r requirements.txt
lib="$work/prefix/lib"
bin="$ANDROID_NDK_HOME/toolchains/llvm/prebuilt/linux-x86_64/bin"
"$bin/aarch64-linux-android29-clang" -O2 -fPIC -shared -Wl,-z,max-page-size=16384 -I"$work/prefix/include/python3.14" runtime.c -L"$lib" -lpython3.14 -o out/libs/libedge.so
for n in python3.14 ssl_python crypto_python sqlite3_python; do
 "$bin/llvm-strip" -o "out/libs/lib$n.so" "$lib/lib$n.so"
done
for f in "$lib/python3.14/lib-dynload/"*.so; do
 n=$(basename "$f"); n=${n%%.*}
 case "$n" in *test*|xx*)continue;; esac
 "$bin/llvm-strip" -o "out/libs/libext_$n.so" "$f"
done
python pack.py "$lib/python3.14" "$deps"
