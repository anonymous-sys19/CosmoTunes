#!/bin/bash
# ─── Generador .deb de Apps PyQt5 con venv ─────────────────────────────
# Uso: ./generar_deb.sh /ruta/a/proyecto NombreApp

PROYECTO="$1"
APPNAME="$2"

if [[ -z "$PROYECTO" || -z "$APPNAME" ]]; then
  echo "Uso: $0 /ruta/proyecto NombreApp"
  exit 1
fi

echo "[*] Generando estructura para $APPNAME..."
WORK="$HOME/${APPNAME,,}-deb"
mkdir -p "$WORK/DEBIAN"
mkdir -p "$WORK/usr/share/applications"
mkdir -p "$WORK/usr/share/icons/hicolor/256x256/apps"
mkdir -p "$WORK/usr/share/${APPNAME,,}"

echo "[*] Creando archivo control..."
cat <<EOF > "$WORK/DEBIAN/control"
Package: ${APPNAME,,}
Version: 1.0
Section: sound
Priority: optional
Architecture: all
Depends: python3, python3-pyqt5, vlc, python3-mutagen
Maintainer: GhostRoot
Description: Aplicación $APPNAME empaquetada con entorno virtual.
EOF

echo "[*] Creando archivo .desktop..."
cat <<EOF > "$WORK/usr/share/applications/${APPNAME,,}.desktop"
[Desktop Entry]
Name=$APPNAME
Comment=App generada automáticamente
Exec=/usr/share/${APPNAME,,}/run.sh
Icon=${APPNAME,,}
Terminal=false
Type=Application
Categories=AudioVideo;Player;Utility;
EOF

echo "[*] Copiando ícono..."
cp "$PROYECTO/assets/icon.png" "$WORK/usr/share/icons/hicolor/256x256/apps/${APPNAME,,}.png"

echo "[*] Generando run.sh para entorno virtual..."
cat <<EOF > "$WORK/usr/share/${APPNAME,,}/run.sh"
#!/bin/bash
source /usr/share/${APPNAME,,}/.music/bin/activate
python3 /usr/share/${APPNAME,,}/main.py
EOF
chmod +x "$WORK/usr/share/${APPNAME,,}/run.sh"

echo "[*] Copiando proyecto completo..."
cp -r "$PROYECTO"/* "$WORK/usr/share/${APPNAME,,}/"

echo "[*] Construyendo .deb final..."
dpkg-deb --build "$WORK"
mv "$WORK.deb" "$HOME/Escritorio/${APPNAME,,}.deb"

echo "[✔] Paquete ${APPNAME,,}.deb generado exitosamente en ~/Escritorio/"
