#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
TFG - Sistema de Gestión de Almacenamiento Masivo HPC.
Autor: Pedro
Fecha: 2026-01-12

Script Planificador (Versión V8 - SOLO DIRECTORIOS ESTRICTO).

CAMBIO DE PARADIGMA:
- PRIORIDAD 1: El output chunk SOLO puede contener rutas de directorios.
- PRIORIDAD 2: Minimizar el número de operaciones (rutas).
- PRIORIDAD 3: Intentar respetar el límite de 3TB, pero SALTARSELO si
  es necesario para cumplir la Prioridad 1 y 2.

ALGORITMO DE DECISIÓN "CAJA OPACA":
1. Escaneamos un directorio.
2. Si tamaño total < 3TB -> LO COGEMOS (Ruta del directorio). FIN.
3. Si tamaño total > 3TB:
   - CHECK A: ¿Tiene ficheros sueltos en su raíz?
     SI -> NO SE PUEDE DIVIDIR. Lo cogemos entero (Gigante). FIN.
   - CHECK B: ¿Tiene demasiados subdirectorios (> 50)?
     SI -> DEMASIADAS OPERACIONES. Lo cogemos entero (Gigante). FIN.
   - CHECK C: Está limpio y tiene pocos hijos.
     SI -> Entramos recursivamente a evaluar a los hijos.
