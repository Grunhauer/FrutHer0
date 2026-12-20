#!/usr/bin/python3
# **********************************************************************
# **********************************************************************
# Program: FH0_DB_v1.py
# Info: Package with al methods for DataBases
# Author: Juan H. Mañas Méndez
# Email: grunhauer@hotmail.es
# Date: May, 2026 - Jun, 2026
# Version: v1
# Add new worker, Modify worker, Find worker, Check worker
# **********************************************************************
# **********************************************************************

# **********************************************************************
# LIBRARIES
# **********************************************************************
import MySQLdb as mariadb
import traceback

DB_HOST = "localhost"
DB_USER = "fh0_user"


# Method to set host and user of the DB (read from setup.csv)
def fun_set_db_conn(host, user):
    global DB_HOST, DB_USER
    DB_HOST = str(host)
    DB_USER = str(user)


def _connect(scheme, pdb_local):
    return mariadb.connect(host=DB_HOST, user=DB_USER, passwd=pdb_local, db=scheme)


# Run a SELECT. Returns a list of rows ([] if no data) or -1 if the query fails
def _select(scheme, pdb_local, sql, args, msg):
    db = None
    try:
        db = _connect(scheme, pdb_local)
        cur = db.cursor()
        cur.execute(sql, args)
        return list(cur.fetchall())
    except Exception:
        print(msg)
        print(traceback.format_exc())
        return -1
    finally:
        if db is not None:
            db.close()


# Run an INSERT/UPDATE. Returns 0 if OK or -1 if the query fails
def _write(scheme, pdb_local, sql, args, msg):
    db = None
    try:
        db = _connect(scheme, pdb_local)
        cur = db.cursor()
        cur.execute(sql, tuple(str(x) for x in args))
        db.commit()
        return 0
    except Exception:
        print(msg)
        print(traceback.format_exc())
        return -1
    finally:
        if db is not None:
            db.close()

#-------------------------------------------------------------------------------#
#                METHODS FOR WORKERS_ID                                         #
#-------------------------------------------------------------------------------#

def fun_add_neworker(data, scheme, pdb_local):
    sql = 'INSERT INTO ' + scheme + '.WORKERS_ID(DNI, NAME, SURNAME, ENABLE, ROLE, LANGUAGE, PASSWORD, GANG, CONTRACTOR) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)'
    return _write(scheme, pdb_local, sql, data[0:9],
                  'GUARDAR BD: Fallo al insertar en tabla WORKERS_ID.')


# Method to modify workers profile
def fun_change_worker(data, scheme, pdb_local):
    sql = 'UPDATE ' + scheme + \
          '.WORKERS_ID SET NAME = %s, SURNAME = %s, ENABLE= %s, ROLE= %s, LANGUAGE= %s, PASSWORD= %s, GANG= %s, CONTRACTOR= %s WHERE DNI = %s ;'
    args = list(data[1:9]) + [data[0]]
    return _write(scheme, pdb_local, sql, args,
                  'GUARDAR BD: Fallo al modificar tabla WORKERS_ID.')


# Method for find workers by DNI
def fun_find_worker(dni, scheme, pdb_local):
    return _select(scheme, pdb_local,
                   'SELECT * FROM ' + scheme + '.WORKERS_ID WHERE DNI = %s;', (str(dni),),
                   'CONSULTA BD: Fallo en WORKERS_ID.')


# Method for find workers by DNI rdy to work
def fun_worker_rdy(dni, scheme, pdb_local):
    return _select(scheme, pdb_local,
                   'SELECT * FROM ' + scheme + '.WORKERS_ID WHERE DNI = %s AND ENABLE = 1;',
                   (str(dni),), 'CONSULTA BD: Fallo en WORKERS_ID.')


# Method for checking DNI and PASSWORD (for ENABLE workers)
def fun_check_worker(dni, password, scheme, pdb_local):
    return _select(scheme, pdb_local,
                   'SELECT * FROM ' + scheme + '.WORKERS_ID WHERE DNI = %s AND PASSWORD = %s AND ENABLE = 1;',
                   (str(dni), str(password)), 'CONSULTA BD: Fallo en WORKERS_ID.')


#-------------------------------------------------------------------------------#
#                METHODS FOR WORKERS_LOG                                        #
#-------------------------------------------------------------------------------#
def fun_get_last_reg_wl(scheme, pdb_local):  # GET LAST REGISTER FROM WORKERS_LOG (RESUME OR NOT)
    return _select(scheme, pdb_local,
                   'SELECT * FROM WORKERS_LOG WHERE ID = (SELECT MAX(ID) FROM WORKERS_LOG);', None,
                   'CONSULTA BD: Fallo consulta get_last_reg en WORKERS_LOG.')


