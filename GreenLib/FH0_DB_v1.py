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
import datetime
import os

#-------------------------------------------------------------------------------#
#                METHODS FOR WORKERS_ID                                         #
#-------------------------------------------------------------------------------#

def fun_add_neworker(data, scheme, pdb_local):
    try:
        db = mariadb.connect(host="localhost", user="NW_user", passwd = pdb_local, db=scheme)
        cur = db.cursor()
    
        sql = 'INSERT INTO ' + scheme + '.WORKERS_ID(DNI, NAME, SURNAME, ENABLE, ROLE, LANGUAGE, PASSWORD, GANG, CONTRACTOR) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)'
        args = (
                    str(data[0]),
                    str(data[1]),
                    str(data[2]),
                    str(data[3]),
                    str(data[4]),
                    str(data[5]),
                    str(data[6]),
                    str(data[7]),
                    str(data[8]),
                )
        cur.execute(sql, args)
        db.commit()
        db.close()
        return 0
    except Exception:
        print('GUARDAR BD: Fallo al insertar en tabla WORKERS_ID.')
        print(traceback.format_exc())
        return -1
    
# Method to modify workers profile
def fun_change_worker(data, scheme, pdb_local):
    try:
        db = mariadb.connect(host="localhost", user="NW_user", passwd = pdb_local, db=scheme)
        cur = db.cursor()

        sql = 'UPDATE ' + scheme + \
              '.WORKERS_ID SET NAME = %s, SURNAME = %s, ENABLE= %s, ROLE= %s, LANGUAGE= %s, PASSWORD= %s, GANG= %s, CONTRACTOR= %s WHERE DNI = %s ;'
        args = (
                    str(data[1]),
                    str(data[2]),
                    str(data[3]),
                    str(data[4]),
                    str(data[5]),
                    str(data[6]),
                    str(data[7]),
                    str(data[8]),
                    str(data[0]),
                )
        cur.execute(sql, args)
        db.commit()
        db.close()
        return 0
    except Exception:
        print('GUARDAR BD: Fallo al modificar tabla WORKERS_ID.')
        print(traceback.format_exc())
        return -1


# Method for find workers by DNI
def fun_find_worker(dni, scheme, pdb_local):
    dataUser = -1
    try:
        db = mariadb.connect(
            host="localhost", user="NW_user", passwd = pdb_local, db=scheme)
        cur = db.cursor()
        cur.execute(
            "SELECT * from " + scheme + ".WORKERS_ID WHERE DNI = '" + str(dni) + "';")
        dataUser = cur.fetchall()
        db.close()
    except Exception:
        print('CONSULTA BD: Fallo en WORKERS_ID.')
        print(traceback.format_exc()) 
    return dataUser


# Method for find workers by DNI rdy to work
def fun_worker_rdy(dni, scheme, pdb_local):
    dataUser = -1
    try:
        db = mariadb.connect(
            host="localhost", user="NW_user", passwd = pdb_local, db=scheme)
        cur = db.cursor()
        cur.execute(
            "SELECT * from " + scheme + ".WORKERS_ID WHERE DNI = '" + str(dni) +
            "' AND ENABLE = 1;")
        dataUser = cur.fetchall()
        db.close()
    except Exception:
        print('CONSULTA BD: Fallo en WORKERS_ID.')
        print(traceback.format_exc()) 
    return dataUser


# Method for checking DNI and PASSWORD (for ENABLE workers)
def fun_check_worker(dni, password, scheme, pdb_local):
    dataUser = -1
    try:
        db = mariadb.connect(
            host="localhost", user="NW_user", passwd = pdb_local, db=scheme)
        cur = db.cursor()
        cur.execute(
            "SELECT * from " + scheme + ".WORKERS_ID WHERE DNI = '" +
            str(dni) + "' AND PASSWORD = '" + str(password) + "' AND ENABLE = 1;")
        dataUser = cur.fetchall()
        db.close()
    except Exception:
        print('CONSULTA BD: Fallo en WORKERS_ID.')
        print(traceback.format_exc()) 
    return dataUser


#-------------------------------------------------------------------------------#
#                METHODS FOR WORKERS_LOG                                        #
#-------------------------------------------------------------------------------#
def fun_get_last_reg_wl(scheme, pdb_local):  # GET LAST REGISTER FROM WORKERS_LOG (RESUME OR NOT)
    dataUser = -1
    try:
        db = mariadb.connect(host="localhost", user="NW_user", passwd = pdb_local, db=scheme)
        cur = db.cursor()
        cur.execute('SELECT * FROM WORKERS_LOG WHERE ID = (SELECT MAX(ID) FROM WORKERS_LOG);')
        dataUser = cur.fetchall()
        db.close()
    except Exception:
        print('CONSULTA BD: Fallo consulta get_last_reg en WORKERS_LOG.')
        print(traceback.format_exc()) 
    return dataUser


def fun_finish_bin(scheme, pdb_local):  # GET LAST REGISTER FROM WORKERS_LOG (RESUME OR NOT)
    done = -1
    try:
        db = mariadb.connect(host="localhost", user="NW_user", passwd = pdb_local, db=scheme)
        cur = db.cursor()
        cur.execute('SELECT MAX(ID) FROM WORKERS_LOG;')
        dataUser = cur.fetchall()
        index = str(dataUser[0][0])
        cur.execute("UPDATE WORKERS_LOG SET BIN_END = 'FINISHED' WHERE ID = "+ index +";")
        db.commit()
        db.close()
        done = 0
    except Exception:
        print('CONSULTA BD: Fallo finalizado BIN en WORKERS_LOG.')
        print(traceback.format_exc()) 
    return done


