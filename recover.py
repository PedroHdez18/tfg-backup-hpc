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