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

