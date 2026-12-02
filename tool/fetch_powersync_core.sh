#!/bin/sh
# Downloads the PowerSync SQLite extension so `flutter test` can run on a Mac host.
# Keep VERSION in step with powersync_flutter_libs (see its android/build.gradle).
set -eu
VERSION=v0.4.11
cd "$(dirname "$0")/.."
case "$(uname -m)" in
  arm64) ARCH=aarch64 ;;
  x86_64) ARCH=x64 ;;
  *) echo "Unsupported architecture" >&2; exit 1 ;;
esac
curl -fsSL -o libpowersync.dylib \
  "https://github.com/powersync-ja/powersync-sqlite-core/releases/download/$VERSION/libpowersync_$ARCH.macos.dylib"
echo "libpowersync.dylib $VERSION ready"