"""

import os
import subprocess
import sys
from datetime import datetime

# --- CONFIGURACIÓN ---
BASE_DIRS_A_ESCANEAR = [
    # --- Servidor POLVOSM ---
    "/disk/polvosm/polvosm0",
    "/disk/polvosm/polvosm1",
    "/disk/polvosm/polvosm2",
    "/disk/polvosm/polvosm4",

    # --- Servidor GAROE ---
    "/disk/garoe/garoe0",
    "/disk/garoe/garoe1",
    "/disk/garoe/garoe2",
    "/disk/garoe/garoe3",
    "/disk/garoe/garoe4",
    "/disk/garoe/garoe5",
    "/disk/garoe/garoe6",

    # --- Servidor GUAYDIL ---
    # "/disk/guaydil",    # guaydil-GOTA:/disk/data
    # "/home",            # guaydil-GOTA:/disk/homes/sabinas_home
    # "/homecyc",         # guaydil-GOTA:/disk/homes/cycs_home

    # --- Servidor CEDRO ---
    "/disk/cedro/cedro0",
    "/disk/cedro/cedro1",
    "/disk/cedro/cedro2",
    "/disk/cedro/cedro3",
    "/disk/cedro/cedro4",
    "/disk/cedro/cedro5",
    "/disk/cedro/cedro6",

    # --- Servidor TINGUARO ---
    "/disk/tinguaro/ssd",
    "/disk/tinguaro/tinguaro0",
    "/disk/tinguaro/tinguaro1",
    "/disk/tinguaro/tinguaro2",

    # --- Servidor TILO ---
    "/disk/tilo/tilo0",
    "/disk/tilo/tilo1",
    "/disk/tilo/tilo2",
    "/disk/tilo/tilo3",

    # --- Servidor BARBUSANO ---
    "/disk/barbusano/barbusano0",
    "/disk/barbusano/barbusano1",
    "/disk/barbusano/barbusano2",
    "/disk/barbusano/barbusano3",
]

MAX_CHUNK_SIZE_TB = 3.0
MAX_CHUNK_SIZE_BYTES = MAX_CHUNK_SIZE_TB * (1024**4)

# UMBRAL DE FRAGMENTACIÓN:
# Si un directorio tiene más de X carpetas hijas, preferimos llevarnos
# el padre entero (aunque pese mucho) antes que generar X rutas en el chunk.
# Valor recomendado: entre 20 y 50.
MAX_SUBDIRS_THRESHOLD = 50 

OUTPUT_DIR = "output_chunks_v8_all" 


def log_message(message, is_error=False):
    """Logging con flush."""
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    prefix = "ERROR" if is_error else "INFO"
    print(f"[{now}] [{prefix}] {message}", file=sys.stderr if is_error else sys.stdout, flush=True)

class ChunkManager:
    """Gestor de Estado Global."""
    def __init__(self, output_base_name):
        self.output_base_name = output_base_name
        self.chunk_counter = 1
        self.current_paths = []
        self.current_size = 0

    def add_directory(self, path, size):
        """
        Añade UN DIRECTORIO al lote.
        """
        # Si el directorio es GIGANTE (>3TB), va a un chunk aislado inmediatamente.
        # Esto pasará cuando tengamos que coger un padre entero por tener ficheros sueltos.
        if size > MAX_CHUNK_SIZE_BYTES:
            log_message(f"¡Directorio GIGANTE indivisible!: {path} ({size/1024**4:.2f} TiB)", is_error=True)
            self.flush()
            self._write_file([path], is_giant=True)
            return

        # Lógica estándar de llenado
        if self.current_size + size <= MAX_CHUNK_SIZE_BYTES:
            self.current_paths.append(path)
            self.current_size += size
        else:
            self.flush()
            self.current_paths = [path]
            self.current_size = size

    def flush(self):
        if self.current_paths:
            self._write_file(self.current_paths, is_giant=False)
            self.current_paths = []
            self.current_size = 0

    def _write_file(self, paths, is_giant=False):
        suffix = "_GIGANTE" if is_giant else ""
        filename = f"{self.output_base_name}_chunk_{self.chunk_counter}{suffix}.txt"
        filepath = os.path.join(OUTPUT_DIR, filename)
        
        try:
            with open(filepath, 'w', encoding='utf-8') as f:
                for p in paths:
                    f.write(p + "\n")
            log_message(f"Chunk Generado: {filename} ({len(paths)} directorios)")
            self.chunk_counter += 1
        except IOError as e:
            log_message(f"Error escribiendo {filepath}: {e}", is_error=True)


def has_files_in_root(directory_path):
    """
    DETECTA FICHEROS SUELTOS.
    Usa 'find' para ver si hay al menos un fichero en la raíz del directorio.
    Retorna True si hay ficheros (lo que nos obliga a no dividir).
    """
    # find [path] -maxdepth 1 -type f -print -quit
    # Encuentra ficheros, imprime el primero y sale inmediatamente (muy rápido).
    cmd = ['find', directory_path, '-maxdepth', '1', '-type', 'f', '-print', '-quit']
    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, check=False
        )
        return bool(result.stdout.strip())
    except Exception:
        return False # Ante error, asumimos False para no bloquear, o True para ser conservadores.

def get_subdirectories_info(directory_path):
    """
    Obtiene SOLO los subdirectorios hijos y el tamaño TOTAL del padre.
    Usa 'du --max-depth=1 -b'.
    """
    items = []
    clean_path = os.path.realpath(directory_path)
    
    # IMPORTANTE: NO usamos -a. Solo queremos directorios.
    cmd = ['du', '--max-depth=1', '-b', clean_path]

    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, check=False,
            encoding='utf-8', errors='ignore'
        )
        
        total_size_parent = 0
        
        for line in result.stdout.splitlines():
            parts = line.split('\t')
            if len(parts) < 2: continue
            try:
                size = int(parts[0])
                path = parts[1]
                
                # du devuelve una línea con el total del padre (la ruta scanneada)
                if os.path.realpath(path) == clean_path:
                    total_size_parent = size
                    continue
                
                items.append({'path': path, 'size': size})
            except ValueError:
                continue
                
        return items, total_size_parent

    except Exception as e:
        log_message(f"Error escaneando {clean_path}: {e}", is_error=True)
        return [], 0

def process_directory(directory_to_scan, chunk_manager):
    """
    Lógica V8: Caja Opaca.
    """
    log_message(f"Analizando: {directory_to_scan}")

    # 1. Obtenemos lista de subdirectorios y el peso TOTAL de la carpeta actual
    subdirs, total_size = get_subdirectories_info(directory_to_scan)

    # --- REGLA 1: Si cabe entero, nos lo llevamos entero ---
    if total_size <= MAX_CHUNK_SIZE_BYTES:
        chunk_manager.add_directory(directory_to_scan, total_size)
        return

    # --- REGLA 2: Si pesa mucho, miramos si estamos OBLIGADOS a llevárnoslo entero ---
    
    # 2.A: ¿Hay ficheros sueltos? Si hay ficheros, no podemos listarlos en el chunk.
    # Solución: Coger la carpeta padre entera.
    if has_files_in_root(directory_to_scan):
        log_message(f"DIR > 3TB con FICHEROS SUELTOS: {directory_to_scan}. No se divide.")
        chunk_manager.add_directory(directory_to_scan, total_size)
        return

    # 2.B: ¿Hay demasiados hijos? Si hay 200 carpetas, mejor coger 1 padre que 200 hijos.
    if len(subdirs) > MAX_SUBDIRS_THRESHOLD:
        log_message(f"DIR > 3TB con demasiados hijos ({len(subdirs)}): {directory_to_scan}. No se divide.")
        chunk_manager.add_directory(directory_to_scan, total_size)
        return

    # --- REGLA 3: Si llegamos aquí, es un directorio "limpio" ---
    # Es grande, no tiene ficheros sueltos, y tiene pocos subdirectorios.
    # Es seguro entrar y dividirlo.
    log_message(f"Dividiendo DIR Gigante Limpio: {directory_to_scan}")
    
    # Ordenamos para procesar los grandes primero
    subdirs.sort(key=lambda x: x['size'], reverse=True)
    
    for subdir in subdirs:
        process_directory(subdir['path'], chunk_manager)


def main():
    log_message("--- INICIANDO PLANIFICADOR V8 (Solo Directorios Estricto) ---")
    
    if not BASE_DIRS_A_ESCANEAR:
        log_message("ERROR: Lista vacía.", is_error=True)
        sys.exit(1)

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    for base_dir in BASE_DIRS_A_ESCANEAR:
        if not os.path.exists(base_dir):
            continue
            
        log_message(f"--- RAÍZ: {base_dir} ---")
        output_base_name = os.path.basename(base_dir.rstrip('/'))
        manager = ChunkManager(output_base_name)
        
        process_directory(base_dir, manager)
        manager.flush()

    log_message("--- FIN DEL PROCESO ---")

if __name__ == "__main__":
    main()