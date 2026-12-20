-- Carga inicial de la tabla FIELDS con los valores de LOCAL/setup.csv
-- (#FIELD -> FIELD_NAME, #GRANDE / #MEDIANO / #PEQUEÑO -> ORCHARD).
-- SECTOR y RIDGE son INT NOT NULL se cargan los valores máximos.
-- Script idempotente: se puede ejecutar varias veces sin duplicar filas.

USE DB_FH;

INSERT INTO FIELDS (FIELD_NAME, ORCHARD, SECTOR, RIDGE, COMMENTS) VALUES
    ('GRANDE',  'Norte',    4, 40, NULL),
    ('GRANDE',  'Sur',      4, 40, NULL),
    ('GRANDE',  'Este',     4, 40, NULL),
    ('GRANDE',  'Oeste',    4, 40, NULL),
    ('MEDIANO', 'Noreste',  2, 30, NULL),
    ('MEDIANO', 'Este',     2, 30, NULL),
    ('MEDIANO', 'Sureste',  2, 30, NULL),
    ('PEQUEÑO', 'Levante',  1, 20, NULL),
    ('PEQUEÑO', 'Poniente', 1, 20, NULL)
ON DUPLICATE KEY UPDATE
    SECTOR   = VALUES(SECTOR),
    RIDGE    = VALUES(RIDGE),
    COMMENTS = VALUES(COMMENTS);

SELECT FIELD_NAME, ORCHARD, SECTOR, RIDGE, COMMENTS FROM FIELDS ORDER BY FIELD_NAME, ORCHARD;
