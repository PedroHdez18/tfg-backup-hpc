-- 1. Tabla de Lotes (Lo que planificamos)
CREATE TABLE lotes_ficheros (
    id SERIAL PRIMARY KEY,
    nombre_fichero VARCHAR(255) NOT NULL,
    ruta_absoluta VARCHAR(500) NOT NULL,
    servidor_origen VARCHAR(50),
    fecha_procesado TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 2. Tabla de Rutas (El detalle de carpetas dentro del lote)
CREATE TABLE rutas_detalle (
    id SERIAL PRIMARY KEY,
    lote_id INT REFERENCES lotes_ficheros(id) ON DELETE CASCADE,
    path_completo VARCHAR(1000) NOT NULL,
    orden_en_fichero INT
);

-- 3. Tabla de Operaciones de Backup (Resultado de save + mminfo)
CREATE TABLE operaciones_backup (
    id SERIAL PRIMARY KEY,
    lote_id INT REFERENCES lotes_ficheros(id),
    
    -- Campos específicos de Networker (mminfo)
        -- quitar not null a todo
    ssid VARCHAR(100),   -- ID del Save Set
    cloneid VARCHAR(100),         -- ID del Clon (Vital para recover)
    client VARCHAR(100),          -- Máquina cliente (ej: barbusano)
    name VARCHAR(500),            -- Nombre del save set
    savetime BIGINT,              -- Timestamp de Unix del backup
    sumsize BIGINT,               -- Tamaño real en cinta
    ssflags VARCHAR(50),          -- Flags (v, r, F...)
    
    -- Campos de control adicionales
    volumen_cinta VARCHAR(100),
    fecha_inicio TIMESTAMP,
    fecha_fin TIMESTAMP,
    estado VARCHAR(20) CHECK (estado IN ('PENDING', 'running', 'COMPLETED', 'FAILED')),
    log_salida TEXT
);

-- -- 4. Tabla de Operaciones de Restore (Diseño Definitivo, Simétrico y Estilizado)
-- CREATE TABLE operaciones_restore (
--     id SERIAL PRIMARY KEY,
--     backup_id INT REFERENCES operaciones_backup(id),                    -- Vínculo con el backup original
--     path_origen_cinta VARCHAR(1000),                                    -- Carpeta recuperada desde la cinta
--     path_destino_local VARCHAR(1000),                                   -- Destino local de la restauración
--     fecha_inicio TIMESTAMP DEFAULT CURRENT_TIMESTAMP,                   -- Timestamp de inicio del restore
--     fecha_fin TIMESTAMP,                                                -- Timestamp de finalización del restore
--     estado VARCHAR(20) CHECK (estado IN ('PENDING', 'running', 'COMPLETED', 'FAILED')), -- Control de estados
--     log_salida TEXT                                                     -- Ruta absoluta al log físico detallado .txt
-- );