def fun_get_bin_started(bin_id, scheme, pdb_local):  # GET FIRST REGISTER FROM BIN (RESUME NEDDED)
    dataUser = -1
    try:
        db = mariadb.connect(host="localhost", user="NW_user", passwd = pdb_local, db=scheme)
        cur = db.cursor()
        cur.execute("SELECT * FROM WORKERS_LOG WHERE ID = (SELECT MIN(ID) FROM WORKERS_LOG WHERE BIN_ID = '" +
                    bin_id + "');")
        dataUser = cur.fetchall()
        db.close()
    except Exception:
        print('CONSULTA BD: Fallo consulta get_last_reg en WORKERS_LOG.')
        print(traceback.format_exc()) 
    return dataUser


def fun_get_bin_cubos(bin_id, scheme, pdb_local):  # GET nº CUBOS FROM BIN (RESUME NEDDED)
    cubos = -1
    try:
        db = mariadb.connect(host="localhost", user="NW_user", passwd = pdb_local, db=scheme)
        cur = db.cursor()
        cur.execute("SELECT * FROM WORKERS_LOG WHERE (BIN_ID = '" + bin_id + "' AND GOOD ='True');")
        dataUser = cur.fetchall()
        cubos = len(dataUser)
        db.close()
    except Exception:
        print('CONSULTA BD: Fallo consulta get_last_reg en WORKERS_LOG.')
        print(traceback.format_exc()) 
    return cubos


def fun_reg_worker_log(data, scheme, pdb_local):
    try:
        db = mariadb.connect(host="localhost", user="NW_user", passwd = pdb_local, db=scheme)
        cur = db.cursor()
    
        sql = 'INSERT INTO ' + scheme + '.WORKERS_LOG(FIELD, ORCHARD, SECTOR, RIDGE, DATE_LOG, TIME_LOG, DNI, SPECIE, QUALITY, KGS, TAM, TRYS, BIN_ID, BIN_KGS, BIN_TAM, BIN_END, GPS_LAT, GPS_LON, TEMP, HUMIDITY, PRESSURE, ALTITUDE, PHOTO_URL, GOOD) VALUES (%s,%s,%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)'
        args = (
                    str(data[0]),
                    str(data[1]),
                    str(data[2]),
                    str(data[3]),
                    str(data[4]),
                    str(data[5]),
                    str(data[6]),
                    str(data[7]),
                    str(data[8]),
                    str(data[9]),
                    str(data[10]),
                    str(data[11]),
                    str(data[12]),
                    str(data[13]),
                    str(data[14]),
                    str(data[15]),
                    str(data[16]),
                    str(data[17]),
                    str(data[18]),
                    str(data[19]),
                    str(data[20]),
                    str(data[21]),
                    str(data[22]),
                    str(data[23]),
                )
        cur.execute(sql, args)
        db.commit()
        db.close()
        return 0
    except Exception:
        print('GUARDAR BD: Fallo en tabla WORKERS_LOG.')
        print(traceback.format_exc())
        return -1



# Method for checking all workers in current DATE_LOG)
def fun_workers_today(date, scheme, pdb_local):
    dataUser = -1
    try:
        db = mariadb.connect(host="localhost", user="NW_user", passwd = pdb_local, db=scheme)
        cur = db.cursor()
        cur.execute("SELECT * from " + scheme + ".WORKERS_LOG WHERE DATE_LOG = '" + str(date) + "';")
        dataUser = cur.fetchall()
        db.close()
    except Exception:
        print('CONSULTA BD: Fallo consulta workers_today en WORKERS_LOG.')
        print(traceback.format_exc()) 
    return dataUser
#-------------------------------------------------------------------------------#
#                METHODS FOR MACHINE_LOG                                        #
#-------------------------------------------------------------------------------#
def fun_reg_machine_log(data, scheme, pdb_local):
    try:
        db = mariadb.connect(host="localhost", user="NW_user", passwd = pdb_local, db=scheme)
        cur = db.cursor()
    
        sql = 'INSERT INTO ' + scheme + '.MACHINE_LOG(DATE_LOG, TIME_LOG, CPU0_LOAD, CPU1_LOAD, CPU2_LOAD, CPU3_LOAD, CPU_FREQ_MHZ, CPU_TEMP_C, RAM_USAGE, HDD_USAGE, V_BATT, I_BATT) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)'
        args = (
                    str(data[0]),  # DATE_LOG
                    str(data[1]),  # TIME_LOG
                    str(data[2]),  # CPU0_LOAD
                    str(data[3]),  # CPU1_LOAD
                    str(data[4]),  # CPU2_LOAD
                    str(data[5]),  # CPU3_LOAD
                    str(data[6]),  # CPU_FREQ_MHZ
                    str(data[7]),  # CPU_TEMP_C
                    str(data[8]),  # RAM_USAGE
                    str(data[9]),  # HDD_USAGE
                    str(data[10]),  # V_BATT
                    str(data[11]),  # I_BATT
                )
        cur.execute(sql, args)
        db.commit()
        db.close()
        return 0
    except Exception:
        print('GUARDAR BD: Fallo en tabla MACHINE_LOG.')
        print(traceback.format_exc())
        return -1

#-------------------------------------------------------------------------------#
#               AUXILIARY METHODS                                               #
#-------------------------------------------------------------------------------#

def fun_formatime(now):
    try:
        timeNow = ''
        hour = now.hour
        minute = now.minute
        second = now.second
        if int(hour) < 10:
            hour = '0' + str(hour)
        else:
            hour = str(hour)
        if int(minute) < 10:
            minute = '0' + str(minute)
        else:
            minute = str(minute)
        if int(second) < 10:
            second = '0' + str(second)
        else:
            second = str(second)
        timeNow = hour + ':' + minute + ':' + second
    except Exception: 
        print(traceback.format_exc()) 
    return timeNow

#EOF
