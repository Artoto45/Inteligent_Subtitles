# voicemeeter_controller.py
import sys
import time
import json

try:
    import voicemeeterlib  # provisto por "voicemeeter-api"
except Exception:
    voicemeeterlib = None


class VoicemeeterController:
    def __init__(self, config: dict):
        self.cfg = (config or {}).get("voicemeeter", {})
        self.enabled = bool(self.cfg.get("enabled", False))
        self.kind = self.cfg.get("kind", "banana")
        self.vm = None

        # Mapeos configurables
        strip_map = self.cfg.get("strip_map", {})
        bus_map = self.cfg.get("bus_map", {})
        self.mic_strip = int(strip_map.get("mic_strip", 0))
        self.vaio_strip = int(strip_map.get("vaio_strip", 3))
        self.b1_bus = int(bus_map.get("b1_bus", 0))

        defaults = self.cfg.get("defaults", {})
        self.mic_gain_db = float(defaults.get("mic_gain_db", 0.0))
        self.vaio_gain_db = float(defaults.get("vaio_gain_db", 0.0))
        self.mute_mic_when_idle = bool(defaults.get("mute_mic_when_idle", True))

    def available(self) -> bool:
        return self.enabled and sys.platform.startswith("win") and (voicemeeterlib is not None)

    def connect(self) -> bool:
        """Conecta a Voicemeeter (no crea audio routing por sí solo: sólo controla parámetros)."""
        if not self.available():
            return False

        try:
            # Context manager es lo más seguro, pero aquí mantenemos una sesión larga.
            self.vm = voicemeeterlib.api(self.kind)
            self.vm.login()
            return True
        except voicemeeterlib.error.CAPIError as e:
            if hasattr(e, 'code') and e.code == -2:
                 print(f"[Voicemeeter] No se pudo conectar: Voicemeeter no parece estar corriendo (Error -2).", file=sys.stderr)
            else:
                 print(f"[Voicemeeter] Error API: {e}", file=sys.stderr)
            self.vm = None
            return False
        except Exception as e:
            print(f"[Voicemeeter] Error conectando: {e}", file=sys.stderr)
            self.vm = None
            return False

    def disconnect(self):
        try:
            if self.vm:
                self.vm.logout()
        except Exception:
            pass
        self.vm = None

    def apply_idle_patch(self):
        """Estado idle: baja volumen/mute para evitar ruido cuando no hay llamada."""
        if not self.vm:
            return
        try:
            if self.mute_mic_when_idle:
                self.vm.strip[self.mic_strip].mute = True
            # Puedes bajar gains si quieres:
            # self.vm.strip[self.vaio_strip].gain = -20.0
        except Exception as e:
            print(f"[Voicemeeter] Error apply_idle_patch: {e}", file=sys.stderr)

    def apply_call_patch(self):
        """Estado llamada: asegura ruteos y ganancias."""
        if not self.vm:
            return
        try:
            # Gains base
            self.vm.strip[self.mic_strip].gain = self.mic_gain_db
            self.vm.strip[self.vaio_strip].gain = self.vaio_gain_db

            # Unmute mic para la llamada
            self.vm.strip[self.mic_strip].mute = False

            # Ejemplo: asegurar que ambos strips salgan por B1 (según tu routing)
            # IMPORTANTE: En Voicemeeter, B1/B2/B3 suelen ser buses virtuales.
            # En voicemeeter-api se exponen como propiedades booleanas en el strip.
            self.vm.strip[self.mic_strip].B1 = False # Mantiene el Mic fuera del canal del cliente
            self.vm.strip[self.vaio_strip].B1 = True # Asegura que el audio del sistema (Cliente) vaya a B1

        except Exception as e:
            print(f"[Voicemeeter] Error apply_call_patch: {e}", file=sys.stderr)

    def debug_print_labels(self):
        """Útil para descubrir qué strip es cuál en tu instalación."""
        if not self.vm:
            return
        try:
            for i in range(0, 8):
                try:
                    print(f"[Voicemeeter] strip[{i}] label={self.vm.strip[i].label}", file=sys.stderr)
                except Exception:
                    pass
        except Exception:
            pass
