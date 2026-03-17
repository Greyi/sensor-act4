import streamlit as st
import sqlite3
import pandas as pd
import time

# ============================================
# CONFIGURACIÓN DE LA PÁGINA
# ============================================
st.set_page_config(page_title="Dashboard IoT - Laboratorio", layout="wide")

# ============================================
# FUNCIONES DE LECTURA DE DATOS
# ============================================
def load_data():
    """Carga las últimas 50 mediciones de la base de datos."""
    conn = sqlite3.connect('datos_iot.db')
    # Leer los últimos 50 registros
    df = pd.read_sql_query("SELECT * FROM mediciones ORDER BY timestamp DESC LIMIT 50", conn)
    conn.close()
    # Invertir el orden para que la gráfica fluya de izquierda (antiguo) a derecha (nuevo)
    return df.iloc[::-1].reset_index(drop=True)

def load_events():
    """Carga únicamente los registros que fueron marcados como 'alerta'."""
    conn = sqlite3.connect('datos_iot.db')
    df_events = pd.read_sql_query("SELECT * FROM mediciones WHERE estado = 'alerta' ORDER BY timestamp DESC", conn)
    conn.close()
    return df_events

# ============================================
# INTERFAZ DEL DASHBOARD
# ============================================
st.title("🌡️ Panel de Monitoreo: Laboratorio IoT")

try:
    df = load_data()
    df_events = load_events()
    
    if not df.empty:
        # Extraer el último registro recibido
        latest = df.iloc[-1]
        last_temp = latest['temperature']
        last_time = latest['timestamp']
        current_status = latest['estado']
        
        # ----------------------------------------------------
        # ACCIÓN AUTOMÁTICA: ALERTA DESTACADA EN DASHBOARD
        # ----------------------------------------------------
        if current_status == "alerta":
            st.error(f"🚨 ¡ALERTA CRÍTICA ACTIVADA! Temperatura sostenida por encima del límite ({last_temp}°C).")
        else:
            st.success("✅ Sistema estable. Sin anomalías recientes.")
            
        # ----------------------------------------------------
        # INDICADORES PRINCIPALES (Último valor y estado)
        # ----------------------------------------------------
        col1, col2, col3 = st.columns(3)
        col1.metric("Última Temperatura", f"{last_temp} °C")
        col2.metric("Última Actualización", last_time)
        
        if current_status == "alerta":
            col3.error("Estado Actual: ALERTA")
        else:
            col3.success("Estado Actual: NORMAL")
            
        st.markdown("---")
        
        # ----------------------------------------------------
        # GRÁFICA HISTÓRICA
        # ----------------------------------------------------
        st.subheader("📈 Historial de Temperatura (Últimas 50 mediciones)")
        
        # 1. Convertir la columna de texto a formato de Fecha y Hora real
        df['timestamp'] = pd.to_datetime(df['timestamp'])
        
        # 2. Calcular la diferencia de tiempo en segundos entre cada lectura
        df['salto_tiempo'] = df['timestamp'].diff().dt.total_seconds()
        
        # 3. Detectar dónde el sensor se apagó o falló (saltos mayores a 10 segundos)
        desconexiones = df[df['salto_tiempo'] > 10].copy()
        
        # 4. Crear un punto "vacío" (None) para forzar a la gráfica a romper la línea
        if not desconexiones.empty:
            desconexiones['timestamp'] = desconexiones['timestamp'] - pd.Timedelta(seconds=1)
            desconexiones['temperature'] = None
            
            # Unir los datos originales con estos puntos vacíos y ordenar por tiempo
            df = pd.concat([df, desconexiones]).sort_values('timestamp')
        
        # 5. Graficar los datos corregidos
        df_chart = df.set_index('timestamp')['temperature']
        st.line_chart(df_chart)
        
        st.markdown("---")
        
        # ----------------------------------------------------
        # TABLA DE EVENTOS DETECTADOS
        # ----------------------------------------------------
        st.subheader("📋 Registro de Eventos y Alertas")
        if not df_events.empty:
            # Mostrar tabla filtrando columnas irrelevantes
            st.dataframe(df_events[['timestamp', 'device_id', 'temperature', 'estado']], use_container_width=True)
        else:
            st.info("No se han detectado eventos de alerta aún.")
            
    else:
        st.warning("La base de datos está vacía. Esperando datos del ESP32...")
        
except sqlite3.OperationalError:
    st.error("Error: No se encuentra la base de datos 'datos_iot.db'. Asegúrate de iniciar el servidor primero.")

# ============================================
# SISTEMA DE AUTO-ACTUALIZACIÓN
# ============================================
st.sidebar.title("Configuración")
autorefresh = st.sidebar.checkbox("Auto-actualizar cada 5 seg", value=True)

if autorefresh:
    time.sleep(5)
    st.rerun()