# 🎬 Editor de Video estilo TouchDesigner — v1.1

**Editor de escritorio para crear visuales y editar video en tiempo real**: una cadena de **48 efectos apilables** con controles finos, modulación reactiva al audio, cámaras en vivo, ventana de proyección, datamosh (simulado y **real**), CRT/VHS, psicodélicos, detección de personas y objetos (YOLO), censura facial y exportación a MP4, AVI y M2T.

Incluye **Datamosh Studio** para editar el movimiento cuadro a cuadro (donante Xvid, edición de cuadros I/P, transiciones por fragmento) y la consola **Video Lab** con 43 presets.

![Captura del editor: esqueleto neón con YOLO sobre un video de personas](docs/captura.jpg)

## ⬇️ Descarga

👉 **[Descargar la última versión](https://github.com/hacastro-ia/editor-video/releases/latest)**

### Windows (recomendado)
- **Instalador** (`EditorVideo-Setup.exe`) → instala en `C:\Program Files\EditorVideo`, crea acceso en Inicio/escritorio y trae desinstalador.
- **Portable** (`EditorVideo.exe`) → solo copiar y ejecutar.

> El ejecutable no está firmado digitalmente: si Windows SmartScreen avisa, pulsa *Más información → Ejecutar de todas formas*.

> Requiere **Windows 10/11 (64 bits)**. Todo el motor (Python + librerías + FFmpeg) va dentro del ejecutable: no instala nada más.

## 🖼️ Galería

| | |
|---|---|
| ![Editor principal](docs/capturas/editor.jpg) **Editor**: abre un video y elige un preset | ![Pantalla CRT](docs/capturas/crt.jpg) **Pantalla CRT**: cámara de tubo con controles finos |
| ![Cámara analógica VHS](docs/capturas/vhs.jpg) **Cámara analógica (VHS / Hi8)**: tracking, eco, color y ruido | ![Campo de partículas](docs/capturas/particulas.jpg) **Campo de partículas**: flujo óptico en tiempo real |
| ![YOLO](docs/capturas/yolo.jpg) **YOLO**: puntos y esqueleto de personas | ![Datamosh Studio](docs/capturas/datamosh-studio.jpg) **Datamosh Studio**: montaje por fragmentos |
| ![Edición I/P](docs/capturas/datamosh-cuadros.jpg) **Edición I/P**: quitar, repetir, forzar I y conservar cuadros |  |

## 🚀 Primeros pasos

1. Ejecutar el programa.
2. **Primera ejecución**: descarga automática de los modelos de IA (YOLO, YuNet/SFace, MiDaS). **Requiere internet** (~50 MB). Si falla la descarga, se usa un detector de respaldo.
3. `Ctrl+O` abrir video → `Espacio` reproducir → probar un **Preset**.
4. `Ctrl+E` exportar MP4.

Guía completa de uso: [`docs/VIDEO_LAB.md`](docs/VIDEO_LAB.md).

## ✨ Qué incluye

- **Efectos de imagen**: ajuste de color, neón, glitch RGB, feedback, bloom, CRT/VHS, datamosh, psicodélicos, caleidoscopios, plasma generativo, campo de partículas, relieve de señal, reacción de tinta, etc.
- **Datamosh Studio**: montaje con recorte por asas, inserción y división, transiciones por fragmento (Corte limpio, Arrastre, Estallido, Disolver RGB), 34 modos de tratamiento del movimiento, donante Xvid compatible con Studio 1.0, edición de cuadros I/P, proyectos JSON y previsualización silenciosa.
- **Audio**: modulación de cualquier parámetro con beat / graves · medios · agudos / volumen / micrófono.
- **YOLO**: detección de objetos, personas (puntos/esqueleto), siluetas, censura facial, biblioteca de imágenes.
- **Producción**: proyección en monitor externo, cámara en vivo (hasta 1080p), Auto-VJ, guion de cinta, datamosh real vía FFmpeg, entrada HDV/M2T y exportación a MP4, AVI y M2T.

## 📋 Requisitos

| | Mínimo | Recomendado |
|---|---|---|
| SO | Windows 10/11 x64 | — |
| RAM | 8 GB | 16 GB |
| Disco libre | 3 GB | 6 GB |
| GPU | — | NVIDIA (fluido YOLO / MiDaS) |

## 🔧 Desde el código (desarrollo)

```bash
git clone https://github.com/hacastro-ia/editor-video.git
cd editor-video
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

### Compilar el ejecutable (Windows)

```bash
pip install pyinstaller
pyinstaller --onefile --windowed --name "EditorVideo" --collect-all torchvision main.py
```

> ⚠️ `--collect-all torchvision` es **obligatorio**: las versiones nuevas de torchvision traen la extensión C++ como `_C_stable.pyd` y sin este flag el exe falla con `operator torchvision::nms does not exist` al usar YOLO.

Instalador: compilar `EditorVideo.iss` con Inno Setup 6 (el script está en la raíz del proyecto, junto a `dist/`).

Guía completa: [`GUIA_INSTALACION.md`](GUIA_INSTALACION.md)

Para reproducir el build oficial usa las versiones exactas de [`requirements-build.txt`](requirements-build.txt) (`pip install -r requirements-build.txt`).

## ⚠️ Notas

- Versión beta en pruebas: puede haber bugs. Si encuentras uno, abre un [Issue](https://github.com/hacastro-ia/editor-video/issues).
- Los modelos de IA y la biblioteca de imágenes se guardan en `%LOCALAPPDATA%\EditorVideo\` (`models\` y `biblioteca\`), así funciona aunque el programa esté instalado en `Program Files`.
- En la versión instalada, añade tus imágenes desde **Salida → Herramientas → «Biblioteca de imágenes…»**.

## 📝 Historial de cambios

Todas las versiones y sus cambios están en [`CHANGELOG.md`](CHANGELOG.md).

## 📄 Licencia

[![Licencia: AGPL-3.0](https://img.shields.io/badge/licencia-AGPL--3.0-blue.svg)](LICENSE)

Este proyecto se distribuye bajo la **GNU Affero General Public License v3.0** — texto completo en [`LICENSE`](LICENSE).

El motivo principal es **Ultralytics YOLO**, que es AGPL-3.0: al distribuir un binario que lo incluye, el conjunto debe publicarse bajo la misma licencia. En la práctica puedes:

- ✅ Usarlo gratis, para uso personal o comercial.
- ✅ Modificarlo y redistribuirlo.
- ⚠️ Si lo modificas y lo ofreces como servicio o programa, debes publicar el código fuente con tus cambios bajo AGPL-3.0.

Otras dependencias mantienen sus propias licencias: PyTorch (BSD-3), OpenCV (Apache 2.0), FFmpeg (LGPL/GPL según la build), Python/Tkinter (PSF).
