import uiautomation as auto
import time
import sys

def get_vicidial_context():
    """
    Intenta buscar la ventana de Vicidial (Chrome) y extraer información relevante.
    Retorna un diccionario con datos o None si falla.
    """
    # print("Buscando ventana de Vicidial...", file=sys.stderr)
    
    # 1. Buscar ventana (Regex para ignorar " - Google Chrome" y mayúsculas/minúsculas)
    # Patrón: Cualquier cosa + Agent web client + Cualquier cosa
    window = auto.WindowControl(searchDepth=1, RegexName="(?i).*Agent web client.*")
    
    if not window.Exists(0, 1):
        # Intentar búsqueda por Vicidial
        window = auto.WindowControl(searchDepth=1, RegexName="(?i).*Vicidial.*")
    
    if not window.Exists(0, 1):
        print("Ventana de Vicidial no encontrada.", file=sys.stderr)
        return None

    # Configurar timeout global rápido para evitar bloqueos
    auto.SetGlobalSearchTimeout(2.0) 

    try:
        # print(f"Ventana encontrada: {window.Name}", file=sys.stderr)
        
        # Helper para navegar
        def get_value_from_next_edit(label_control):
            if not label_control.Exists(0, 0.5): return "" # Timeout msg rápido
            # Navegar hermanos siguientes hasta encontrar un Edit
            curr = label_control.GetNextSiblingControl()
            for _ in range(5): 
                if not curr: break
                if curr.ControlType == auto.ControlType.EditControl:
                    return curr.GetValuePattern().Value
                curr = curr.GetNextSiblingControl()
            return ""

        # 0. Estrategia Título (Ideal para Mock y pestañas activas)
        # Algunos navegadores ponen el título de la página en el título de la ventana
        import re
        title_phone = re.search(r'\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}', window.Name)
        if title_phone:
             return f"Call-{title_phone.group(0)}"

        # 2. Estrategia Principal: STATUS Line
        # Chrome accessibility trees are DEEP.
        # print("Buscando linea de STATUS (profundidad 60)...", file=sys.stderr)
        status_el = window.TextControl(searchDepth=60, RegexName="(?i).*STATUS:.*")
        
        status_text = ""
        if status_el.Exists(0, 1):
            status_text = status_el.Name
            # print(f"Status detectado: {status_text}", file=sys.stderr)
        else:
            # Fallback: Buscar CUALQUIER texto que parezca un Status (Incoming...)
            # print("Status standard no encontrado, buscando 'Incoming'...", file=sys.stderr)
            incoming_el = window.TextControl(searchDepth=60, RegexName="(?i).*Incoming.*")
            if incoming_el.Exists(0, 1):
                status_text = incoming_el.Name
                # print(f"Status alternativo: {status_text}", file=sys.stderr)

        if status_text:
            import re
            phone_match = re.search(r'\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}', status_text)
            if phone_match:
                return f"Call-{phone_match.group(0)}"
            
            if "UID:" in status_text:
                parts = status_text.split("UID:")
                if len(parts) > 1:
                    return f"UID-{parts[1].strip().split(' ')[0]}"
        
        # 2b. Estrategia de Fuerza Bruta (Buscar teléfono en CUALQUIER LADO)
        # Esto es más lento, solo si falla lo anterior
        # print("Buscando patrón de teléfono en toda la ventana...", file=sys.stderr)
        # Buscamos elementos que contengan números y paréntesis
        phone_any = window.TextControl(searchDepth=60, RegexName=r".*\(\d{3}\).*")
        if phone_any.Exists(0, 1):
             raw = phone_any.Name
             # print(f"Teléfono encontrado por fuerza bruta: {raw}", file=sys.stderr)
             import re
             match = re.search(r'\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}', raw)
             if match:
                 return f"Call-{match.group(0)}"

        # 3. Estrategia Secundaria: Campos de Formulario
        # First Name / Last Name
        # depth=20 porque pueden estar anidados en tablas/divs
        try:
            # print("Buscando campos de formulario...", file=sys.stderr)
            first_name = get_value_from_next_edit(window.TextControl(searchDepth=60, SubName="First Name"))
            last_name = get_value_from_next_edit(window.TextControl(searchDepth=60, SubName="Last Name"))
            
            if first_name or last_name:
                return f"Client-{first_name}_{last_name}".strip()
        except:
            pass

        # ... (Mantener lógica anterior de Vendor/Email como último recurso)
        # Phone
        phone_val = get_value_from_next_edit(window.TextControl(searchDepth=20, SubName="Phone:"))
        
        # Lead ID (A veces 'Vendor ID')
        vendor_val = get_value_from_next_edit(window.TextControl(searchDepth=20, SubName="Vendor ID:"))
                
        # Email (Vimos "2143" en el screenshot)
        email_val = get_value_from_next_edit(window.TextControl(searchDepth=20, SubName="Email:"))

        # Construir ID de sesión
        # Prioridad: Vendor/Lead ID > Phone > Email > "Detectado"
        session_code = None
        if vendor_val: session_code = f"Lead-{vendor_val}"
        elif phone_val: session_code = f"Ph-{phone_val}"
        elif email_val: session_code = f"User-{email_val}"
        
        if session_code:
            return session_code
            
    except Exception as e:
        print(f"Error leyendo UI: {e}", file=sys.stderr)

    return None


