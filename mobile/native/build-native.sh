#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
work=${NATIVE_WORK:-$PWD/out}
mkdir -p "$work"
if [[ ! -e "$work/whisper.tar.gz" ]]; then
 curl -fsSL https://codeload.github.com/ggml-org/whisper.cpp/tar.gz/refs/tags/v1.7.6 -o "$work/whisper.tar.gz"
fi
echo "166140e9a6d8a36f787a2bd77f8f44dd64874f12dd8359ff7c1f4f9acb86202e  $work/whisper.tar.gz" | sha256sum -c -
tar xzf "$work/whisper.tar.gz" -C "$work"
cmake -S . -B "$work/build" -G Ninja -DWHISPER_SOURCE="$work/whisper.cpp-1.7.6" \
  -DCMAKE_TOOLCHAIN_FILE="$ANDROID_NDK_HOME/build/cmake/android.toolchain.cmake" \
  -DANDROID_ABI=arm64-v8a -DANDROID_PLATFORM=android-29 -DANDROID_STL=c++_static \
  -DANDROID_SUPPORT_FLEXIBLE_PAGE_SIZES=ON -DCMAKE_BUILD_TYPE=Release
cmake --build "$work/build" --target recap -j2
mkdir -p out
"$ANDROID_NDK_HOME"/toolchains/llvm/prebuilt/*/bin/llvm-strip -o out/librecap.so "$work/build/librecap.so"
