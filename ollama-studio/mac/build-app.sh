#!/bin/sh
# Baut "Ollama Studio.app" auf diesem Mac.  Aufruf:  sh build-app.sh
set -e
cd "$(dirname "$0")"
ROOT="$(cd .. && pwd)"
APP="$ROOT/dist/Ollama Studio.app"

echo "==> Prüfe Werkzeuge"
if ! xcrun --find swiftc >/dev/null 2>&1; then
  echo "Die Apple-Entwicklerwerkzeuge fehlen. Ein Installationsfenster öffnet sich jetzt."
  echo "Installieren Sie sie und führen Sie dieses Skript danach erneut aus."
  xcode-select --install || true
  exit 1
fi

echo "==> Kompiliere App"
rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources/app"
xcrun swiftc -O -o "$APP/Contents/MacOS/OllamaStudio" main.swift \
  -framework Cocoa -framework WebKit -target "$(uname -m)-apple-macos11.0"

echo "==> Kopiere Programmdateien"
cp "$ROOT/server.py" "$APP/Contents/Resources/app/"
cp -R "$ROOT/static" "$APP/Contents/Resources/app/static"
cp Info.plist "$APP/Contents/Info.plist"

echo "==> Erzeuge Symbol"
ICONSET="$(mktemp -d)/AppIcon.iconset"
mkdir -p "$ICONSET"
for s in 16 32 128 256 512; do
  sips -z $s $s icon.png --out "$ICONSET/icon_${s}x${s}.png" >/dev/null
  d=$((s * 2)); sips -z $d $d icon.png --out "$ICONSET/icon_${s}x${s}@2x.png" >/dev/null
done
iconutil -c icns "$ICONSET" -o "$APP/Contents/Resources/AppIcon.icns"

echo "==> Signiere (lokal, ad-hoc)"
codesign --force --deep --sign - "$APP"

echo ""
echo "Fertig: $APP"
[ -n "$CI" ] && exit 0
printf "In den Programme-Ordner kopieren? [j/N] "
read -r answer || answer=""
case "$answer" in
  j|J|y|Y)
    rm -rf "/Applications/Ollama Studio.app"
    cp -R "$APP" /Applications/
    echo "Installiert: /Applications/Ollama Studio.app"
    open -R "/Applications/Ollama Studio.app" ;;
  *) open -R "$APP" ;;
esac
