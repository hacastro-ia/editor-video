# Video Lab · Guía de uso

**Abrir:** acceso directo «Video Lab - Editor de video». Arranca con una señal de prueba de diez segundos. Pulsa Espacio para verla en movimiento o abre un video con Ctrl+O. La demo sirve para ajustar y guardar efectos. Para exportar un video, abre un archivo.

## Encuadre y material de cinta

Debajo del monitor, el primer selector define el formato de la imagen:

- **Original** respeta la proporción de los píxeles del archivo. Por ejemplo, una cinta HDV de 1440 × 1080 con píxeles 4:3 se muestra en 1920 × 1080.
- **16:9** para una pantalla panorámica.
- **4:3** para televisión clásica.

El segundo selector controla el encuadre. **Ajustar** muestra el cuadro completo con bandas negras cuando hacen falta. **Recortar** llena el lienzo y corta los bordes de forma simétrica. Ambos conservan las proporciones. El selector numérico de la derecha limita el ancho de la vista previa y de la proyección. Si notas saltos, prueba 480 o 640.

En **Salida → Desentrelazar**, elige Superior o Inferior según el primer campo de tu cámara. Pruébalo en un movimiento lateral y observa los bordes. Déjalo desactivado para fuentes progresivas. Este control se aplica al editor y su exportación; la herramienta Datamosh Studio procesa los archivos por separado.

## Banco visual y efectos

Un preset **sustituye la cadena**. Para apilar, pulsa **Agregar efecto**. Usa las flechas para cambiar el orden y el interruptor de cada fila para aislar una capa. **Antes / después** (A) divide la vista previa: izquierda original, derecha procesada. La comparación solo afecta al monitor de edición.

- **Tubo:** para una cámara frente al televisor, prueba refresco 59,94 Hz, obturador 1/100 s y lectura de sensor de 8 ms. Sube Batido para acentuar la banda. En PAL sincronizado, 50 Hz y 1/50 s reducen el batido. El formato del tubo dentro del efecto es independiente del encuadre general.
- **VHS:** prueba el tracking, el eco, la pérdida de señal RF y el retardo del color. Sube TBC para estabilizar la imagen. Para ruido únicamente al pausar y buscar, usa «Cinta 8mm» en modo automático y prueba J, K y L. Para incluir esos cambios en la exportación, programa los eventos en Cinta.
- **Mosh:** usa material con movimiento. Ajusta el umbral de corte, la dispersión RGB y la recuperación de textura. Para modificar fotogramas I/P del códec, usa **Datamosh Studio** con un archivo. Esa herramienta ignora la cadena visual, conserva el encuadre seleccionado y puede cambiar la duración. Para combinar ambos tratamientos, exporta primero la cadena y abre el resultado en Datamosh Studio.
- **Órbita y Malla:** convierten la luminosidad en relieve. Prueba a modular la profundidad con los graves.
- **Flujo:** las partículas siguen el movimiento óptico. Ajusta la vida y la persistencia por separado.
- **Tinta:** los bordes alimentan una reacción de difusión. Usa Limpiar reacción para volver al estado inicial.

## Recortes y transiciones en Datamosh Studio

**Para decidir dónde entra otro video:** abre el primer clip y sitúate en su último cuadro deseado. Usa **Ir a F** e Intro para ir a un número exacto (la cuenta comienza en cero). Pulsa **Otro video aquí** y elige la segunda toma. El primer clip termina en el cursor. El nuevo entra a continuación. Arrastra el extremo verde izquierdo del nuevo clip hasta encontrar el primer movimiento que quieres aprovechar.

- **Entrada / Salida** (I / O) o los extremos verdes recortan la fuente. **Todo** recupera el intervalo completo. El original permanece intacto.
- **Dividir** (S) inicia un fragmento en el cuadro actual. Si quieres que la primera toma vuelva después de otra, divide, selecciona el final del fragmento izquierdo y pulsa **Otro video aquí**.
- **Mayús + clic** sobre las miniaturas o la barra selecciona desde el cursor. **Quitar selección** (Supr) junta ambos lados del hueco. Para eliminar paquetes sin dividir el clip, abre **Editar cuadros I / P** y usa **× Eliminar**.
- La línea de montaje muestra los tramos antes del procesamiento en **Fuente** y sus duraciones procesadas en **Resultado**. Pulsa sobre un fragmento para ir a ese punto. **Ver transición** genera el montaje y reproduce desde poco antes de la entrada seleccionada.
- En el panel izquierdo, **Corte limpio** recupera la imagen completa. **Arrastre** aplica el movimiento entrante sobre la imagen anterior. **Estallido** repite el primer movimiento útil. **Disolver RGB** añade un eco de color con flujo óptico que se desvanece. La duración cuenta cuadros de origen; 0 prolonga el efecto hasta el final del fragmento. La línea ámbar indica ese intervalo. Las marcas manuales tienen prioridad. En **Auto** se mantienen los ajustes originales de la unión.
- **Preset** en la izquierda cambia el tratamiento de movimiento del fragmento. **Global** sigue el modo del panel derecho. Debajo de Duración puedes añadir un preset visual de Video Lab y controlar su mezcla. Prueba **Arrastre** durante 12 cuadros + **Bloom** + **Cinta · VHS nocturno** al 40 %. Los efectos visuales se reinician por fragmento y no analizan audio en esta ventana.
- **Al editor** pide dónde guardar el video procesado y lo abre en el editor principal. Allí puedes añadir más efectos y modulación por audio. Guarda el montaje JSON para modificar después los recortes y transiciones.

