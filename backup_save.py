import os
import sys
import psycopg2
import socket
import logging
import subprocess
from datetime import datetime

# ==========================================
# CONFIGURACIÓN DEL SISTEMA DE LOGS (SOLO ARCHIVO)
# ==========================================
nombre_log = f"log_ejecutor_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S',
    handlers=[
        logging.FileHandler(nombre_log, encoding='utf-8') # Silenciada la consola
    ]
)

# ==========================================
# CONFIGURACIÓN DE LA BD Y NETWORKER
# ==========================================
DB_CONFIG = {
    "host": "sabina2-GOTA", 
    "port": "5432",
    "dbname": "almacenamiento_db",
    "user": "user_tfg",
    "password": "user123"
}
NETWORKER_SERVER = "networker.stic.ull.es"
CLIENTE_ACTUAL = socket.gethostname()

def conectar_bd():
    try:
        return psycopg2.connect(**DB_CONFIG)
    except Exception as e:
        logging.error(f"No se pudo conectar a la BD: {e}")
        sys.exit(1)

def procesar_unidad_lote(conn, ruta_fichero):
    cursor = conn.cursor()
    try:
        nombre_fich = os.path.basename(ruta_fichero)
        ruta_absoluta = os.path.abspath(ruta_fichero)
        logging.info(f"--- PROCESANDO: {nombre_fich} ---")

        # Fase 1: Registro inicial (Columna peso_total_estimado eliminada)
        query_lote = "INSERT INTO lotes_ficheros (nombre_fichero, ruta_absoluta, servidor_origen) VALUES (%s, %s, %s) RETURNING id;"
        cursor.execute(query_lote, (nombre_fich, ruta_absoluta, CLIENTE_ACTUAL))

        lote_id = cursor.fetchone()[0]

        query_ruta = "INSERT INTO rutas_detalle (lote_id, path_completo, orden_en_fichero) VALUES (%s, %s, %s);"
        with open(ruta_fichero, 'r') as f:
            for i, linea in enumerate(f, start=1):
                path_limpio = linea.strip()
                if path_limpio:
                    cursor.execute(query_ruta, (lote_id, path_limpio, i))
        
        logging.info(f"Registrado en BD con ID {lote_id}.")
        conn.commit()

        # Fase 2: NetWorker
        fecha_inicio_backup = datetime.now()
        logging.info(f"[NetWorker] Iniciando backup en cinta para: {nombre_fich}")
        
        # --- SISTEMA DE LOGS HÍBRIDOS PARA SAVE ---
        CARPETA_LOGS_MASIVOS = "/disk/polvosm/polvosm2/backups_pedrohalo/pedrohalo/scripts_save/logs_backup"
        os.makedirs(CARPETA_LOGS_MASIVOS, exist_ok=True)
        
        # Nombramos el log físico con el ID del lote y la fecha
        fichero_log_masivo = os.path.join(CARPETA_LOGS_MASIVOS, f"save_ID{lote_id}_{nombre_fich}_{fecha_inicio_backup.strftime('%Y%m%d_%H%M%S')}.txt")
        
        comando_save = ["save", "-s", NETWORKER_SERVER, "-I", ruta_absoluta]
        
        # Ejecutamos desviando stdout y stderr directamente al fichero físico en disco
        with open(fichero_log_masivo, "w") as f_out:
            resultado_save = subprocess.run(comando_save, stdout=f_out, stderr=subprocess.STDOUT)
            
        # Guardamos en la base de datos ÚNICAMENTE la ruta absoluta al fichero masivo
        log_salida_bd = fichero_log_masivo
        # --------------------------------------------
        
        if resultado_save.returncode == 0:
            logging.info("[NetWorker] Backup completado. Extrayendo metadatos con mminfo...")
            
            # Usamos nsavetime y totalsize, y añadimos ordenamiento por tiempo (-ot)
            comando_mminfo = [
                "mminfo", "-s", NETWORKER_SERVER, 
                "-q", f"client={CLIENTE_ACTUAL},savetime>=today", 
                "-ot", 
                "-r", "nsavetime,name,totalsize,ssid,cloneid,client,ssflags,volume"
            ]
            resultado_mminfo = subprocess.run(comando_mminfo, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
            
            if resultado_mminfo.returncode == 0:
                lineas_mminfo = resultado_mminfo.stdout.strip().split('\n')
                # La última línea es la más reciente
                ultima_linea = lineas_mminfo[-1].split()
                
                try:
                    n_savetime = ultima_linea[0]
                    n_name     = ultima_linea[1]
                    n_totalsize= ultima_linea[2]
                    n_ssid     = ultima_linea[3]
                    n_cloneid  = ultima_linea[4]
                    n_client   = ultima_linea[5]
                    n_ssflags  = ultima_linea[6]
                    n_volume   = ultima_linea[7]
                    
                    # Query de inserción alineada con el esquema DDL
                    query_op = """
                        INSERT INTO operaciones_backup 
                        (lote_id, ssid, cloneid, client, name, savetime, sumsize, ssflags, volumen_cinta, fecha_inicio, fecha_fin, estado, log_salida) 
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
                    """
                    
                    cursor.execute(query_op, (
                        lote_id, 
                        n_ssid, 
                        n_cloneid, 
                        n_client, 
                        n_name, 
                        int(n_savetime), 
                        int(n_totalsize), 
                        n_ssflags, 
                        n_volume,             
                        fecha_inicio_backup,  
                        datetime.now(),       
                        'COMPLETED',          
                        log_salida_bd         
                    ))
                    conn.commit()
                    logging.info(f"EXITO TOTAL: SSID: {n_ssid}, Tamaño: {n_totalsize} bytes, Cinta: {n_volume}")
                except (IndexError, ValueError) as parse_error:
                     logging.error(f"Fallo parseando salida de mminfo: {parse_error}")
            else:
                logging.error(f"Error en mminfo: {resultado_mminfo.stderr}")
        else:
            logging.error(f"El backup falló con código: {resultado_save.returncode}")
            
            query_op_fallo = """
                INSERT INTO operaciones_backup 
                (lote_id, fecha_inicio, fecha_fin, estado, log_salida) 
                VALUES (%s, %s, %s, %s, %s);
            """
            cursor.execute(query_op_fallo, (lote_id, fecha_inicio_backup, datetime.now(), 'FAILED', log_salida_bd))
            conn.commit()
            
    except Exception as e:
        conn.rollback()
        logging.error(f"FALLO CRITICO: {e}")
    finally:
        cursor.close()

def main():
    logging.info("=== INICIANDO SCRIPT EJECUTOR DE BACKUPS ===")
    if len(sys.argv) < 2:
        logging.error("Uso incorrecto. Ejecuta: python3 backup_save.py <fichero.txt o carpeta/>")
        sys.exit(1)
    entrada = sys.argv[1]
    conn = conectar_bd()
    if os.path.isdir(entrada):
        ficheros = [os.path.join(entrada, f) for f in os.listdir(entrada) if f.endswith(".txt")]
        for f in sorted(ficheros):
            procesar_unidad_lote(conn, f)
    else:
        procesar_unidad_lote(conn, entrada)
    conn.close()
    logging.info("=== PROCESO GLOBAL FINALIZADO ===")

if __name__ == "__main__":
    main()