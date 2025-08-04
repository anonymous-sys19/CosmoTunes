#!/bin/bash
# ─── Actualizador de CosmoTunes ─────────────────────────────
# Reemplaza el contenido del paquete y reconstruye el .deb

SOURCE_DIR="/home/ghostroot/Escritorio/Music"
TARGET_DIR="$HOME/cosmotunes-deb/usr/share/cosmotunes"

echo "[*] Limpiando destino anterior..."
rm -rf "$TARGET_DIR"/*
echo "[+] Copiando nueva versión desde $SOURCE_DIR"
cp -r "$SOURCE_DIR"/* "$TARGET_DIR"

echo "[*] Reconstruyendo paquete..."
dpkg-deb --build "$HOME/cosmotunes-deb"
mv "$HOME/cosmotunes-deb.deb" "$HOME/Escritorio/cosmotunes.deb"

echo "[*] Reinstalando .deb..."
sudo dpkg -i "$HOME/Escritorio/cosmotunes.deb"

echo "[✔] Actualización completa."