def get_disposition_call_id():
    """
    v12.5: Extract the Disposition Call ID from the green disposition screen.
    Looks for text matching "DISPOSITION CALL : XXXXXXXXXX" pattern.
    Returns the numeric ID or None if not found.
    """
    import re
    
    try:
        auto.SetGlobalSearchTimeout(2.0)
        
        # Look for Vicidial/Agent window
        window = auto.WindowControl(searchDepth=1, RegexName="(?i).*Agent web client.*")
        if not window.Exists(0, 1):
            window = auto.WindowControl(searchDepth=1, RegexName="(?i).*Vicidial.*")
        
        if not window.Exists(0, 1):
            return None
        
        # Search for "DISPOSITION CALL" text pattern
        dispo_el = window.TextControl(searchDepth=60, RegexName="(?i).*DISPOSITION.*CALL.*")
        
        if dispo_el.Exists(0, 1):
            text = dispo_el.Name
            # Extract numeric ID from "DISPOSITION CALL : 4099163677"
            match = re.search(r'DISPOSITION\s*CALL\s*[:\s]*(\d+)', text, re.IGNORECASE)
            if match:
                dispo_id = match.group(1)
                print(f"[Visual] Disposition Call ID: {dispo_id}", file=sys.stderr)
                return dispo_id
        
        # Fallback: Search for just the numeric pattern near disposition text
        all_text = window.TextControl(searchDepth=60, RegexName=r".*\d{7,12}.*")
        if all_text.Exists(0, 1):
            text = all_text.Name
            # Look for long numeric IDs
            match = re.search(r'\b(\d{7,12})\b', text)
            if match:
                return match.group(1)
                
    except Exception as e:
        print(f"[Visual] Error reading disposition ID: {e}", file=sys.stderr)
    
    return None


# Global state for current call tracking
_current_disposition_id = None

def set_current_disposition_id(dispo_id: str):
    """Set the current disposition ID when detected."""
    global _current_disposition_id
    _current_disposition_id = dispo_id
    print(f"[Visual] Current Disposition ID set: {dispo_id}", file=sys.stderr)

def get_current_disposition_id() -> str:
    """Get the current disposition ID."""
    return _current_disposition_id


if __name__ == "__main__":
    # Test rápido
    print("Testing context extraction...")
    ctx = get_vicidial_context()
    if ctx:
        print(f"EXITO: Contexto extraído -> {ctx}")
    else:
        print("FALLO: No se pudo extraer contexto.")
    
    print("\nTesting disposition ID extraction...")
    dispo = get_disposition_call_id()
    if dispo:
        print(f"EXITO: Disposition ID -> {dispo}")
    else:
        print("FALLO: No se pudo extraer Disposition ID.")

