# Historial de cambios

Todos los cambios importantes de este proyecto se documentan en este archivo.

El formato sigue [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y el versionado [SemVer](https://semver.org/lang/es/).

Categorías: `Añadido`, `Cambiado`, `Obsoleto`, `Eliminado`, `Corregido`, `Seguridad`.

## [No publicado]

- (nada todavía)

## [1.1] - 2026-12-24

### Añadido

- **Datamosh Studio** (`Herramientas → Datamosh Studio`): montaje por fragmentos con recorte por asas, inserción y división en el cursor, transiciones por fragmento (Corte limpio, Arrastre, Estallido y Disolver RGB), presets visuales con mezcla y envío al editor. Incluye donante Xvid, edición de cuadros I/P (eliminar, repetir P, forzar I, conservar y restaurar), previsualización silenciosa, proyectos JSON y 34 modos de tratamiento del movimiento, entre ellos **Studio 1.0 · Xvid** compatible con Datamosh Studio.
- **Consola Video Lab**: interfaz renovada con nueve presets visuales nuevos, señal de prueba, demo, comparación antes/después, memorias JSON y fotogramas clave.
- Nuevos efectos: **Campo de partículas** (flujo óptico), **Relieve de señal** y **Reacción de tinta**. Controles de cámara CRT, señal RF y flujo óptico.
- Entrada HDV/M2T, exportación AVI y M2T, encuadres 16:9 y 4:3 y desentrelazado selectivo.
- [Guía de Video Lab](docs/VIDEO_LAB.md).

### Cambiado

- La resolución de exportación se configura independientemente del monitor de edición.
- Nuevos presets: `CRT · Cámara 60 Hz`, `CRT · PAL sincronizado`, `Cinta · VHS nocturno`, `Cinta · Rebobinado`, `Datamosh · Ruptura`, `Touch · Órbita`, `Touch · Enjambre`, `Touch · Cultivo` y `Touch · Topografía`.

### Corregido

- Datamosh Bloom evita repetir fotogramas clave. La exportación sustituye el destino solo al finalizar.

### Eliminado

## [1.0] - 2026-10-28

Primera versión pública (beta).

### Añadido

- Cadena de **48 efectos apilables** con controles por parámetro (intensidad, mezcla, velocidad, etc.).
- Modulación reactiva al audio: beat, graves, medios, agudos, volumen y micrófono.
- Efectos de imagen: color, neón, glitch RGB, feedback, bloom, CRT/VHS, datamosh, psicodélicos, caleidoscopios y plasma generativo.
- Cámaras en vivo (hasta 1080p) y ventana de proyección en un monitor externo.
- Datamosh simulado y **real** mediante FFmpeg.
- Detección de objetos y personas con **YOLO** (recuadros, esqueleto, siluetas y seguimiento con IDs estables).
- **Censura facial** con modo automático y foto de referencia (YuNet / SFace).
- **Biblioteca de imágenes** por clase para reemplazar objetos detectados.
- Exportación a MP4, presets, Auto-VJ y guion de cinta.
- Distribución en dos formatos: **instalador** (Inno Setup, con desinstalador) y **portable**.

### Corregido

- Los modelos de IA y la biblioteca se guardan ahora en `%LOCALAPPDATA%\EditorVideo`, así funcionan aunque el programa esté instalado en `Program Files` (antes la descarga fallaba con `curl 23`).
- Incluida la extensión C++ de torchvision (`_C_stable.pyd`), que provocaba `operator torchvision::nms does not exist` al usar YOLO.
- La carpeta `biblioteca` ya no se crea en el directorio temporal `_MEIPASS`: las imágenes añadidas se conservan al cerrar el programa.
- El mensaje de ayuda del efecto de biblioteca indica la ruta real del botón: *Salida → Herramientas → «Biblioteca de imágenes…»*.

## Enlaces

[No publicado]: https://github.com/hacastro-ia/editor-video/compare/v1.1...HEAD
[1.1]: https://github.com/hacastro-ia/editor-video/releases/tag/v1.1
[1.0]: https://github.com/hacastro-ia/editor-video/releases/tag/v1.0
