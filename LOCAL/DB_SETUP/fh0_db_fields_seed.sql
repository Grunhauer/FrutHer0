-- Carga inicial de la tabla FIELDS con los valores de LOCAL/setup.csv
-- (#FIELD -> FIELD_NAME, #GRANDE / #MEDIANO / #PEQUEÑO -> ORCHARD).
-- SECTOR y RIDGE son INT NOT NULL y setup.csv no los contiene: se cargan a 1.
-- Script idempotente: se puede ejecutar varias veces sin duplicar filas.

USE DB_FH;

INSERT INTO FIELDS (FIELD_NAME, ORCHARD, SECTOR, RIDGE, COMMENTS) VALUES
    ('GRANDE',  'Norte',    1, 1, NULL),
    ('GRANDE',  'Sur',      1, 1, NULL),
    ('GRANDE',  'Este',     1, 1, NULL),
    ('GRANDE',  'Oeste',    1, 1, NULL),
    ('MEDIANO', 'Noreste',  1, 1, NULL),
    ('MEDIANO', 'Este',     1, 1, NULL),
    ('MEDIANO', 'Sureste',  1, 1, NULL),
    ('PEQUEÑO', 'Levante',  1, 1, NULL),
    ('PEQUEÑO', 'Poniente', 1, 1, NULL)
ON DUPLICATE KEY UPDATE
    SECTOR   = VALUES(SECTOR),
    RIDGE    = VALUES(RIDGE),
    COMMENTS = VALUES(COMMENTS);

SELECT FIELD_NAME, ORCHARD, SECTOR, RIDGE, COMMENTS FROM FIELDS ORDER BY FIELD_NAME, ORCHARD;
