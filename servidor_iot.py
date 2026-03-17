import websocket
import json
import sqlite3
import datetime

# ============================================
# 1. CONFIGURACIÓN GENERAL
# ============================================
ESP32_IP = "192.168.10.1"
PORT = "81"
TOKEN = "admin125"
WS_URL = f"ws://{ESP32_IP}:{PORT}/?token={TOKEN}"

# Variables del Motor de Reglas
consecutive_high_temp = 0
TEMP_THRESHOLD = 30.0

# ============================================
# 2. BASE DE DATOS (ALMACENAMIENTO PERSISTENTE)
# ============================================
def init_db():
    conn = sqlite3.connect('datos_iot.db')
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS mediciones (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            device_id TEXT,
            temperature REAL,
            timestamp TEXT,
            estado TEXT
        )
    ''')
    conn.commit()
    conn.close()

def insert_data(device_id, temp, timestamp, estado):
    conn = sqlite3.connect('datos_iot.db')
    c = conn.cursor()
    c.execute("INSERT INTO mediciones (device_id, temperature, timestamp, estado) VALUES (?, ?, ?, ?)",
              (device_id, temp, timestamp, estado))
    conn.commit()
    conn.close()

# ============================================
# 3. LÓGICA DE WEBSOCKETS Y MOTOR DE REGLAS
# ============================================
def on_message(ws, message):
    global consecutive_high_temp
    
    try:
        data = json.loads(message)
        temp = float(data.get("temperature", 0))
        device_id = data.get("device", "unknown")
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        estado = "normal"
        
        # --- MOTOR DE REGLAS ---
        if temp > TEMP_THRESHOLD:
            consecutive_high_temp += 1
        else:
            consecutive_high_temp = 0 
            
        # Acción Automática: Registrar el estado como alerta para el dashboard
        if consecutive_high_temp >= 3:
            estado = "alerta"
            print(f"⚠️ ¡EVENTO! Temperatura crítica (>= 3 veces). Registrando alerta destacada...")
        
        # Guardar en SQLite
        insert_data(device_id, temp, timestamp, estado)
        print(f"[{timestamp}] Temp: {temp}°C | Estado: {estado} | Contador: {consecutive_high_temp}")
        
    except Exception as e:
        print(f"Error procesando los datos: {e}")

def on_error(ws, error):
    print(f"Error de conexión: {error}")

def on_close(ws, close_status_code, close_msg):
    print("Conexión cerrada con el ESP32.")

def on_open(ws):
    print(f"Conectado a {WS_URL}")
    print("Motor de reglas activo. Esperando lecturas del sensor...")

# ============================================
# 4. EJECUCIÓN DEL SERVIDOR
# ============================================
if __name__ == "__main__":
    init_db()
    print("Base de datos 'datos_iot.db' inicializada correctamente.")
    
    ws = websocket.WebSocketApp(WS_URL,
                              on_open=on_open,
                              on_message=on_message,
                              on_error=on_error,
                              on_close=on_close)
    
    ws.run_forever()