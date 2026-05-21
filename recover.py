import os
import sys
import psycopg2
import logging
import subprocess
from datetime import datetime

# ==========================================
# CONFIGURACIÓN DEL SISTEMA DE LOGS INTERNO
# ==========================================
nombre_log_script = f"log_script_restore_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S',
    handlers=[
        logging.FileHandler(nombre_log_script, encoding='utf-8') # Consola silenciada
    ]
)

# ==========================================
# CONFIGURACIÓN GENERAL
# ==========================================
DB_CONFIG = {
    "host": "sabina2-GOTA",
    "port": "5432",
    "dbname": "almacenamiento_db",
    "user": "user_tfg",
    "password": "user123"
}
NETWORKER_SERVER = "networker.stic.ull.es"

# Ruta para almacenar los logs detallados
CARPETA_LOGS_MASIVOS = "/disk/polvosm/polvosm2/backups_pedrohalo/pedrohalo/scripts_recover/logs_salida_restore"

def conectar_bd():
    try:
        return psycopg2.connect(**DB_CONFIG)
    except Exception as e:
        logging.error(f"No se pudo conectar a la BD: {e}")
        sys.exit(1)

def ejecutar_restore(backup_id, ruta_destino):
    # Aseguramos que los directorios existan
    os.makedirs(CARPETA_LOGS_MASIVOS, exist_ok=True)
    os.makedirs(ruta_destino, exist_ok=True)

    conn = conectar_bd()
    cursor = conn.cursor()

    try:
        logging.info(f"=== INICIANDO PETICIÓN DE RESTORE PARA BACKUP ID: {backup_id} ===")
        logging.info(f"Ruta de destino solicitada: {ruta_destino}")
        
        # 1. Obtener los datos del backup original
        cursor.execute("SELECT ssid, cloneid, name, volumen_cinta FROM operaciones_backup WHERE id = %s", (backup_id,))
        resultado = cursor.fetchone()
        
        if not resultado:
            logging.error(f"No se encontró un backup con el ID {backup_id} en la base de datos.")
            return
            
        ssid, cloneid, ruta_original, volumen = resultado
        logging.info(f"Datos recuperados - SSID: {ssid}, Ruta: {ruta_original}, Cinta: {volumen}")

        # 2. Registrar el inicio con estado 'running' (Sin comando_ejecutado)
        cursor.execute("""
            INSERT INTO operaciones_restore (backup_id, path_origen_cinta, path_destino_local, estado) 
            VALUES (%s, %s, %s, 'running') RETURNING id;
        """, (backup_id, ruta_original, ruta_destino))
        id_restore = cursor.fetchone()[0]
        conn.commit()
        logging.info(f"Registrado en BD operaciones_restore con ID {id_restore} (running).")

        # 3. Preparar el archivo de log físico para el volcado masivo
        fecha_actual = datetime.now()
        fichero_log_masivo = os.path.join(CARPETA_LOGS_MASIVOS, f"recover_ID{backup_id}_{fecha_actual.strftime('%Y%m%d_%H%M%S')}.txt")
        
        # 4. Construir y ejecutar el comando recover de NetWorker
        comando_recover = [
            "recover", "-s", NETWORKER_SERVER, 
            "-S", f"{ssid}/{cloneid}", 
            "-d", ruta_destino, 
            ruta_original
        ]
        
        logging.info(f"[NetWorker] Solicitando carga de cinta y extracción de datos... (Esto puede tardar)")
        
        # Ejecutamos desviando la salida verbosa al fichero físico txt
        with open(fichero_log_masivo, "w") as f_out:
            proceso = subprocess.run(comando_recover, stdout=f_out, stderr=subprocess.STDOUT)

        # 5. Determinar el estado final ('COMPLETED' o 'FAILED')
        if proceso.returncode == 0:
            estado_final = 'COMPLETED'
            logging.info(f"EXITO: Los datos han sido recuperados en {ruta_destino}")
        else:
            estado_final = 'FAILED'
            logging.error(f"FALLO: El proceso de recover devolvió código {proceso.returncode}")

        # 6. Actualizar el registro guardando estado final, ruta del log y la fecha_fin real
        fecha_fin = datetime.now()
        cursor.execute("""
            UPDATE operaciones_restore 
            SET estado = %s, log_salida = %s, fecha_fin = %s 
            WHERE id = %s
        """, (estado_final, fichero_log_masivo, fecha_fin, id_restore))
        
        conn.commit()

    except Exception as e:
        conn.rollback()
        logging.error(f"FALLO CRÍTICO EN SCRIPT: {e}")
    finally:
        cursor.close()
        conn.close()
        logging.info("=== PROCESO DE RESTORE FINALIZADO ===")

if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Uso: python3 ejecutor_recover.py <ID_OPERACION_BACKUP> <RUTA_DESTINO>")
        sys.exit(1)
        
    try:
        backup_input_id = int(sys.argv[1])
        ruta_destino_input = sys.argv[2]
        ejecutar_restore(backup_input_id, ruta_destino_input)
    except ValueError:
        print("Error: El ID del backup debe ser un número entero.")