## Datamosh Studio · dos videos en un minuto

En el panel izquierdo, abre **Herramientas → Datamosh Studio**. Si ya abriste un video de archivo, aparecerá como primer clip. La demo se queda en el editor principal.

1. Pulsa **Añadir videos**. Para tu primera mezcla prueba una imagen con muchos detalles y, a continuación, un plano con movimiento de cámara.
2. Elige **Studio 1.0 · Xvid**. En el primer fragmento deja **Donante I** activo y **Quitar I** apagado. En el segundo activa **Quitar I**. El símbolo ◆ identifica al donante. Reordena los fragmentos con ↑ y ↓.
3. Pulsa **Generar vista previa**. Cambia entre **Fuente** y **Resultado** para ver las diferencias. La previsualización es silenciosa. En Studio se calcula al ancho de salida. Si tarda demasiado, baja el ancho; el movimiento puede cambiar al cambiar la resolución.
4. Para recuperar la imagen en un punto, vuelve a **Fuente**, elige el cuadro y pulsa **Forzar I**. Para mantener el arrastre, deja **Quitar I** encendido en los siguientes fragmentos.
5. Usa **Guardar montaje** para volver a editarlo. El JSON guarda rutas a los videos, fragmentos, ajustes y marcas; conserva los archivos en su ubicación. Pulsa **Exportar** para generar MP4, AVI o M2T.

### Editar el movimiento

La tira de miniaturas permite saltar por el clip. Elige un cuadro con un clic en la fila inferior y otro con Mayús + clic. **Entrada** y **Salida** acotan el fragmento actual. **Copiar rango al montaje** agrega una copia del rango después del clip actual. Ambos extremos cuentan. Puedes duplicar una toma y combinar tramos del mismo video.

- **I** es una imagen completa. **P** guarda cambios respecto a la anterior. Al quitar un I se conserva la referencia anterior y se aplica sobre ella el movimiento entrante.
- **× Eliminar** omite cuadros. **Repetir P** insiste en su movimiento. **Conservar** protege una referencia frente a la eliminación automática. **Restaurar** quita las marcas manuales del rango. Ctrl+Z y Ctrl+Y recorren los cambios.
- La fila I/P muestra la pauta estimada del codificador a partir del intervalo. Xvid puede generar referencias adicionales en cortes de escena. El resultado se calcula a partir de los paquetes reales.
- **Studio 1.0 · Xvid** calcula los vectores antes de recortar. Usa los dos primeros cuadros del donante y mantiene un paso más el segundo. El perfil inicial es 20 000 kb/s e intervalo de 100 cuadros. La opción **FFmpeg local de Studio 1.0** usa el ejecutable instalado con ese programa. Por su antigüedad úsalo solo con archivos de confianza. Desmárcala para usar el FFmpeg actual con libxvid.
- **Combine** permite elegir Mosh o Corte en la entrada de cada fragmento. **Motion Transfer** toma solo la imagen inicial del primer clip y el movimiento de los siguientes. **Bloom** y **Repeat** empiezan en la marca **Impulso** o en el primer tercio. **Manual** permite trabajar sin reordenamiento automático.
- Los presets rotulados **MPEG-4 + flujo óptico** aplican un segundo tratamiento a los cuadros decodificados. Ajusta **Fuerza óptica**. Los nombres se basan en la [lista pública de Datamosher Pro](https://github.com/Akascape/Datamosher-Pro); las implementaciones son propias.

Todos los clips usan los FPS del primero, manteniendo un cuadro por índice de origen. Si los FPS originales difieren, cambia la velocidad. **Audio del primer video** mantiene una pista lineal desde la entrada del primero. Al eliminar o repetir cuadros, la pista puede perder sincronía. El montaje no mezcla audio de los demás clips.

## Automatización y memoria

1. Pausa y selecciona el efecto. Haz clic sobre un valor violeta para escribirlo con precisión.
2. Pulsa **◇** junto al parámetro para crear la primera clave. Avanza a otro fotograma y modifica el valor. Con una clave activa, cada ajuste crea o actualiza una clave en esa posición.
3. El valor se interpola entre claves. Pulsa **◆** para quitar la clave actual o clic derecho en el rombo para limpiar todas las de ese parámetro.
4. Pulsa **∿** para sumar modulación de audio o de un oscilador. Las claves corresponden al fotograma de origen, incluso al rebobinar.
5. **Guardar** (Ctrl+S) y **Cargar** conservan la cadena, parámetros, claves y modulaciones en JSON. El video, las referencias faciales, el encuadre y el guion de cinta se gestionan aparte. Ctrl+Z y Ctrl+Y deshacen y rehacen cambios de la cadena.

## Exportar

En **Salida** ajusta el ancho y la calidad. **Original** mantiene la resolución de salida según el encuadre, independientemente de la previsualización. Pulsa **Ctrl+E** y confirma la extensión en el cuadro de guardado.

| Formato | Video | Audio si existe |
| --- | --- | --- |
| MP4 | H.264 | AAC |
| AVI | Motion JPEG | PCM |
| M2T | MPEG-2 en MPEG-TS | MP2 |

AVI puede ocupar bastante espacio. M2T produce transporte MPEG-2; la grabación de vuelta a un magnetoscopio HDV puede exigir parámetros específicos del equipo. El archivo se vuelve a codificar. Conserva tus originales.