def fun_finish_bin(scheme, pdb_local):  # SET LAST REGISTER FROM WORKERS_LOG AS FINISHED
    return _write(scheme, pdb_local,
                  "UPDATE WORKERS_LOG SET BIN_END = 'FINISHED' WHERE ID = (SELECT ID FROM (SELECT MAX(ID) AS ID FROM WORKERS_LOG) AS LAST_REG);",
                  (), 'CONSULTA BD: Fallo finalizado BIN en WORKERS_LOG.')


def fun_get_bin_started(bin_id, scheme, pdb_local):  # GET FIRST REGISTER FROM BIN (RESUME NEDDED)
    return _select(scheme, pdb_local,
                   'SELECT * FROM WORKERS_LOG WHERE ID = (SELECT MIN(ID) FROM WORKERS_LOG WHERE BIN_ID = %s);',
                   (str(bin_id),), 'CONSULTA BD: Fallo consulta get_bin_started en WORKERS_LOG.')


def fun_get_bin_cubos(bin_id, scheme, pdb_local):  # GET nº CUBOS FROM BIN (RESUME NEDDED)
    res = _select(scheme, pdb_local,
                  "SELECT COUNT(*) FROM WORKERS_LOG WHERE BIN_ID = %s AND GOOD = 'True';",
                  (str(bin_id),), 'CONSULTA BD: Fallo consulta get_bin_cubos en WORKERS_LOG.')
    if res == -1:
        return -1
    return int(res[0][0])


def fun_reg_worker_log(data, scheme, pdb_local):
    sql = 'INSERT INTO ' + scheme + '.WORKERS_LOG(FIELD, ORCHARD, SECTOR, RIDGE, DATE_LOG, TIME_LOG, DNI, SPECIE, QUALITY, KGS, TAM, TRYS, BIN_ID, BIN_KGS, BIN_TAM, BIN_END, GPS_LAT, GPS_LON, TEMP, HUMIDITY, PRESSURE, ALTITUDE, PHOTO_URL, GOOD) VALUES (' + ', '.join(['%s'] * 24) + ')'
    return _write(scheme, pdb_local, sql, data[0:24],
                  'GUARDAR BD: Fallo en tabla WORKERS_LOG.')


# Method for checking all workers in current DATE_LOG)
def fun_workers_today(date, scheme, pdb_local):
    return _select(scheme, pdb_local,
                   'SELECT * FROM ' + scheme + '.WORKERS_LOG WHERE DATE_LOG = %s;', (str(date),),
                   'CONSULTA BD: Fallo consulta workers_today en WORKERS_LOG.')

#-------------------------------------------------------------------------------#
#                METHODS FOR MACHINE_LOG                                        #
#-------------------------------------------------------------------------------#
def fun_reg_machine_log(data, scheme, pdb_local):
    sql = 'INSERT INTO ' + scheme + '.MACHINE_LOG(DATE_LOG, TIME_LOG, CPU0_LOAD, CPU1_LOAD, CPU2_LOAD, CPU3_LOAD, CPU_FREQ_MHZ, CPU_TEMP_C, RAM_USAGE, HDD_USAGE, V_BATT, I_BATT) VALUES (' + ', '.join(['%s'] * 12) + ')'
    return _write(scheme, pdb_local, sql, data[0:12],
                  'GUARDAR BD: Fallo en tabla MACHINE_LOG.')

#-------------------------------------------------------------------------------#
#                METHODS FOR FIELDS                                             #
#-------------------------------------------------------------------------------#
def fun_get_fields(scheme, pdb_local):  # GET FIELDS LIST (FIELD_NAME, ORCHARD)
    return _select(scheme, pdb_local,
                   'SELECT FIELD_NAME, ORCHARD FROM ' + scheme + '.FIELDS ORDER BY FIELD_NAME, ORCHARD;',
                   None, 'CONSULTA BD: Fallo consulta get_fields en FIELDS.')


def fun_get_fields_limits(scheme, pdb_local):  # GET MAX SECTOR AND MAX RIDGE FROM FIELDS
    return _select(scheme, pdb_local,
                   'SELECT MAX(SECTOR), MAX(RIDGE) FROM ' + scheme + '.FIELDS;',
                   None, 'CONSULTA BD: Fallo consulta get_fields_limits en FIELDS.')

#EOF
