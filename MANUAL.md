# Manual de Usuario y Técnico: Subtitulado Inteligente v1.0 (Beta/Legacy)

## 1. Descripción General
Este software permite **subtitular en tiempo real** cualquier audio que pase por tu sistema (micrófono, videos, videollamadas) utilizando **Deepgram Nova-3** para la transcripción y **Voicemeeter** para el enrutamiento de audio. Los subtítulos se muestran en una ventana flotante transparente (Overlay) que se coloca encima de otras aplicaciones.

## 2. ¿Cómo Usarlo?

### Requisitos Previos
1.  **Voicemeeter (Banana/Potato)** instalado y configurado.
2.  **Cable Virtual** (opcional, pero recomendado si usas configuraciones complejas).
3.  **API Key de Deepgram** (créditos disponibles).

### Pasos para Ejecutar
1.  **Configurar `.env`**: Asegúrate de tener un archivo `.env` en la carpeta raíz con tu clave:
    ```
    DEEPGRAM_API_KEY=tu_clave_secreta
    ```
2.  **Configurar Voicemeeter**: 
    *   Identifica qué canal quieres subtitular.
    *   Activa la salida **B1** (o la que hayas configurado en `config.json`) en ese canal.
3.  **Iniciar**:
    *   Ejecuta `python main.py` (o doble clic si creas un acceso directo).
    *   Verás una ventana negra flotante que dice "Esperando audio...".
    *   ¡Habla! El texto debería aparecer con una latencia mínima (<500ms).

## 3. Configuración (`config.json`)
El cerebro del sistema es `config.json`. Aquí puedes cambiar:

*   `"language"`: `"es"` (Español) o `"en"` (Inglés).
*   `"audio_device_search_term"`: El nombre del dispositivo de Voicemeeter a escuchar (ej. `"Voicemeeter Out B1"`).
*   `"subtitle_cleanup_delay_ms"`: Cuánto tiempo (ms) permanece el texto antes de borrarse si hay silencio.
*   `"deepgram_model"`: Recomendado `"nova-3"` por su velocidad y precisión.

## 4. Solución de Problemas y Errores Comunes

### A. "Detecta Silencio" / No transcribe nada
*   **Causa**: El programa está escuchando un dispositivo que no emite sonido.
*   **Solución**: 
    1.  Abre `dg_voicemeeter_stream.py` y busca la sección donde imprime la lista de dispositivos (al inicio).
    2.  Mira qué dispositivo está seleccionando realmente.
    3.  Asegúrate de que en Voicemeeter, el botón correspondiente (B1, B2, etc.) esté **encendido** e iluminado en verde.
    4.  Actualiza `config.json` con el nombre correcto si es necesario.

### B. Se cierra inmediatamente al iniciar
*   **Causa**: Error de API Key o falta de dependencias críticas irrecoverables.
*   **Solución**:
    1.  Verifica que el archivo `.env` exista y no tenga espacios extra.
    2.  Ejecuta desde terminal (`python main.py`) para leer el mensaje de error exacto.

### C. Error `WebSocket connection closed`
*   **Causa**: Pérdida de internet o timeout de Deepgram.
*   **Solución**: El sistema tiene **reconexión automática**. Espera 3 segundos y debería volver solo. Si persiste, revisa tu conexión a internet.

## 5. Capacidades y Desafíos

### Capacidades
*   **Velocidad**: Usa WebSockets para streaming en tiempo real, mucho más rápido que los sistemas HTTP REST.
*   **Precisión**: Nova-3 es estado del arte, superior a Whisper en velocidad para streaming.
*   **No Intrusivo**: El overlay deja pasar los clics (en futuras versiones se puede mejorar) y es minimalista.

### Desafíos Actuales
*   **Dependencia de Internet**: Si no hay red, no hay subtítulos.
*   **Dependencia de Voicemeeter**: Requiere que el usuario sepa usar Voicemeeter mínimamente.
*   **Latencia Variable**: Depende de la velocidad de subida de la red; en conexiones 4G o inestables puede haber lag.

## 6. Escalabilidad y Futuro

Para llevar este prototipo a un producto final ("Producción"), se recomienda:

1.  **Eliminar Voicemeeter (Opcional)**: Integrar una librería de captura de audio a nivel de sistema (como WASAPI Loopback en Windows) para capturar "lo que se escucha" sin software de terceros.
2.  **Dockerización**: Empaquetar todo en un contenedor o crear un ejecutable `.exe` con PyInstaller para que el usuario no necesite instalar Python.
3.  **Modelos Locales**: Implementar soporte para **Whisper o Faster-Whisper** corriendo localmente (GPU requerida) para eliminar la dependencia de internet y el costo de API.
4.  **Interfaz de Configuración**: Crear una UI pequeña para editar el `config.json` sin abrir el archivo de texto.

---
**Versión**: 1.0 (Beta-Legacy)
**Repositorio**: Git Local
