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