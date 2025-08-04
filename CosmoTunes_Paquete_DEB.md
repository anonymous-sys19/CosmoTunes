
# 📦 CosmoTunes - Instalador .deb para Linux

Este proyecto contiene una guía completa para empaquetar tu aplicación PyQt5 llamada **CosmoTunes** en formato `.deb` con ícono, entorno virtual, y entrada en el menú de aplicaciones de KDE/Linux.

---

## 📁 Estructura base

Tu aplicación está organizada así:

```
/home/ghostroot/Escritorio/Music/
├── main.py
├── ui_main.py
├── assets/icon.png
└── .music/           <-- Entorno virtual de Python
```

---

## 🛠️ 1. Crear estructura del paquete `.deb`

```bash
mkdir -p ~/cosmotunes-deb/DEBIAN
mkdir -p ~/cosmotunes-deb/usr/share/applications
mkdir -p ~/cosmotunes-deb/usr/share/icons/hicolor/256x256/apps
mkdir -p ~/cosmotunes-deb/usr/share/cosmotunes
```

---

## 📝 2. Archivo de control Debian

Crea el archivo:

`~/cosmotunes-deb/DEBIAN/control`

```deb
Package: cosmotunes
Version: 1.0
Section: sound
Priority: optional
Architecture: all
Depends: python3, python3-pyqt5, vlc, python3-mutagen
Maintainer: GhostRoot
Description: Reproductor multimedia elegante llamado CosmoTunes.
```

---

## 🖼️ 3. Copiar ícono

```bash
cp /home/ghostroot/Escritorio/Music/assets/icon.png ~/cosmotunes-deb/usr/share/icons/hicolor/256x256/apps/cosmotunes.png
```

---

## 🧭 4. Crear acceso al menú

Archivo:

`~/cosmotunes-deb/usr/share/applications/cosmotunes.desktop`

```ini
[Desktop Entry]
Name=CosmoTunes
Comment=Reproductor multimedia PyQt5
Exec=/usr/share/cosmotunes/run.sh
Icon=cosmotunes
Terminal=false
Type=Application
Categories=AudioVideo;Player;Music;
```

---

## 🐍 5. Crear script de arranque

Archivo:

`~/cosmotunes-deb/usr/share/cosmotunes/run.sh`

```bash
#!/bin/bash
source /usr/share/cosmotunes/.music/bin/activate
python3 /usr/share/cosmotunes/main.py
```

Hazlo ejecutable:

```bash
chmod +x ~/cosmotunes-deb/usr/share/cosmotunes/run.sh
```

---

## 📦 6. Copiar el proyecto completo

```bash
cp -r /home/ghostroot/Escritorio/Music/* ~/cosmotunes-deb/usr/share/cosmotunes/
```

---

## 🧰 7. Construir el paquete `.deb`

```bash
cd ~
dpkg-deb --build cosmotunes-deb
mv cosmotunes-deb.deb ~/Escritorio/cosmotunes.deb
```

---

## 📥 8. Instalar el paquete

```bash
sudo dpkg -i ~/Escritorio/cosmotunes.deb
```

---

## 🧼 9. Corregir errores de dependencias

Si ves error como `cosmotunes depende de mutagen`, ejecutá:

```bash
sudo apt install python3-mutagen
```

Y luego:

```bash
sudo dpkg --configure cosmotunes
```

---

## 🎨 10. Corregir ícono que no aparece en el menú

Verifica que el ícono esté en:

```
/usr/share/icons/hicolor/256x256/apps/cosmotunes.png
```

Si no aparece:

```bash
sudo gtk-update-icon-cache /usr/share/icons/hicolor
kbuildsycoca5
```

---

## ❌ 11. Desinstalar CosmoTunes (si lo necesitás)

```bash
sudo dpkg -r cosmotunes
```

---

## 🔄 ¿Cómo actualizar CosmoTunes?

Cuando hagas cambios en el proyecto original:

1. **Reemplazá la carpeta de destino** con la versión nueva:

```bash
rm -rf ~/cosmotunes-deb/usr/share/cosmotunes/*
cp -r /home/ghostroot/Escritorio/Music/* ~/cosmotunes-deb/usr/share/cosmotunes/
```

2. **Recreá el `.deb`**:

```bash
dpkg-deb --build ~/cosmotunes-deb
mv ~/cosmotunes-deb.deb ~/Escritorio/cosmotunes.deb
```

3. **Reinstalalo**:

```bash
sudo dpkg -i ~/Escritorio/cosmotunes.deb
```

Esto mantendrá el acceso en el menú, íconos y configuración.

---
