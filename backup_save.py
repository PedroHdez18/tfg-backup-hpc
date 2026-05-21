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