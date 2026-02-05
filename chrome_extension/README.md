# VICIdial Intelligence Bridge - Chrome Extension

Una extensión de Chrome que captura información de llamadas y disposiciones desde VICIdial para integrarla con el OAM Intelligence Stack.

## 📦 Instalación

### Modo Desarrollador (Recomendado)

1. Abre Chrome y ve a `chrome://extensions/`
2. Activa el **"Modo desarrollador"** (esquina superior derecha)
3. Haz clic en **"Cargar extensión sin empaquetar"**
4. Selecciona la carpeta `chrome_extension`
5. ¡Listo! La extensión aparecerá en tu barra de herramientas

## 🚀 Características

### Captura Automática
- **Estado del Agente**: PAUSED, READY, RINGING, LIVE_CALL, DISPOSITION, DEAD_CALL
- **Información de Llamada**: Call ID, Phone, Lead ID, Campaign
- **Disposiciones**: Detecta automáticamente cuando seleccionas una disposición

### Quick Actions (Botones Rápidos)
- 📞 **XFER** - Registrar transferencia en inglés
- 🇪🇸 **SPXFER** - Registrar transferencia en español
- 💰 **SALE** - Registrar venta

### Atajos de Teclado
| Atajo | Acción |
|-------|--------|
| `Ctrl+Shift+X` | Quick XFER |
| `Ctrl+Shift+E` | Quick SPXFER |
| `Ctrl+Shift+S` | Quick SALE |

## 🔌 Requisitos

La extensión se comunica con el Gateway local en `http://localhost:8000`. Asegúrate de que el Gateway esté corriendo:

```bash
python src/oam/gateway.py
```

O inicia el Dashboard (que arranca el Gateway automáticamente):
```bash
streamlit run dashboard.py
```

## 📡 Eventos Enviados

| Evento | Descripción |
|--------|-------------|
| `STATE_CHANGE` | Cambio de estado del agente |
| `NEW_CALL` | Nueva llamada detectada |
| `DISPO_OPTIONS` | Opciones de disposición disponibles |
| `DISPO_SELECTED` | Disposición seleccionada por el agente |
| `DISPO_SUBMITTED` | Disposición enviada/confirmada |
| `QUICK_LOG` | Registro rápido (XFER, SPXFER, SALE) |

## 🔧 Configuración

### URLs Soportadas
Por defecto, la extensión funciona en páginas que contienen:
- `*vicidial*`
- `*agent*`

Si tu VICIdial usa URLs diferentes, modifica el `manifest.json`:

```json
"content_scripts": [
    {
        "matches": ["*://tu-servidor.com/*"],
        ...
    }
]
```

### Gateway Personalizado
Si el gateway está en otra URL, modifica `content.js`:

```javascript
const GATEWAY_URL = "http://tu-servidor:8000/vici/event";
```

## 🛡️ Permisos

- **activeTab**: Para acceder al contenido de la página VICIdial activa
- **storage**: Para guardar estado entre sesiones
- **host_permissions**: Para comunicarse con VICIdial y el Gateway local

## 📊 Indicador de Estado

El badge de la extensión muestra el estado de conexión:
- 🟢 **ON** - Conectado al Gateway
- 🔴 **OFF** - Desconectado
- 🟠 **ERR** - Error de conexión

## 🐛 Troubleshooting

### La extensión no captura datos
1. Verifica que estés en una página de VICIdial
2. Abre DevTools (F12) y revisa la consola para mensajes `[OAM-Bridge]`
3. Verifica que la URL de la página coincida con los patterns del manifest

### El Gateway no recibe eventos
1. Verifica que el Gateway esté corriendo en puerto 8000
2. Revisa la consola del Gateway para errores
3. Asegúrate de que no haya bloqueos de CORS

### Los atajos de teclado no funcionan
1. Asegúrate de que el foco esté en la página de VICIdial
2. Verifica que no haya otras extensiones usando los mismos atajos

## 📄 Licencia

Interno - Campaign Kings / OAM Project
