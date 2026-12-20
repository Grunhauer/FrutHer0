#!/usr/bin/python3
# *******************************************************************
# Program: FH0_v1.py
# Info: GUI + Arduneitor + Workflow + DB
# Author: Juan H. Mañas Méndez
# Email: grunhauer@hotmail.es
# Date: March 2025
# Version: v1
# *******************************************************************
#       GENERAL-PURPOSE LIBRARIES
# *******************************************************************
import sys  # For obtaining variables from the system
import os  # For getting the current path
from functools import partial
import time  # in order to establish a delay loops
import glob  # Access files from folder
import traceback
# Stop warnings lib
import warnings
# Library to manage InputDevice and Events
from evdev import InputDevice, list_devices, ecodes, categorize
import serial # Serial library to comm mcu
# Graphical Interface
from PyQt5.QtGui import *
from PyQt5.QtWidgets import *
from PyQt5.QtCore import *
from PyQt5 import QtCore
from PyQt5.QtCore import pyqtSlot
from PyQt5.uic import loadUi
# GUI upgrade
from GHMI.waitingspinner import QtWaitingSpinner
import pandas as pd
import numpy as np  # handle matrices (images)
import cv2  # Open CV
import RPi.GPIO as GPIO
# Juanrior Tools
import GreenLib.JuanriorTools_FH0_v1 as jrT  # Power Tools library for lm
# DB methods library
import GreenLib.FH0_DB_v1 as nwDB  # DataBase Method for lm
# Vision libraries
# import GreenLib.FH0_Pack_v1 as nwP  # Vision library for lm
from GreenLib.FH0_Pack_v1 import SeriComm, BarcodeR, Camera #, Caliber
warnings.filterwarnings("ignore")
warnings.simplefilter(action='ignore', category=FutureWarning)
warnings.simplefilter(action='ignore', category=UserWarning)
# ##################################################################
GUI = 'GHMI/FH0_v1.ui'
LOCAL_SETUP = 'LOCAL/setup.csv'
LOCAL_LANG_SP ='LOCAL/setup_SP.csv'
LOCAL_LANG_EN ='LOCAL/setup_EN.csv'
# *******************************************************************
#       CLASSES
# *******************************************************************
# MAIN thread (GUI)
class seemon(QDialog):
    def __init__(self):  # Initialization method of the class
        super(seemon, self).__init__()
        self.flag_exec = 0  # Global control execution
        try:
            loadUi(GUI, self)  # GUI
        except Exception:
            self.flag_exec = 11
            trace = traceback.format_exc()
            jrT.fun_logexception(trace)
            jrT.fun_popMessage('CRITICAL FAILURE', "ERROR - Unable to find GUI files", 3)
        if self.flag_exec == 0 :
            self.setup_csv = LOCAL_SETUP
            try:
                self.df = pd.read_csv(self.setup_csv)
                self.confg_list = []
                for value in self.df['#VAL_PARAM'].dropna():
                    self.confg_list.append(value)
                self.textp_list = []
                for value in self.df['#TEXT_PARAM'].dropna():
                    self.textp_list.append(value)
                self.cam_list = []
                for value in self.df['#CAM_PARAM'].dropna():
                    self.cam_list.append(value)
                self.printer_list = []
                for value in self.df['#PRINTER_PARAM'].dropna():
                    self.printer_list.append(value)
                self.mcu_list = []
                for value in self.df['#SERIAL_COM'].dropna():
                    self.mcu_list.append(value)
                self.field_list = []  # [Field_name, Orchard1, Orchard2, ...] from FIELDS table
                self.field_limits = (0, 0)  # MAX(SECTOR), MAX(RIDGE) from FIELDS table
            except Exception:
                self.flag_exec = 1
                trace = traceback.format_exc()
                jrT.fun_logexception(trace)
                jrT.fun_popMessage('CRITICAL FAILURE', "Unable to find 'setup.csv' file", 3)
        # -------------------------THREADS-----------------------------#
        # _____________________________________________________________#
        self.spinner_first_init = True  # Flag for start GUI + MCU
        self.spinner = QtWaitingSpinner(self)
        self.spinner_start()
        # _____________________________________________________________#
        self.ok_mcu = False  # Block Barcode reader until MCU Thread emit first
        self.mcu_flags = (0, 0, 0)  # INA260, BME280, HX711 sensor failures
        self.mcu_block_flag = 0  # Block MCU update vars until full read is done
        self.num_param_mcu = int(self.mcu_list[3])  # 20
        self.mcu_vars = []
        # Serial Comm Thread with Micro Controller Unit
        if os.path.exists(self.mcu_list[1]):
            self.mcu = SeriComm()
            self.mcu.sampling_sericomth = float(self.mcu_list[0])
            self.mcu.serial_dev = self.mcu_list[1]
            self.mcu.serial_baud = self.mcu_list[2]
            self.mcu.seri_paramth = [0] * self.num_param_mcu  
            self.mcu.seric_list.connect(self.capture_serial_param)
            self.mcu.start()
        else:
            self.flag_exec = 1
            jrT.fun_popMessage('CRITICAL FAILURE', "PLC not detected", 3)
        # ----------------------------------------------------------------------#
        if self.flag_exec == 0:
            # Select language for GUI (default SP -> self.langGUI)
            self.fruit_specie = []
            self.fruit_quality = []
            self.language = []
            self.role = []
            self.cal_mix = []
            self.cal_param = []  # Value of Parameters of Calibers
            self.pri_fields = []
            self.configCSVname = ''
            # ##################### SETUP LANGUAGE #######################
            self.flag_exec = self.fun_languageGUI(self.confg_list[0])
        if self.flag_exec == 0:
            # Windows GUI configuration variables
            self.showFullScreen()  # JH
            self.setGeometry(int(self.confg_list[1]), int(self.confg_list[2]),
                             int(self.confg_list[3]), int(self.confg_list[4]))
            #-----------------------------------------------------------------------#
            # --------------------------GLOBAL VARIABLES----------------------------#
            self.block_core_flag = 0  # Block Core Function with 1
            # WORKERS_ID(DNI, NAME, SURNAME, ENABLE, ROLE, LANGUAGE, PASSWORD, GANG, CONTRACTOR)
            self.workers_id = ['', '', '', '', '', '', '', '', '']
            self.STMA_id = None  # Supervisor Technician Manager Administrator PROFILE
            # WORKERS_LOG(#ID (AUTO), FIELD, ORCHARD, SECTOR, RIDGE, DATE_LOG,TIME_LOG, DNI,
            #             SPECIE, QUALITY, KGS, TAM, TRYS, BIN_ID, BIN_KGS, BIN_TAM, BIN_END,
            #             GPS_LAT, GPS_LON, TEMP,HUMIDITY, PRESSURE, ALTITUDE, PHOTO_URL, GOOD)
            self.workers_log = ['', '', '', '', '', '', '', '', '', 0.0, 0, 0, '', 0.0, 0, '',
                                0.0, 0.0, 0.0, 0.0, 0.0, 0.0, '', '']
            # MACHINE_LOG(#ID (AUTO),DATE_LOG,TIME_LOG, CPU0_LOAD,CPU1_LOAD,CPU2_LOAD,CPU3_LOAD,
            #             CPU_FREQ_MHZ, CPU_TEMP_C, RAM_USAGE, HDD_USAGE, V_BATT, I_BATT)
            self.machine_log = ['', '', 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
            self.model_frozzed = '/home/grunhauer/LIMONETOR/MODELS/LIMON_END_30K/frozen_inference_graph.pb'
            self.class_labels = '/home/grunhauer/LIMONETOR/MODELS/LIMON_END_30K/classes.pbtxt'
            # CAMMERA GLOBAL VARS
            self.image_OK = False
            self.img_raw = None
            self.img_undist = None
            self.img_rotated = None
            self.img_2proc = None
            self.img_proc = None

            self.pixel2mm = (int(self.cam_list[6]) / int(self.cam_list[7]))  # mm/pixel
            # DB GLOBAL VARS
            self.db_local = self.confg_list[5]  # DB_LOCAL name
            nwDB.fun_set_db_conn(self.confg_list[24], self.confg_list[25])  # DB host and user
            self.db_password = str(self.confg_list[26])  # DB_LOCAL password (setup.csv, row DBPass)
            # FIELDS table (FIELD_NAME, ORCHARD, SECTOR, RIDGE) replaces setup.csv #FIELD columns
            fields_db = nwDB.fun_get_fields(self.db_local, self.db_password)
            limits_db = nwDB.fun_get_fields_limits(self.db_local, self.db_password)
            if ((fields_db == -1) or (fields_db == []) or (limits_db == -1) or (limits_db == [])):
                self.flag_exec = 1
                jrT.fun_popMessage('CRITICAL FAILURE', "Unable to read 'FIELDS' table", 3)
            else:
                for field_name, orchard in fields_db:
                    # Field_list=[Name0, Orch1, Orch2],[Name1, Orch1]
                    if ((self.field_list == []) or (self.field_list[-1][0] != field_name)):
                        self.field_list.append([field_name])
                    self.field_list[-1].append(orchard)
                self.field_limits = (int(limits_db[0][0]), int(limits_db[0][1]))
            # BARCODE GLOBAL VARS
            self.barcodevent = self.confg_list[6]  # id Barcode Event
            self.barcode = ''
            # BIN/TRAY GLOBAL VARS
            self.bin_weight = 0.0
            self.bin_tamMedio = 0
            self.new_bin = True
            self.bin_time_start = ''
            self.bin_date_start = ''
            self.date_f = ''
            self.time_f = ''
            last_reg = nwDB.fun_get_last_reg_wl(self.db_local, self.db_password)  # CHECK RESUME
            if ((last_reg != []) and (last_reg != -1 )):
                if last_reg[0][16] == 'CONTINUE':  # 'CONTINUE' OR 'FINISHED'
                    self.bin_code = last_reg[0][13]
                    self.bin_weight = float(last_reg[0][14])
                    self.bin_tamMedio = int(last_reg[0][15])
                    self.new_bin = False
                    self.bin_time_start = last_reg[0][6]
                    self.bin_date_start = last_reg[0][5]
                    self.cubos = nwDB.fun_get_bin_cubos(self.bin_code, self.db_local,
                                                        self.db_password)
                else: # 'FINISHED'
                    self.cubos = 0
                    self.bin_code = ''
                    self.bin_weight = 0.0
                    self.bin_tamMedio = 0
                    self.new_bin = True
                    self.bin_time_start = ''
                    self.bin_date_start = ''
            self.bin_end = ''  # 'CONTINUE' OR 'FINISHED'
            self.tare_flag = 0
            self.wait_bv_stat = False
            self.tray_logicNC = int(self.confg_list[20])
            self.tray_weight = 0.0
            self.tray_tamMedio = 0
            self.bin_max_w = int(self.confg_list[11])  # Actual parameter
            self.bin_min_w = int(self.confg_list[10])  # Actual parameter

            self.bin_time = ''
            self.bin_date = ''
            
            self.bin_time_end = ''
            self.bin_date_end = ''
            self.bv_stat = 0  # BV Status 0 = closed, 1 = opened
            self.bv_stat_before = True  # BV Status before Flag to block fun_dropBV
            # PRINTER GLOBAL VARIABLES
            self.slice_bcode = int(self.printer_list[12])
            # Cola CUPS (indice 13, opcional): si falta, se usa la predeterminada
            self.pri_queue = ''
            if len(self.printer_list) > 13:
                self.pri_queue = str(self.printer_list[13]).strip()
            self.pri_code = ''  # [0:slice_bcode] sha256 code
            self.pri_datas = []
            self.pri_img_W = int(self.printer_list[0])  # Ticket Width
            self.pri_img_H = int(self.printer_list[1])  # Ticket Height
            self.pri_margin_W = int(self.printer_list[2])
            self.pri_gap_col_W = int(self.printer_list[3])
            self.pri_gap_H = int(self.printer_list[4])
            self.pri_fontype = self.printer_list[5]
            self.pri_fntsize = int(self.printer_list[6])
            self.pri_headf = self.printer_list[7]
            self.pri_footf = self.printer_list[8]
            self.pri_outputf = self.printer_list[9]
            self.pri_folder = self.printer_list[10]
            self.pri_num_tickets = int(self.printer_list[11])
            self.pri_tickets = []  # All file tickets.png
            self.pri_index = -1 # Max index of sboxPrintIndex
            self.pri_current_ticket = ''
            self.flaGUI_error = 0
            if ((last_reg != []) and (last_reg != -1 )):
                if last_reg[0][16] == 'CONTINUE':  # 'CONTINUE' OR 'FINISHED
                    # sha256/16 Code bin = date_start + time_start + doc_id(Uncoded)
                    # code = self.bin_date_start + self.bin_time_start + self.workers_id[0]
                    # self.bin_code = jrT.fun_codify_sha256(code)
                    self.pri_code = self.bin_code[0:self.slice_bcode]  # First X values
                    jrT.fun_code128_barcode(self.pri_code, self.pri_footf)
            # -----------------------GPIO rele channels-----------------------------#
            # mode = GPIO.getmode()
            GPIO.setmode(GPIO.BCM)
            self.rly_stat = [[20, False, self.button_ch01], [19, False, self.button_ch02],
                             [26, False, self.button_ch03], [21, False, self.button_ch04]]
            GPIO.cleanup()  # INVERSE LOGIC => TRUE = OFF // FALSE = ON
            GPIO.setup(self.rly_stat[0][0], GPIO.OUT, initial=GPIO.HIGH)
            GPIO.setup(self.rly_stat[1][0], GPIO.OUT, initial=GPIO.HIGH)
            GPIO.setup(self.rly_stat[2][0], GPIO.OUT, initial=GPIO.HIGH)
            GPIO.setup(self.rly_stat[3][0], GPIO.OUT, initial=GPIO.HIGH)
            #-----------------------------------------------------------------------#
        if self.flag_exec == 0:
            # ---------------------------INIT GUI-----------------------------------#
            self.setWindowTitle(self.textp_list[0])  # NAMING WINDOWS TITLE
            # We hide the tabs until the user is OK (id and password)
            self.fun_showhide_tabs([6, 5, 4, 3, 2, 1, 0], 0, 0, [])
            # We only show these tabs
            tabs = [self.Vision, self.Access, self.Info]
            name = [self.langGUI['#TAB_NAME'][0], self.langGUI['#TAB_NAME'][1],
                    self.langGUI['#TAB_NAME'][6]]
            self.fun_showhide_tabs(tabs, 1, 0, name)
            # Set the date and time
            self.syncro = 0  # Just ONE CPU LOAD TEST
            self.rtc_date = QDate()  # YYYY,MM,dd
            self.rtc_time = QTime()  # HH,mm,ss
            self.rtc_datetime = QDateTime()
            # -----------------------INIT TABS FIELDS ------------------------------#
            # VISION TAB 0
            self.fun_nook(False)  # NO - RED Square Led NO-OK
            self.box_cur_peso.setText(str(self.tray_weight))  #  Update tray weight
            self.cur_pos.setText('')  # Empty position
            #self.box_Vis_His.hide()  # Hide Histogram box display
            #self.b_Vis_His.hide()  # Hide button toggle Vis/His
            # LOGIN TAB 1
            self.buttonShutdown.setIcon(QIcon(self.textp_list[11]))
            self.buttonShutdown.hide()
            # SCALE TAB 2
            # Init to first field:= [Field,index_Fi], [Orchad,index_Or], Sector, Ridge
            self.act_fosr = [[self.field_list[0][0], 0], [self.field_list[0][1], 1], 1, 1]
            self.sboxMinKg.setValue(self.bin_min_w)
            self.sboxMaxKg.setValue(self.bin_max_w)
            self.sboxField.setMaximum(len(self.field_list)-1) # Max Field index value
            self.sboxField.setMinimum(0) # Min Field index value
            self.sboxField.setValue(0)  # Set to First Field from FIELDS table
            self.sboxOrchard.setMaximum(len(self.field_list[0])-1) # Max Orchard index value
            self.sboxOrchard.setMinimum(1) # Min Orchard index value
            self.sboxOrchard.setValue(1)  # Field_list=[Name0, Orch1, Orch2],[Name1, Orch1]
            self.fun_updateFOtext() # Init Campo & Huerto text fields
            self.sboxSector.setMaximum(self.field_limits[0])  # Max value Sector (FIELDS)
            self.sboxRidge.setMaximum(self.field_limits[1])  # Max value Ridge (FIELDS)
            self.b_apLBinParam.hide()  # Hide button until some value need it
            self.b_apLDateTime.hide()  # Hide button until Date/Time change
            self.box_cur_peso2.setText(str(self.tray_weight))  #  Update tray weight
            # self.boxKilosAcumulados.setText(str(self.bin_weight))
            self.tamMedio.setText(str(self.bin_tamMedio))
            # CALIBERS TAB 3
            self.b_aplCalCat.hide()
            self.frame_calparam.hide()
            self.bcal_fabric.hide()
            self.bcal_apply.hide()
            # SETUP TAB 4
            self.sb_crop_sup.setValue(int(self.cam_list[8]))
            self.sb_crop_inf.setValue(int(self.cam_list[9]))
            self.sb_crop_izq.setValue(int(self.cam_list[10]))
            self.sb_crop_der.setValue(int(self.cam_list[11]))
            self.b_crop_fabr.hide()  # Hide Backup button
            self.b_crop_apply.hide()  # Hide Apply crop button
            self.sb_z.setValue(int(self.cam_list[3]))
            self.sb_distfocx.setValue(float(self.cam_list[4]))
            self.sb_distfocy.setValue(float(self.cam_list[5]))
            self.sb_idcam.setValue(int(self.cam_list[0]))
            self.sb_wide.setValue(int(self.cam_list[1]))
            self.sb_heigh.setValue(int(self.cam_list[2]))
            self.sb_expos.setValue(float(self.cam_list[12]))
            #if self.cam_list[13] == 'ON':
            #    self.sb_focusAM.setChecked(True)
            #elif self.cam_list[13] == 'OFF':
            #    self.sb_focusAM.setChecked(False)
            #self.fun_focus_AM()  # UPDATE CHECKBOX FROM GUI
            self.b_cam_fabr.hide()
            self.b_cam_apply.hide()
            self.bc_calibrar_fabr.hide()
            self.bc_calibrar.hide()
            self.fun_set_relays(self.rly_stat)  # Update relays buttons
            self.fun_b_set_onoff(self.b_induct, False)
            self.fun_b_set_onoff(self.bc_tare_tray_2, False)

            self.tabSetup.setCurrentIndex(0)  # Select first Config Tab - System
            # USERS TAB 5
            self.frame_guInfo.hide()
            self.frame_guKeyboard.hide()
            self.b_gukeyboard.setIcon(QIcon(self.textp_list[12]))
            
            # -----------------------BUTTONS METHODS--------------------------------#
            # VISION TAB 0
            # self.b_Vis_His.clicked.connect(self.fun_toggleVis_His)
            # ACCESS TAB 1 - Check the user (id, password & enabled)
            self.buttonLogin.clicked.connect(self.fun_checkUser)
            self.buttonReset.clicked.connect(self.fun_logout)  # Logout and clean fields
            self.buttonShutdown.clicked.connect(self.closeProgram)
            # SCALE TAB 2
            self.sboxField.valueChanged.connect(self.fun_updateField)
            self.sboxOrchard.valueChanged.connect(self.fun_updateFOtext)
            self.b_apLBinParam.clicked.connect(self.f_aplBinParam)
            self.b_apLDateTime.clicked.connect(self.fun_changeDateTime)
            self.b_endbin.clicked.connect(self.fun_end_ticket_bin)
            self.sboxPrintIndex.valueChanged.connect(self.fun_search_ticket_bin)
            self.b_tare_tray_1.clicked.connect(partial(self.fun_tare, self.b_tare_tray_1))
            self.b_Print_TicketsBin.clicked.connect(self.fun_print_ticket)
            # CALIBERS TAB 3- Apply new caliber and/or quality
            self.b_aplCalCat.clicked.connect(self.fun_apl_calcat)
            self.bcal_apply.clicked.connect(self.fun_apl_param_calcat)
            self.cal_combmix.currentIndexChanged.connect(self.fun_updateCombParam)
            # SETUP TAB 4
            self.b_capture.clicked.connect(self.fun_take_photo)
            self.b_crop_apply.clicked.connect(self.fun_apply_crop)
            self.b_cam_apply.clicked.connect(self.fun_cam_apply)
            self.bc_tare_tray_2.clicked.connect(partial(self.fun_tare, self.bc_tare_tray_2))
            self.bc_calibrar.clicked.connect(self.fun_calibrar)
            self.button_ch01.clicked.connect(partial(self.fun_toggle_relay, 0))
            self.button_ch02.clicked.connect(partial(self.fun_toggle_relay, 1))
            self.button_ch03.clicked.connect(partial(self.fun_toggle_relay, 2))
            self.button_ch04.clicked.connect(partial(self.fun_toggle_relay, 3))
            # USERS TAB 5
            self.b_gukeyboard.clicked.connect(self.fun_keyboard)
            self.b_guBuscar.clicked.connect(self.fun_buscar_worker)
            self.b_guBorrar.clicked.connect(self.fun_clean_fields)
            self.user_onoff.clicked.connect(self.fun_onoff_worker)
            self.b_guPrint.clicked.connect(self.fun_print_dni)
            self.b_guSave.clicked.connect(self.fun_sav_worker)
            self.kb_00.clicked.connect(partial(self.fun_keypushed, self.kb_00))
            self.kb_01.clicked.connect(partial(self.fun_keypushed, self.kb_01))
            self.kb_02.clicked.connect(partial(self.fun_keypushed, self.kb_02))
            self.kb_03.clicked.connect(partial(self.fun_keypushed, self.kb_03))
            self.kb_04.clicked.connect(partial(self.fun_keypushed, self.kb_04))
            self.kb_05.clicked.connect(partial(self.fun_keypushed, self.kb_05))
            self.kb_06.clicked.connect(partial(self.fun_keypushed, self.kb_06))
            self.kb_07.clicked.connect(partial(self.fun_keypushed, self.kb_07))
            self.kb_08.clicked.connect(partial(self.fun_keypushed, self.kb_08))
            self.kb_09.clicked.connect(partial(self.fun_keypushed, self.kb_09))
            self.kb_010.clicked.connect(partial(self.fun_keypushed, self.kb_010))
            self.kb_10.clicked.connect(partial(self.fun_keypushed, self.kb_10))
            self.kb_11.clicked.connect(partial(self.fun_keypushed, self.kb_11))
            self.kb_12.clicked.connect(partial(self.fun_keypushed, self.kb_12))
            self.kb_13.clicked.connect(partial(self.fun_keypushed, self.kb_13))
            self.kb_14.clicked.connect(partial(self.fun_keypushed, self.kb_14))
            self.kb_15.clicked.connect(partial(self.fun_keypushed, self.kb_15))
            self.kb_16.clicked.connect(partial(self.fun_keypushed, self.kb_16))
            self.kb_17.clicked.connect(partial(self.fun_keypushed, self.kb_17))
            self.kb_18.clicked.connect(partial(self.fun_keypushed, self.kb_18))
            self.kb_19.clicked.connect(partial(self.fun_keypushed, self.kb_19))
            self.kb_20.clicked.connect(partial(self.fun_keypushed, self.kb_20))
            self.kb_21.clicked.connect(partial(self.fun_keypushed, self.kb_21))
            self.kb_22.clicked.connect(partial(self.fun_keypushed, self.kb_22))
            self.kb_23.clicked.connect(partial(self.fun_keypushed, self.kb_23))
            self.kb_24.clicked.connect(partial(self.fun_keypushed, self.kb_24))
            self.kb_25.clicked.connect(partial(self.fun_keypushed, self.kb_25))
            self.kb_26.clicked.connect(partial(self.fun_keypushed, self.kb_26))
            self.kb_27.clicked.connect(partial(self.fun_keypushed, self.kb_27))
            self.kb_28.clicked.connect(partial(self.fun_keypushed, self.kb_28))
            self.kb_29.clicked.connect(partial(self.fun_keypushed, self.kb_29))
            self.kb_210.clicked.connect(partial(self.fun_keypushed, self.kb_210))
            self.kb_30.clicked.connect(partial(self.fun_keypushed, self.kb_30))
            self.kb_31.clicked.connect(partial(self.fun_keypushed, self.kb_31))
            self.kb_32.clicked.connect(partial(self.fun_keypushed, self.kb_32))
            self.kb_33.clicked.connect(partial(self.fun_keypushed, self.kb_33))
            self.kb_34.clicked.connect(partial(self.fun_keypushed, self.kb_34))
            self.kb_35.clicked.connect(partial(self.fun_keypushed, self.kb_35))
            self.kb_36.clicked.connect(partial(self.fun_keypushed, self.kb_36))
            self.kb_37.clicked.connect(partial(self.fun_keypushed, self.kb_37))
            self.kb_38.clicked.connect(partial(self.fun_keypushed, self.kb_38))
            self.kb_39.clicked.connect(partial(self.fun_keypushed, self.kb_39))
            self.kb_40.clicked.connect(partial(self.fun_keypushed, self.kb_40))
            # Show Greenfang icon in information tab
            jrT.fun_showImageQt(self.textp_list[2], self.box_icon1)
            jrT.fun_showImageQt(self.textp_list[1], self.box_icon2)

            # -----------------------------THREAD-----------------------------------#
            # Barcode Reader Thread
            self.flag_exec = 1
            devices = [InputDevice(fn) for fn in list_devices()]
            for device in devices:
                if device.name == self.barcodevent:
                    self.barcoder = BarcodeR()
                    self.barcoder.id_barcoderth = self.barcodevent
                    self.barcoder.bar_list.connect(self.capture_barcode)
                    self.barcoder.start()
                    self.flag_exec=0
            if self.flag_exec==1:
                jrT.fun_popMessage('CRITICAL FAILURE', "ERROR - BARCODE SCAN not detected", 3)
            # ----------------------------------------------------------------------#
        if self.flag_exec == 1:  # Other Errors
            self.fun_showhide_tabs([6, 5, 4, 3, 2, 1, 0], 0, 0, [])
        if self.flag_exec == 11:  # No GUI
            pass

    # --------------------------------------------------------------------------#
    # ------------------------------LANGUAGE METHOD-----------------------------#
    def fun_languageGUI(self, language):
        try:
            if language == 'SP': # SPANISH
                self.configCSVname = LOCAL_LANG_SP
            elif language == 'EN': # ENGLISH
                configCSVname = LOCAL_LANG_EN
            else:  # SPANISH DEFAULT
                self.configCSVname = LOCAL_LANG_SP
            self.langGUI = pd.read_csv(self.configCSVname)
            # ------------------------NAMING THE TABS ------------------------------#
            self.mainTab.addTab(self.Vision, self.langGUI['#TAB_NAME'][0])  # 0
            self.mainTab.addTab(self.Access, self.langGUI['#TAB_NAME'][1])  # 1
            self.mainTab.addTab(self.Scale, self.langGUI['#TAB_NAME'][2])  # 2
            self.mainTab.addTab(self.Calibers, self.langGUI['#TAB_NAME'][3])  # 3
            self.mainTab.addTab(self.Setup, self.langGUI['#TAB_NAME'][4])  # 4
            self.mainTab.addTab(self.Users, self.langGUI['#TAB_NAME'][5])  # 5
            self.mainTab.addTab(self.Info, self.langGUI['#TAB_NAME'][6])  # 6
            # --------------------------VISION TAB 0--------------------------------#
            self.lv_software.setText(self.langGUI['#VISION'][0])  # LABELS
            self.lv_vision.setText(self.langGUI['#VISION'][1])  #
            self.lv_peso.setText(self.langGUI['#VISION'][2])  #
            self.lv_calib_actual.setText(self.langGUI['#VISION'][3])  #
            self.lv_cat_actual.setText(self.langGUI['#VISION'][4])  #       
            self.lv_pos.setText(self.langGUI['#VISION'][7])  #
            self.lv_stat_bdv.setText(self.langGUI['#VISION'][8])  #
            # self.b_Vis_His.setText(self.langGUI['#VISION'][9])  #
            # --------------------------ACCESS TAB 1--------------------------------#
            self.la_software.setText(self.langGUI['#ACCESS'][0])  # LABELS
            self.la_usuario.setText(self.langGUI['#ACCESS'][1])  #
            self.textUsuario.setText(self.langGUI['#ACCESS'][2])  #
            self.la_contrasena.setText(self.langGUI['#ACCESS'][3])  #
            self.buttonLogin.setText(self.langGUI['#ACCESS'][4])  # BUTTONS
            self.buttonReset.setText(self.langGUI['#ACCESS'][5])  #
            self.buttonShutdown.setText(self.langGUI['#ACCESS'][7])  #
            # -----------------------SCALE/BIN TAB 2--------------------------------#
            self.lb_software.setText(self.langGUI['#BIN'][0])  # LABELS
            self.lb_param_bin.setText(self.langGUI['#BIN'][1])  #
            self.lb_binactual.setText(self.langGUI['#BIN'][2])  #
            self.lb_buscar_ticket.setText(self.langGUI['#BIN'][3])  #
            self.lb_kgs_bin_max.setText(self.langGUI['#BIN'][4])  #
            self.lb_kgs_bin_min.setText(self.langGUI['#BIN'][5])  #
            self.lb_field.setText(self.langGUI['#BIN'][6])  #
            self.lb_orchard.setText(self.langGUI['#BIN'][7])  #
            self.lb_sector.setText(self.langGUI['#BIN'][8])  #
            self.lb_ridge.setText(self.langGUI['#BIN'][9])  #
            self.lb_kilos.setText(self.langGUI['#BIN'][11])  #
            self.lb_kilos_bv.setText(self.langGUI['#BIN'][11])  #
            self.lb_tam.setText(self.langGUI['#BIN'][12])  #
            self.b_apLBinParam.setText(self.langGUI['#BIN'][10])  # BUTTONS
            self.b_endbin.setText(self.langGUI['#BIN'][13])  #
            self.b_Print_TicketsBin.setText(self.langGUI['#BIN'][14])  #
            self.b_apLDateTime.setText(self.langGUI['#BIN'][15])  #
            self.b_tare_tray_1.setText(self.langGUI['#BIN'][16])  #
            self.pri_fields = []  # TICKETS FIELDS
            for value in self.langGUI['#TICKET_FIELDS'].dropna():
                self.pri_fields.append(value)
            # ------------------------CALIBERS TAB 3--------------------------------#
            self.lcal_software.setText(self.langGUI['#CALIBERS'][0])  #
            self.lcal_calibre.setText(self.langGUI['#CALIBERS'][1])  #
            self.lcal_categoria.setText(self.langGUI['#CALIBERS'][2])  #

            self.fruit_specie = []  # COMBOBOX SPECIE
            self.vision_combcalib.clear()
            for value in self.langGUI['#FRUIT_SPECIE'].dropna():
                self.fruit_specie.append(value)
            for specie in self.fruit_specie:
                self.vision_combcalib.addItem(QIcon(self.textp_list[7]), specie)  # (icon, text)
            self.fruit_quality = []  # COMBOBOX QUALITY
            self.vision_combcat.clear()
            for value in self.langGUI['#FRUIT_QUALITY'].dropna():
                self.fruit_quality.append(value)
            for quality in self.fruit_quality:
                self.vision_combcat.addItem(quality)  # (icon, text)
            self.b_aplCalCat.setText(self.langGUI['#CALIBERS'][3]) # BUTTON APPLY CALIB AND CAT
            self.lcal_ajuste.setText(self.langGUI['#CALIBERS'][4])
            self.cur_caliber.setText(self.vision_combcalib.currentText())  # VISION TAB 0
            self.cur_cat.setText(self.vision_combcat.currentText())  # VISION TAB 0
            self.cal_mix = []  # COMBOBOX MIX ALLSTARS
            for specie in self.fruit_specie:
                for quality in self.fruit_quality:
                    mix = specie + ' ' + quality
                    self.cal_mix.append(mix)
                    self.cal_combmix.addItem(QIcon(self.textp_list[7]), mix)  # (icon, text)
                    aux = []
                    aux.append(self.langGUI[mix][0])
                    aux.append(self.langGUI[mix][1])
                    aux.append(self.langGUI[mix][2])
                    aux.append(self.langGUI[mix][3])
                    aux.append(self.langGUI[mix][4])
                    aux.append(self.langGUI[mix][5])
                    aux.append(self.langGUI[mix][6])
                    aux.append(self.langGUI[mix][7])
                    aux.append(self.langGUI[mix][8])
                    aux.append(self.langGUI[mix][9])
                    self.cal_param.append(aux)

            self.fun_updateCombParam()  # Update parameters value
            self.lcal_Param_min.setText(self.langGUI['#CALIBERS'][5])
            self.lcal_Param_max.setText(self.langGUI['#CALIBERS'][6])
            self.bcal_apply.setText(self.langGUI['#CALIBERS'][7])  # BUTTONS
            self.bcal_fabric.setText(self.langGUI['#CALIBERS'][8])  #
            self.lcal_Param1.setText(self.langGUI['#CALIBERS'][9])
            self.lcal_Param2.setText(self.langGUI['#CALIBERS'][10])
            self.lcal_Param3.setText(self.langGUI['#CALIBERS'][11])
            self.lcal_Param4.setText(self.langGUI['#CALIBERS'][12])
            self.lcal_Param5.setText(self.langGUI['#CALIBERS'][13])
            # ---------------------------SETUP TAB 4--------------------------------#
            self.lc_software.setText(self.langGUI['#SETUP'][0])  # LABELS AND TEXT 0 SYSTEM
            self.tabSetup.addTab(self.setab_1, self.langGUI['#SETUP'][1])
            self.tabSetup.addTab(self.setab_2, self.langGUI['#SETUP'][2])
            self.tabSetup.addTab(self.setab_3, self.langGUI['#SETUP'][3])
            self.tabSetup.addTab(self.setab_4, self.langGUI['#SETUP'][4])
            self.tabSetup.addTab(self.setab_5, self.langGUI['#SETUP'][5])
            self.lcon_core_load.setText(self.langGUI['#SETUP'][6])
            self.lcon_cpu_freq.setText(self.langGUI['#SETUP'][7])
            self.lcon_cpu_freq_min.setText(self.langGUI['#SETUP'][8])
            self.lcon_cpu_freq_max.setText(self.langGUI['#SETUP'][9])
            self.lcon_cpu_temp.setText(self.langGUI['#SETUP'][10])
            self.lcon_ram.setText(self.langGUI['#SETUP'][11])
            self.lcon_tram.setText(self.langGUI['#SETUP'][12])
            self.lcon_fram.setText(self.langGUI['#SETUP'][13])
            self.lcon_mem_ssd.setText(self.langGUI['#SETUP'][14])
            self.lcon_tmem_ssd.setText(self.langGUI['#SETUP'][15])
            self.lcon_fmem_ssd.setText(self.langGUI['#SETUP'][16])
            self.lcon_gps_lat.setText(self.langGUI['#SETUP'][17])
            self.lcon_gps_lon.setText(self.langGUI['#SETUP'][18])
            self.lcon_ext_temp.setText(self.langGUI['#SETUP'][19])
            self.lcon_ext_hum.setText(self.langGUI['#SETUP'][20])
            self.lcon_ext_pressure.setText(self.langGUI['#SETUP'][21])
            self.lcon_ext_altitud.setText(self.langGUI['#SETUP'][22])
            self.lcon_batt.setText(self.langGUI['#SETUP'][23])
            self.lcon_amper.setText(self.langGUI['#SETUP'][24])
            self.lcon_voltag.setText(self.langGUI['#SETUP'][25])
            self.lcon_superior.setText(self.langGUI['#SETUP'][26])  # LABELS AND TEXT 1 IMAGE
            self.lcon_inferior.setText(self.langGUI['#SETUP'][27])
            self.lcon_izquierdo.setText(self.langGUI['#SETUP'][28])
            self.lcon_derecho.setText(self.langGUI['#SETUP'][29])
            self.b_capture.setText(self.langGUI['#SETUP'][30])
            self.b_crop_fabr.setText(self.langGUI['#SETUP'][31])
            self.b_crop_apply.setText(self.langGUI['#SETUP'][32])
            self.lcon_z.setText(self.langGUI['#SETUP'][33])  # LABELS AND TEXT 2 SETUP CAMERA
            self.lcon_distfocx.setText(self.langGUI['#SETUP'][34])
            self.lcon_distfocy.setText(self.langGUI['#SETUP'][35])
            self.lcon_idcam.setText(self.langGUI['#SETUP'][36])
            self.lcon_wide.setText(self.langGUI['#SETUP'][37])
            self.lcon_heigh.setText(self.langGUI['#SETUP'][38])
            self.b_cam_fabr.setText(self.langGUI['#SETUP'][39])
            self.b_cam_apply.setText(self.langGUI['#SETUP'][40])
            self.lcon_expos.setText(self.langGUI['#SETUP'][66])
            # self.lcon_focusAM.setText(self.langGUI['#SETUP'][67])
            # self.fun_focus_AM()  # SET AUTO/MANUAL (Checked from GUI)
            self.lcon_pesos.setText(self.langGUI['#SETUP'][41]) # LABELS AND TEXT 3 SETUP CALIB
            self.lcon_L1.setText(self.langGUI['#SETUP'][42])
            self.lcon_R1.setText(self.langGUI['#SETUP'][43])
            self.lcon_L2.setText(self.langGUI['#SETUP'][44])
            self.lcon_R2.setText(self.langGUI['#SETUP'][45])
            self.lcon_tarar.setText(self.langGUI['#SETUP'][46])
            self.bc_tare_tray_2.setText(self.langGUI['#SETUP'][47])
            self.lcon_calibrar.setText(self.langGUI['#SETUP'][49])
            self.lcon_calL1.setText(self.langGUI['#SETUP'][50])
            self.lcon_calR1.setText(self.langGUI['#SETUP'][51])
            self.lcon_calL2.setText(self.langGUI['#SETUP'][52])
            self.lcon_calR2.setText(self.langGUI['#SETUP'][53])
            self.bc_calibrar_fabr.setText(self.langGUI['#SETUP'][54])
            self.bc_calibrar.setText(self.langGUI['#SETUP'][55])
            self.lcon_out.setText(self.langGUI['#SETUP'][56])  # LABELS AND TEXT 4 INPUT/OUTPUT
            self.lcon_in.setText(self.langGUI['#SETUP'][57])
            self.lcon_ch01.setText(self.langGUI['#SETUP'][58])
            self.lcon_ch02.setText(self.langGUI['#SETUP'][59])
            self.lcon_ch03.setText(self.langGUI['#SETUP'][60])
            self.lcon_ch04.setText(self.langGUI['#SETUP'][61])
            self.lcon_induct.setText(self.langGUI['#SETUP'][62])
            self.lcon_codbarras.setText(self.langGUI['#SETUP'][63])
            # ---------------------------USERS TAB 5--------------------------------#
            self.lgu_software.setText(self.langGUI['#USERS'][0])  # LABELS AND TEXT
            self.lgu_dni.setText(self.langGUI['#USERS'][1])
            self.textdni.setText(self.langGUI['#USERS'][2])
            self.lgu_dni_2.setText(self.langGUI['#USERS'][1])
            self.textdni_2.setText(self.langGUI['#USERS'][2])
            self.lgu_nombre.setText(self.langGUI['#USERS'][3])
            self.textName.setText(self.langGUI['#USERS'][4])
            self.lgu_apellidos.setText(self.langGUI['#USERS'][5])
            self.textSurname.setText(self.langGUI['#USERS'][6])
            self.lgu_idioma.setText(self.langGUI['#USERS'][7])
            self.lgu_role.setText(self.langGUI['#USERS'][8])
            self.lgu_gang.setText(self.langGUI['#USERS'][11])
            self.textGang.setText(self.langGUI['#USERS'][12])
            self.lgu_contractor.setText(self.langGUI['#USERS'][13])
            self.textContractor.setText(self.langGUI['#USERS'][14])
            self.lgu_contrasena.setText(self.langGUI['#USERS'][15])
            self.textPassword.setText('')
            self.lgu_contrasena_2.setText(self.langGUI['#USERS'][16])
            self.textPassword_2.setText('')
            self.b_guBuscar.setText(self.langGUI['#USERS'][17])  # BUTTONS
            self.b_guBorrar.setText(self.langGUI['#USERS'][18])
            self.b_guPrint.setText(self.langGUI['#USERS'][19])
            self.fun_onoff_worker()  # SET WORKER ON (Checked from GUI)
            self.b_guSave.setText(self.langGUI['#USERS'][20])
            self.language = []  # COMBOBOX LANGUAJE
            self.gestion_comblang.clear()
            for value in self.langGUI['#LANGUAGE'].dropna():
                self.language.append(value)
            for language in self.language:
                self.gestion_comblang.addItem(language)  # (icon, text)
            self.role = []  # COMBOBOX ROLE
            self.gestion_combrol.clear()
            for value in self.langGUI['#ROLE'].dropna():
                self.role.append(value)
            for rol in self.role:
                self.gestion_combrol.addItem(rol)  # (icon, text)
            # ----------------------------INFO TAB 6--------------------------------#
            self.li_01.setText(self.langGUI['#INFO'][0])  # LABELS
            self.li_02.setText(self.langGUI['#INFO'][1])
            self.li_03.setText(self.langGUI['#INFO'][2])
            self.li_04.setText(self.langGUI['#INFO'][3])
            self.li_05.setText(self.langGUI['#INFO'][4])
            self.li_06.setText(self.langGUI['#INFO'][5])
            self.li_07.setText(self.langGUI['#INFO'][6])
            self.li_08.setText(self.langGUI['#INFO'][7])
            # ---------------------------- SANTACRUZ --------------------------------#
            # self.cod_defect = []
            # for value in self.langGUI['#COD_DEFECT'].dropna():
            #    self.cod_defect.append(value)
            # self.defect = []
            # for value in self.langGUI['#DEFECT'].dropna():
            #     self.defect.append(value)
            
            return 0
        except Exception:
            self.flag_exec = 1
            trace = traceback.format_exc()
            jrT.fun_logexception(trace)
            jrT.fun_popMessage('CRITICAL FAILURE', "ERROR - Unable to set up language", 3)
            return 1

    # --------------------------------------------------------------------------#
    # -------------------------BUTTONS METHODS----------------------------------#
    # ===============             VISION TAB 0
    def fun_nook(self, its_ok):  # Command status display OK NO
        if its_ok == True:
            self.lv_nok.setText(self.langGUI['#VISION'][6])  # OK
            jrT.fun_showImageQt(self.textp_list[3], self.lv_box_colorokno)  # GREEN
        else:
            self.lv_nok.setText(self.langGUI['#VISION'][5])  # NO
            jrT.fun_showImageQt(self.textp_list[4], self.lv_box_colorokno)  # RED

    # ===============             ACCESS TAB 1
    def fun_checkUser(self):  # Function to loggin as a valid worker
        self.STMA_id = None
        dni, password = jrT.fun_codifyUser(self.textUsuario.text(), self.textContrasena.text())
        self.STMA_id = nwDB.fun_check_worker(dni, password, self.db_local, self.db_password)
        if self.STMA_id == -1:  # DB read failure
            jrT.fun_popMessage('CRITICAL FAILURE', "ERROR - Unable to read the database", 3)
        elif self.STMA_id != []:
            rol = str(self.STMA_id[0][4])
            if rol == (self.role[1][0]):  # Supervisor 2th
                self.fun_showhide_tabs([6, 5, 4, 3, 2, 1, 0], 0, 0, [])  # We hide the tabs
                # We only show these tabs
                tabs = [self.Vision, self.Access, self.Scale, self.Calibers, self.Info]
                name = [self.langGUI['#TAB_NAME'][0], self.langGUI['#TAB_NAME'][1],
                self.langGUI['#TAB_NAME'][2], self.langGUI['#TAB_NAME'][3],
                        self.langGUI['#TAB_NAME'][6]]
                self.fun_showhide_tabs(tabs, 1, 3, name)  # Activate the Caliber tab 3
                self.buttonReset.setText(self.langGUI['#ACCESS'][6])  # Change buttonReset text
                self.buttonShutdown.show()  # Enable Close Program
            elif rol == (self.role[2][0]):  # Technician 3th
                self.fun_showhide_tabs([6, 5, 4, 3, 2, 1, 0], 0, 0, [])  # We hide the tabs
                # We only show these tabs
                tabs = [self.Vision, self.Access, self.Scale, self.Calibers, self.Setup, self.Info]
                name = [self.langGUI['#TAB_NAME'][0], self.langGUI['#TAB_NAME'][1],
                self.langGUI['#TAB_NAME'][2], self.langGUI['#TAB_NAME'][3],
                        self.langGUI['#TAB_NAME'][4], self.langGUI['#TAB_NAME'][6]]
                self.fun_showhide_tabs(tabs, 1, 4, name) # Activate the Setup tab 4
                self.buttonReset.setText(self.langGUI['#ACCESS'][6])  # Change buttonReset text
                self.buttonShutdown.show()  # Enable Close Program
            elif rol == (self.role[3][0]):  # Manager 4th
                self.fun_showhide_tabs([6, 5, 4, 3, 2, 1, 0], 0, 0, [])  # We hide the tabs
                # We only show these tabs
                tabs = [self.Vision, self.Access, self.Scale, self.Calibers, self.Users, self.Info]
                name = [self.langGUI['#TAB_NAME'][0], self.langGUI['#TAB_NAME'][1],
                self.langGUI['#TAB_NAME'][2], self.langGUI['#TAB_NAME'][3],
                        self.langGUI['#TAB_NAME'][5], self.langGUI['#TAB_NAME'][6]]
                self.fun_showhide_tabs(tabs, 1, 5, name) # Activate the Users tab
                self.buttonReset.setText(self.langGUI['#ACCESS'][6])  # Change buttonReset text
                self.buttonShutdown.show()  # Enable Close Program
            elif rol == (self.role[4][0]):  # Administrator 5th
                self.fun_showhide_tabs([6, 5, 4, 3, 2, 1, 0], 0, 0, [])  # We hide the tabs
                # We only show these tabs
                tabs = [self.Vision, self.Access, self.Scale, self.Calibers, self.Setup,
                        self.Users, self.Info]
                name = [self.langGUI['#TAB_NAME'][0], self.langGUI['#TAB_NAME'][1],
                self.langGUI['#TAB_NAME'][2], self.langGUI['#TAB_NAME'][3],
                        self.langGUI['#TAB_NAME'][4], self.langGUI['#TAB_NAME'][5],
                        self.langGUI['#TAB_NAME'][6]]
                self.fun_showhide_tabs(tabs, 1, 4, name)
                  # Activate the Setup tab
                self.buttonReset.setText(self.langGUI['#ACCESS'][6])  # Change buttonReset text
                self.buttonShutdown.show()  # Enable Close Program
            else:
                jrT.fun_popMessage(self.langGUI['#QMESSAGE'][2], self.langGUI['#QMESSAGE'][8], 3)
        else:
            jrT.fun_popMessage(self.langGUI['#QMESSAGE'][2], self.langGUI['#QMESSAGE'][3], 2)

    def fun_logout(self):  # Function to logout an active user
        if self.buttonReset.text() == self.langGUI['#ACCESS'][6]:
            # We hide the tabs until the user is OK (id and password)
            self.fun_showhide_tabs([6, 5, 4, 3, 2, 1, 0], 0, 0, [])
            # We only show these tabs
            tabs = [self.Vision, self.Access, self.Info]
            name = [self.langGUI['#TAB_NAME'][0], self.langGUI['#TAB_NAME'][1],
            self.langGUI['#TAB_NAME'][6]]
            self.fun_showhide_tabs(tabs, 1, 0, name)  # Select Vision Tab 0
            self.buttonShutdown.hide()  # Disable Close Program
        self.buttonReset.setText(self.langGUI['#ACCESS'][5]) # BORRAR
        self.textUsuario.setText("")
        self.textContrasena.setText("")

    # ===================       SCALE / BIN TAB 2
    def fun_updateField(self):  # New Max Orchard index
        self.sboxOrchard.setMaximum(len(self.field_list[self.sboxField.value()])-1)
        self.sboxOrchard.setValue(1)
        self.fun_updateFOtext()

    def fun_updateFOtext(self):  # Update Field and Orchard text box
        self.boxCampo.setText(self.field_list[self.sboxField.value()][0])
        self.boxHuerto.setText(self.field_list[self.sboxField.value()][self.sboxOrchard.value()])

    def f_aplBinParam(self):  # Apply changes to SCALE TAB PARAMETERS
        try:
            opt = 1
            opt = jrT.fun_popQuestion(self.langGUI['#QMESSAGE'][31], self.langGUI['#QMESSAGE'][39],
                                      self.langGUI['#QMESSAGE'][6], self.langGUI['#QMESSAGE'][7])
            if opt == 0:
                # Field, Orchad, Sector, Ridge
                self.act_fosr[0][0] = self.boxCampo.text()
                self.act_fosr[1][0] = self.boxHuerto.text()
                self.act_fosr[0][1] = self.sboxField.value()  # Index_Field
                self.act_fosr[1][1] = self.sboxOrchard.value()  # Index_Orchard
                self.act_fosr[2] = self.sboxSector.value()
                self.act_fosr[3] = self.sboxRidge.value()
                # MinKgBin confg_list[10]
                self.confg_list[10] = str(self.sboxMinKg.value())
                self.bin_min_w = self.sboxMinKg.value()
                # MaxKgBin confg_list[11]
                self.confg_list[11] = str(self.sboxMaxKg.value())
                self.bin_max_w = self.sboxMaxKg.value()
                self.df['#VAL_PARAM'][10] = self.confg_list[10]
                self.df['#VAL_PARAM'][11] = self.confg_list[11]
                self.df.to_csv(self.setup_csv, index=False)
                jrT.fun_popMessage(self.langGUI['#QMESSAGE'][26], self.langGUI['#QMESSAGE'][27], 1)
            else:
                self.sboxMinKg.setValue(self.bin_min_w)
                self.sboxMaxKg.setValue(self.bin_max_w)
                self.sboxField.setValue(self.act_fosr[0][1])
                self.sboxOrchard.setValue(self.act_fosr[1][1])
                self.fun_updateFOtext()
                self.sboxSector.setValue(self.act_fosr[2])
                self.sboxRidge.setValue(self.act_fosr[3])
            self.b_apLBinParam.hide()  # Hide button after auto-update
        except Exception:
            trace = traceback.format_exc()
            jrT.fun_logexception(trace)
            jrT.fun_popMessage(self.langGUI['#QMESSAGE'][26], self.langGUI['#QMESSAGE'][28], 3)

    def fun_changeDateTime(self):
        d = self.b_sDateTime.date().day()
        if d < 10:
            day = '0' + str(d)
        else:
            day = str(d)
        mon = self.b_sDateTime.date().month()
        if mon < 10:
            month = '0' + str(mon)
        else:
            month = str(mon)
        y = self.b_sDateTime.date().year()
        if y < 10:
            year = '0' + str(y)
        else:
            year = str(y)
        h = self.b_sDateTime.time().hour()
        if h < 10:
            hour = '0' + str(h)
        else:
            hour = str(h)
        m = self.b_sDateTime.time().minute()
        if m < 10:
            minut = '0' + str(m)
        else:
            minut = str(m)
        s = self.b_sDateTime.time().second()
        if s < 10:
            sec = '0' + str(s)
        else:
            sec = str(s)
        command = 'date ' + month + day + hour + minut + year + '.' + sec
        os.system("sudo %s"%command)  # Update Machine local-time
        self.fun_updateTime(self.rtc_datetime)  # Update GUI clocks
        #  Format RTC Command: A2020#09#18#09#31#58\r\n
        mcu_rtc ='A' + year + '#' + month + '#' + day + '#' + hour + \
                '#' + minut + '#' + sec + '\r\n'
        self.mcu.cmd = mcu_rtc  # Function update RTC MCU
        self.mcu.seri_send = 1  # Send Serial MCU
        jrT.fun_popMessage(self.langGUI['#QMESSAGE'][26], 
                            self.langGUI['#QMESSAGE'][29], 1)

    def fun_tare(self, button):  # Tare Vision Tray's Weight
        opt = 1
        opt = jrT.fun_popQuestion(self.langGUI['#QMESSAGE'][24], 
                                  self.langGUI['#QMESSAGE'][25],
                                  self.langGUI['#QMESSAGE'][6], 
                                  self.langGUI['#QMESSAGE'][7])
        if opt == 0:
            self.mcu.cmd = 'T\r\n'  # Function Tare MCU
            self.fun_b_set_onoff(button,True)
            button.setText(self.langGUI['#BIN'][17])  # 'TARANDO'
            self.mcu.seri_send = 1  # Send Serial MCU

    def fun_end_ticket_bin(self):
        jump = False
        if not self.new_bin:
            # Format first Date/Time register for BIN TICKET
            bin_ds = self.bin_date_start.split('/')
            date_time = bin_ds[2] + '/' + bin_ds[1] + '/' + bin_ds[0] \
                        + ' ' + self.bin_time_start
            bin_date, bin_time, date_f, time_f = jrT.fun_formatDateTime(self.rtc_date,
                                                                        self.rtc_time)
            if not self.wait_bv_stat:  # Finish Ticket by Button
                opt = 1
                opt = jrT.fun_popQuestion(self.langGUI['#QMESSAGE'][31],
                                          self.langGUI['#QMESSAGE'][42],
                                          self.langGUI['#QMESSAGE'][6],
                                          self.langGUI['#QMESSAGE'][7])
                if opt == 1:
                    jump = True  # No genera el ticket
                else:
                    self.bin_time_end = bin_time
                    self.bin_date_end = bin_date
                    self.new_bin = True
                    nwDB.fun_finish_bin(self.db_local, self.db_password)
            else:  # Finish Ticket by Kg
                self.bin_time_end = self.bin_time
                self.bin_date_end = self.bin_date
            if not jump:
                # csv TICKETS_FIELDS: self.pri_datas
                self.pri_datas = [date_time, self.bin_time_end, self.gps_lat.text(),
                                  self.gps_lon.text(), self.act_fosr[0][0], self.act_fosr[1][0],
                                  self.vision_combcalib.currentText(),
                                  self.vision_combcat.currentText(),
                                  self.tamMedio.text(), self.boxKilosAcumulados.text(),
                                  self.workers_id[8]]
                file_dt = date_f + '_' + time_f
                if jrT.fun_check_make_dir(self.pri_folder) == 0:
                    self.pri_outputf = self.pri_folder + \
                                    file_dt + '.png'  # name of the file
                else:
                    jrT.fun_popMessage(self.langGUI['#QMESSAGE'][1], 
                                    self.langGUI['#QMESSAGE'][46],2)


                time_ticket = jrT.fun_make_tickets(self.pri_fields, self.pri_datas, self.pri_img_W,
                                                   self.pri_img_H, self.pri_margin_W, self.pri_gap_col_W,
                                                   self.pri_gap_H, self.pri_fontype, self.pri_fntsize,
                                                   self.pri_headf, self.pri_footf, self.pri_outputf)
                if time_ticket != 0:  # El ticket no se pudo generar
                    jrT.fun_popMessage(self.langGUI['#QMESSAGE'][1],
                                       self.langGUI['#QMESSAGE'][46], 2)
                    return
                self.pri_tickets = sorted(glob.glob(self.pri_folder + '*.png'))  # Update ticket array
                self.pri_index = (len(self.pri_tickets) - 1)  # Update spinbox range
                self.sboxPrintIndex.setMaximum(self.pri_index)  #
                self.sboxPrintIndex.setValue(self.pri_index)  # Set last index as new ticket index
                self.pri_current_ticket = self.pri_tickets[self.sboxPrintIndex.value()]
                jrT.fun_showImageQt(self.pri_current_ticket, self.boxTicketsBin)
                self.boxKilosAcumulados.setText(str(0.0))  # Update text boxes:
                self.tamMedio.setText(str(0))
        else:
            jrT.fun_popMessage(self.langGUI['#QMESSAGE'][2], self.langGUI['#QMESSAGE'][30], 2)

    def fun_search_ticket_bin(self):  # Function to show < > tickets listed
        self.pri_tickets = sorted(glob.glob(self.pri_folder + '*.png'))  # List ordered
        if self.pri_tickets:
            self.pri_index = (len(self.pri_tickets) - 1)  # Update spinbox range
            self.sboxPrintIndex.setMaximum(self.pri_index)  #
            self.pri_current_ticket = self.pri_tickets[self.sboxPrintIndex.value()]
            jrT.fun_showImageQt(self.pri_current_ticket, self.boxTicketsBin)
        else:
            jrT.fun_popMessage(self.langGUI['#QMESSAGE'][1], self.langGUI['#QMESSAGE'][23], 2)

    def fun_print_ticket(self):  # Function to print Ticket displayed
        opt = 1
        opt = jrT.fun_popQuestion(self.langGUI['#QMESSAGE'][31], self.langGUI['#QMESSAGE'][39],
                                  self.langGUI['#QMESSAGE'][6], self.langGUI['#QMESSAGE'][7])
        if opt == 0:
            if jrT.fun_print(self.pri_current_ticket, 1, 'f',
                             queue=self.pri_queue,
                             media='X48MMY297MM') != 0:  # Print one copy
                jrT.fun_popMessage(self.langGUI['#QMESSAGE'][1],
                                   self.langGUI['#QMESSAGE'][21], 2)

    # ===================        CALIBERS TAB 3
    def fun_apl_calcat(self):  # Apply new caliber and/or quality
        self.b_aplCalCat.hide()
        self.cur_caliber.setText(self.vision_combcalib.currentText())
        self.cur_cat.setText(self.vision_combcat.currentText())
        jrT.fun_popMessage(self.langGUI['#QMESSAGE'][9], self.langGUI['#QMESSAGE'][10], 1)

    def fun_updateCombParam(self):  # Update Cal /Cat parameters from .csv
        calcat = self.cal_combmix.currentIndex()
        self.sBoxCal_TamMIN.setValue(int(self.langGUI[self.cal_mix[calcat]][0]))
        self.sBoxCal_TamMAX.setValue(int(self.langGUI[self.cal_mix[calcat]][1]))
        self.sBoxCal_ImpMIN.setValue(int(self.langGUI[self.cal_mix[calcat]][2]))
        self.sBoxCal_ImpMAX.setValue(int(self.langGUI[self.cal_mix[calcat]][3]))
        self.sBoxCal_HMIN.setValue(int(self.langGUI[self.cal_mix[calcat]][4]))
        self.sBoxCal_HMAX.setValue(int(self.langGUI[self.cal_mix[calcat]][5]))
        self.sBoxCal_SMIN.setValue(int(self.langGUI[self.cal_mix[calcat]][6]))
        self.sBoxCal_SMAX.setValue(int(self.langGUI[self.cal_mix[calcat]][7]))
        self.sBoxCal_VMIN.setValue(int(self.langGUI[self.cal_mix[calcat]][8]))
        self.sBoxCal_VMAX.setValue(int(self.langGUI[self.cal_mix[calcat]][9]))
        self.bcal_apply.hide()  # Hide Apply for auto-update params

    def fun_apl_param_calcat(self):  # Update Cal /Cat into .csv and global Vars
        try:
            calcat = self.cal_combmix.currentIndex()  # index
            opt = 1
            opt = jrT.fun_popQuestion(self.langGUI['#QMESSAGE'][31], self.langGUI['#QMESSAGE'][39],
                                      self.langGUI['#QMESSAGE'][6], self.langGUI['#QMESSAGE'][7])
            if opt == 0:
                self.cal_param[calcat][0] = self.sBoxCal_TamMIN.value()
                self.cal_param[calcat][1] = self.sBoxCal_TamMAX.value()
                self.cal_param[calcat][2] = self.sBoxCal_ImpMIN.value()
                self.cal_param[calcat][3] = self.sBoxCal_ImpMAX.value()
                self.cal_param[calcat][4] = self.sBoxCal_HMIN.value()
                self.cal_param[calcat][5] = self.sBoxCal_HMAX.value()
                self.cal_param[calcat][6] = self.sBoxCal_SMIN.value()
                self.cal_param[calcat][7] = self.sBoxCal_SMAX.value()
                self.cal_param[calcat][8] = self.sBoxCal_VMIN.value()
                self.cal_param[calcat][9] = self.sBoxCal_VMAX.value()

                self.langGUI[self.cal_mix[calcat]][0] = str(self.sBoxCal_TamMIN.value())
                self.langGUI[self.cal_mix[calcat]][1] = str(self.sBoxCal_TamMAX.value())
                self.langGUI[self.cal_mix[calcat]][2] = str(self.sBoxCal_ImpMIN.value())
                self.langGUI[self.cal_mix[calcat]][3] = str(self.sBoxCal_ImpMAX.value())
                self.langGUI[self.cal_mix[calcat]][4] = str(self.sBoxCal_HMIN.value())
                self.langGUI[self.cal_mix[calcat]][5] = str(self.sBoxCal_HMAX.value())
                self.langGUI[self.cal_mix[calcat]][6] = str(self.sBoxCal_SMIN.value())
                self.langGUI[self.cal_mix[calcat]][7] = str(self.sBoxCal_SMAX.value())
                self.langGUI[self.cal_mix[calcat]][8] = str(self.sBoxCal_VMIN.value())
                self.langGUI[self.cal_mix[calcat]][9] = str(self.sBoxCal_VMAX.value())
                self.langGUI.to_csv(self.configCSVname, index=False)
                jrT.fun_popMessage(self.langGUI['#QMESSAGE'][26], self.langGUI['#QMESSAGE'][27], 1)
            else:
                self.sBoxCal_TamMIN.setValue(self.cal_param[calcat][0])
                self.sBoxCal_TamMAX.setValue(self.cal_param[calcat][1])
                self.sBoxCal_ImpMIN.setValue(self.cal_param[calcat][2])
                self.sBoxCal_ImpMAX.setValue(self.cal_param[calcat][3])
                self.sBoxCal_HMIN.setValue(self.cal_param[calcat][4])
                self.sBoxCal_HMAX.setValue(self.cal_param[calcat][5])
                self.sBoxCal_SMIN.setValue(self.cal_param[calcat][6])
                self.sBoxCal_SMAX.setValue(self.cal_param[calcat][7])
                self.sBoxCal_VMIN.setValue(self.cal_param[calcat][8])
                self.sBoxCal_VMAX.setValue(self.cal_param[calcat][9])
            self.bcal_apply.hide()  # Hide Apply
        except Exception:
            trace = traceback.format_exc()
            jrT.fun_logexception(trace)
            jrT.fun_popMessage(self.langGUI['#QMESSAGE'][26], self.langGUI['#QMESSAGE'][28], 3)

    # ===================    SETUP TAB 4
    # Function to set Relay output automatically
    def fun_set_relays(self, relays):
        for relay in relays:
            if not relay[1]:
                GPIO.output(relay[0], True)  # OFF
                self.fun_b_set_onoff(relay[2], False)  # Update button icon/text
            else:
                GPIO.output(relay[0], False)  # ON
                self.fun_b_set_onoff(relay[2], True)  # Update button icon/text

    # Function to operate manually Relay output from GUI buttons
    def fun_toggle_relay(self, relay):
        if self.rly_stat[relay][1] == True:
            self.rly_stat[relay][1] = False
            GPIO.output(self.rly_stat[relay][0], True)
        else:
            self.rly_stat[relay][1] = True
            GPIO.output(self.rly_stat[relay][0], False)
        self.fun_b_togle_onoff(self.rly_stat[relay][2])  # Update button icon/text

    def fun_b_set_onoff(self, button, state):
        if state:
            button.setText(self.langGUI['#SETUP'][64])  # ON
            button.setIcon(QIcon(self.textp_list[3]))  # GREEN
        elif not state:
            button.setText(self.langGUI['#SETUP'][65])  # OFF
            button.setIcon(QIcon(self.textp_list[4]))  # RED

    def fun_b_togle_onoff(self, button):  # Update button icon/text
        if button.text() == 'OFF':
            button.setText(self.langGUI['#SETUP'][64])  # ON
            button.setIcon(QIcon(self.textp_list[3]))  # GREEN
        else:
            button.setText(self.langGUI['#SETUP'][65])  # OFF
            button.setIcon(QIcon(self.textp_list[4]))  # RED

    # Function to apply crops and save to .csv
    def fun_apply_crop(self):
        try:
            opt = 1
            opt = jrT.fun_popQuestion(self.langGUI['#QMESSAGE'][31], self.langGUI['#QMESSAGE'][39],
                                      self.langGUI['#QMESSAGE'][6], self.langGUI['#QMESSAGE'][7])
            if opt == 0:
                self.cam_list[8] = str(self.sb_crop_sup.value())
                self.cam_list[9] = str(self.sb_crop_inf.value())
                self.cam_list[10] = str(self.sb_crop_izq.value())
                self.cam_list[11] = str(self.sb_crop_der.value())

                self.df['#CAM_PARAM'][8] = self.cam_list[8]
                self.df['#CAM_PARAM'][9] = self.cam_list[9]
                self.df['#CAM_PARAM'][10] = self.cam_list[10]
                self.df['#CAM_PARAM'][11] = self.cam_list[11]
                self.df.to_csv(self.setup_csv, index=False)
                jrT.fun_popMessage(self.langGUI['#QMESSAGE'][26], self.langGUI['#QMESSAGE'][27], 1)
            else:
                self.sb_crop_sup.setValue(int(self.cam_list[8]))
                self.sb_crop_inf.setValue(int(self.cam_list[9]))
                self.sb_crop_izq.setValue(int(self.cam_list[10]))
                self.sb_crop_der.setValue(int(self.cam_list[11]))
            self.b_crop_apply.hide()  # Hide Apply
        except Exception:
            trace = traceback.format_exc()
            jrT.fun_logexception(trace)
            jrT.fun_popMessage(self.langGUI['#QMESSAGE'][26], self.langGUI['#QMESSAGE'][28], 3)

    # Function to test and show crop on image
    def fun_crop_test(self, img_rotated):
        if self.mainTab.currentIndex() == 4:
            hUp = self.sb_crop_sup.value()
            hDown = self.sb_crop_inf.value()
            wLeft = self.sb_crop_izq.value()
            wRight = self.sb_crop_der.value()
            cropped = jrT.fun_cropImageHW(img_rotated, hUp, 
                                        hDown, wLeft, wRight)
            jrT.fun_displaymage(cropped, self.boxVideo_Crop)  # CROP
        else:
            croped = fun_crop_image(img_rotated)
            jrT.fun_displaymage(cropped, self.boxV_Artificial)  # VISION
        return cropped

    # Function to apply changes on Camera parameter
    def fun_cam_apply(self):
        try:
            opt = 1
            opt = jrT.fun_popQuestion(self.langGUI['#QMESSAGE'][31], self.langGUI['#QMESSAGE'][39],
                                      self.langGUI['#QMESSAGE'][6], self.langGUI['#QMESSAGE'][7])
            if opt == 0:
                self.cam_list[3] = str(self.sb_z.value())
                self.cam_list[4] = str(self.sb_distfocx.value())
                self.cam_list[5] = str(self.sb_distfocy.value())
                self.cam_list[0] = str(self.sb_idcam.value())
                self.cam_list[1] = str(self.sb_wide.value())
                self.cam_list[2] = str(self.sb_heigh.value())
                self.cam_list[12] = str(self.sb_expos.value())
                self.df['#CAM_PARAM'][3] = self.cam_list[3]
                self.df['#CAM_PARAM'][4] = self.cam_list[4]
                self.df['#CAM_PARAM'][5] = self.cam_list[5]
                self.df['#CAM_PARAM'][0] = self.cam_list[0]
                self.df['#CAM_PARAM'][1] = self.cam_list[1]
                self.df['#CAM_PARAM'][2] = self.cam_list[2]
                self.df['#CAM_PARAM'][12] = self.cam_list[12]
                self.df.to_csv(self.setup_csv, index=False)
                jrT.fun_popMessage(self.langGUI['#QMESSAGE'][26], self.langGUI['#QMESSAGE'][27], 1)
            else:
                self.sb_z.setValue(int(self.cam_list[3]))
                self.sb_distfocx.setValue(float(self.cam_list[4]))
                self.sb_distfocy.setValue(float(self.cam_list[5]))
                self.sb_idcam.setValue(int(self.cam_list[0]))
                self.sb_wide.setValue(int(self.cam_list[1]))
                self.sb_heigh.setValue(int(self.cam_list[2]))
                self.sb_expos.setValue(float(self.cam_list[12]))
            self.b_cam_apply.hide()  # Hide apply button
        except Exception:
            trace = traceback.format_exc()
            jrT.fun_logexception(trace)
            jrT.fun_popMessage(self.langGUI['#QMESSAGE'][26], self.langGUI['#QMESSAGE'][28], 3)

    # Function to update Scale Caliber parameters (L1,R1,L2,R2)
    def fun_calibrar(self):
        opt = 1
        opt = jrT.fun_popQuestion(self.langGUI['#QMESSAGE'][31], self.langGUI['#QMESSAGE'][32],
                                  self.langGUI['#QMESSAGE'][6], self.langGUI['#QMESSAGE'][7])
        if opt == 0:
            L1 = self.sb_L1pcal.value()
            R1 = self.sb_R1pcal.value()
            L2 = self.sb_L2pcal.value()
            R2 = self.sb_R2pcal.value()
            # Format = C232.85#219.80#237.86#230.22\r\n
            mcu_L1R1L2R2 = 'C' + L1 + '#' + R1 + '#' + L2 + '#' + R2 + '\r\n'
            self.mcu.cmd = mcu_L1R1L2R2  # Function update calibration MCU
            self.mcu.seri_send = 1
            jrT.fun_popMessage(self.langGUI['#QMESSAGE'][26], self.langGUI['#QMESSAGE'][27], 1)
        self.bc_calibrar.hide()  # Hide Apply button

    # ==================             USERS TAB 5
    # Show/Hide virtual keyboard on screen
    def fun_keyboard(self):
        if (self.frame_guKeyboard.isHidden()):  # No Keyboard on screen (SHOW)
            self.frame_guKeyboard.show()
            self.frame_guInfo.hide()
        else:  # Keyboard on screen (HIDE)
            self.frame_guKeyboard.hide()

    # Keyboard function for DNI field
    def fun_keypushed(self, key):
        value = key.text()
        dni = self.textdni.text()
        if (value == '<-'):
            l_textdni = len(dni)
            if l_textdni > 0:
                l = l_textdni -1
                newdni = dni[:l]
            else:
                newdni = dni
        else:
            newdni = dni + value 
        self.textdni.setText(newdni)

    # Search for a workers id
    def fun_buscar_worker(self):
        self.frame_guKeyboard.hide()  # Hide Keyboard
        self.frame_guInfo.show()  # Show fields
        doc_id, aux = jrT.fun_codifyUser(self.textdni.text(), ' ')
        res = nwDB.fun_find_worker(doc_id, self.db_local, self.db_password)
        if ((res != -1) and (res != [])):
            self.textdni_2.setText(self.textdni.text())
            self.textName.setText(res[0][1])
            self.textSurname.setText(res[0][2])
            if res[0][3] == 1:  # Worker on
                self.user_onoff.setText(self.langGUI['#USERS'][9])  # SET WORKER ON
                self.user_onoff.setIcon(QIcon(self.textp_list[3]))  # Set icon ON
                self.user_onoff.setChecked(True)
            else: # Worker off
                self.user_onoff.setText(self.langGUI['#USERS'][10])  # SET WORKER OFF
                self.user_onoff.setIcon(QIcon(self.textp_list[4]))  # Set icon OFF
                self.user_onoff.setChecked(False)
            # Set Language ComboBox
            # indlang = self.gestion_comblang.findText(res[5], Qt.MatchFixedString)
            lang_id = res[0][5]
            i = 0
            for tongue in self.language:
                if tongue.find(lang_id) == 0:
                    indlang = i  # index language
                    self.gestion_comblang.setCurrentIndex(indlang)
                i = i + 1
            # Set Role ComboBox
            # indrol = self.gestion_combrol.findText(res[4], Qt.MatchFixedString)
            rol_id = str(res[0][4])
            i = 0
            for rol in self.role:
                if rol.find(rol_id) == 0:
                    rol_id_int = i  # index rol
                    self.gestion_combrol.setCurrentIndex(rol_id_int)
                i = i + 1
            psword, aux = jrT.fun_decodifyUser(res[0][6], ' ')
            self.textPassword.setText(psword)
            self.textPassword_2.setText(psword)

            self.textGang.setText(res[0][7])
            self.textContractor.setText(res[0][8])
            jrT.fun_popMessage(self.langGUI['#QMESSAGE'][11], self.langGUI['#QMESSAGE'][15],1)
        else:
            jrT.fun_popMessage(self.langGUI['#QMESSAGE'][11], self.langGUI['#QMESSAGE'][12],2)

    # Clean all fields from Users tab
    def fun_clean_fields(self):
        self.frame_guInfo.hide()  # Hide fields
        self.textdni.setText('')
        self.textName.setText('')
        self.textSurname.setText('')
        self.textdni_2.setText('')
        self.textPassword.setText('')
        self.textPassword_2.setText('')
        self.textGang.setText('')
        self.textContractor.setText('')
        self.user_onoff.setText(self.langGUI['#USERS'][9])  # SET WORKER ON
        self.user_onoff.setIcon(QIcon(self.textp_list[3]))  # Set icon ON
        self.user_onoff.setChecked(True)  # Force user ON state
        self.gestion_combrol.setCurrentIndex(0)  # Force Rol to Worker
        self.gestion_comblang.setCurrentIndex(0)  # Force Language to default (SP)

    # Function to change icon and text from On/Off Worker button
    def fun_onoff_worker (self):
        if self.user_onoff.isChecked():
            self.user_onoff.setText(self.langGUI['#USERS'][9])  # SET WORKER ON
            self.user_onoff.setIcon(QIcon(self.textp_list[3]))  # Set icon ON
        else:
            self.user_onoff.setText(self.langGUI['#USERS'][10])  # SET WORKER OFF
            self.user_onoff.setIcon(QIcon(self.textp_list[4]))  # Set icon OFF

    # Print Doc id for selected Worker
    def fun_print_dni (self):
        doc_id, aux = jrT.fun_codifyUser(self.textdni.text(), ' ')
        res = nwDB.fun_find_worker(doc_id, self.db_local, self.db_password)
        if ((res != -1) and (res != [])):  # if Worker exist
            if jrT.fun_code128_barcode(self.textdni.text(), 
                                self.textp_list[9]) == 0:  # Code DNI
                # MAKE TICKET DNI
                if jrT.fun_print(self.textp_list[9], 1, 'f',
                                 queue=self.pri_queue,
                                 media='X48MMY64MM') == 0:  # Print DNI barcode
                    nam_sur = res[0][1] + ' ' +res[0][2]  # Name Surname
                    time.sleep(0.1)  # Avoid missing text
                    jrT.fun_print(nam_sur, 1, 't',
                                  queue=self.pri_queue)  # Print Text Name Surname
                    jrT.fun_popMessage(self.langGUI['#QMESSAGE'][11],
                                       self.langGUI['#QMESSAGE'][20],1)
                    # Delete [AUXDNI.png]
                    jrT.fun_delete([self.textp_list[9]])  
                else:
                    jrT.fun_popMessage(self.langGUI['#QMESSAGE'][11],
                                       self.langGUI['#QMESSAGE'][21],3)
            else:
                jrT.fun_popMessage(self.langGUI['#QMESSAGE'][11], 
                                    self.langGUI['#QMESSAGE'][22],2)
        else:
            jrT.fun_popMessage(self.langGUI['#QMESSAGE'][11], 
                                self.langGUI['#QMESSAGE'][12],2)

    # Create or modify a worker profile into local_db
    def fun_sav_worker (self):
        dni, psw = jrT.fun_codifyUser(self.textdni_2.text(), 
                                        self.textPassword.text())
        comblang = self.gestion_comblang.currentText()
        if self.user_onoff.isChecked():
            onoff = 1
        else:
            onoff = 0
        tc_lang =comblang.split('-')  # Language value
        combrol = self.gestion_combrol.currentText()
        tc_rol = combrol.split('-')  # Rol value
        data_w = [dni, self.textName.text(), self.textSurname.text(), 
                    onoff, tc_rol[0], tc_lang[0], psw, 
                    self.textGang.text(), self.textContractor.text()]

        if (self.textdni_2.text() != '') and (self.textdni_2.text() != self.langGUI['#USERS'][2]) \
        and (self.textName.text() != '') and (self.textName.text() != self.langGUI['#USERS'][4]) \
        and (self.textSurname.text() != '') and (self.textSurname.text() != self.langGUI['#USERS'][6]) \
        and (self.textGang.text() != '') and (self.textGang.text() != self.langGUI['#USERS'][12]) \
        and (self.textContractor.text() != '') and (self.textContractor.text() != self.langGUI['#USERS'][14]) \
        and (self.textPassword.text() != '') and (self.textPassword_2.text() != ''):
            if (self.textPassword.text() == self.textPassword_2.text()):
                res = nwDB.fun_find_worker(dni, self.db_local, self.db_password)
                if ((res != -1) and (res != [])):  # Check if new worker already exist
                    if nwDB.fun_change_worker(data_w, self.db_local, self.db_password) == 0:  # Mod
                        jrT.fun_popMessage(self.langGUI['#QMESSAGE'][11],
                                           self.langGUI['#QMESSAGE'][18],1)
                        self.fun_clean_fields()
                    else:
                        jrT.fun_popMessage(self.langGUI['#QMESSAGE'][11],
                                           self.langGUI['#QMESSAGE'][19],2)
                else:  # Create new worker. It doesn't exist
                    if nwDB.fun_add_neworker(data_w, self.db_local, self.db_password) == 0:  # New
                        jrT.fun_popMessage(self.langGUI['#QMESSAGE'][11],
                                           self.langGUI['#QMESSAGE'][16],1)
                        self.fun_clean_fields()
                    else:
                        jrT.fun_popMessage(self.langGUI['#QMESSAGE'][11],
                                           self.langGUI['#QMESSAGE'][17],2)
            else:
                jrT.fun_popMessage(self.langGUI['#QMESSAGE'][11], self.langGUI['#QMESSAGE'][14],2)
        else:
            jrT.fun_popMessage(self.langGUI['#QMESSAGE'][11], self.langGUI['#QMESSAGE'][13],2)

    # --------------------------------------------------------------------------#           
    # ---------------------SHOW/HIDE LIST OF TABS METHOD------------------------#
    def fun_showhide_tabs(self, tabs, display, activeTab, name):
        i = 0
        for tab in tabs:
            if (not display):  # Hide Tab
                self.mainTab.removeTab(tab)
            else:  # Show Tab
                self.mainTab.addTab(tab, name[i])
                i += 1
        # Activate the tab
        self.mainTab.setCurrentIndex(activeTab)

    # Function to Update GUI clocks
    def fun_updateTime(self, rtc_now):
        if self.mainTab.currentIndex() != 2:  # Update only hide tab
            self.b_sDateTime.setDateTime(rtc_now)
        self.dateTimeEdit_1.setDateTime(rtc_now)
        self.dateTimeEdit_2.setDateTime(rtc_now)
        self.dateTimeEdit_3.setDateTime(rtc_now)
        self.dateTimeEdit_4.setDateTime(rtc_now)
        self.dateTimeEdit_5.setDateTime(rtc_now)
        self.dateTimeEdit_6.setDateTime(rtc_now)

    # Function to Capture Bin's weight from Scales
    def capture_serial_param(self, mcu_params):
        """
        [0]STATUS, [1]LATITUD, [2]LONGITUD, [3]V_BATT, [4]I_BATT,
        [5]Weight, [6]calL1, [7]rawL1, [8]calR1, [9]TARE,
        [10]Date, [11]Hour, [12]RTC, [13]Temp, [14]Humidity,
        [15]Pressure, [16]Altitud, [17]INA260_FAIL, [18]BME280_FAIL,
        [19]HX711_FAIL
        """
        if self.mcu_block_flag == 0:
            self.mcu_vars = mcu_params
            if ((len(self.mcu_vars) == self.num_param_mcu) and
                    any(str(value).strip() not in ('', '0', '0.0', '0.00')
                        for value in self.mcu_vars)):
                self.mcu_block_flag = 1
                try:
                    self.fun_control(self.mcu_vars)
                finally:
                    self.mcu_block_flag = 0  # NEW CAPTURE MCU PARAMETERS
        
    def fun_control(self, mcu_vars):
        if int(float(mcu_vars[0])) == 0:
            if mcu_vars[12] == '0':  # RTC it's OK
                if self.spinner_first_init:
                    self.spinner_stop()
                    self.spinner_first_init = False
                YMD = mcu_vars[10].split('/')  #
                hms = mcu_vars[11].split(':')  #
                self.rtc_date.setDate(int(YMD[0]), int(YMD[1]), int(YMD[2]))
                self.rtc_time.setHMS(int(hms[0]), int(hms[1]), int(hms[2]))
                self.rtc_datetime.setDate(self.rtc_date)
                self.rtc_datetime.setTime(self.rtc_time)
                self.fun_updateTime(self.rtc_datetime)
                self.flaGUI_error = 0
            else:
                print("ERROR RTC")
                if self.flaGUI_error == 0:  # RTC Failure
                    jrT.fun_popMessage('CRITICAL FAILURE', 
                                        "ERROR - Real Time Clock", 3)
                    self.flaGUI_error = 1
 
            self.tare_flag = int(float(mcu_vars[9]))

            value = round((float(mcu_vars[5])/1000), 2)  #  grs TO Kg
            self.tray_weight = max(value, 0.0)  #  Kgs always positive
            self.box_cur_peso.setText(str(self.tray_weight))  # Update Tray Weight
            self.box_cur_peso2.setText(str(self.tray_weight))  #
            if float(mcu_vars[5]) == 0.0:
                self.fun_b_set_onoff(self.b_tare_tray_1,False)  # Reset Button Tare from BIN
                self.b_tare_tray_1.setText(self.langGUI['#BIN'][16])
                self.fun_b_set_onoff(self.bc_tare_tray_2, False)  # Button Tare from SETUP
                self.bc_tare_tray_2.setText(self.langGUI['#SETUP'][47])
            # REMOVE TO LIGHT MEM
            if self.syncro == 0:  # JUST ONE TIME - MANUALLY REFRESH
                mustatus = jrT.fun_raspy_microstatus(1)  #
                self.core.setText(str(mustatus[0]))
                self.cpu_freq.setText(str(mustatus[1][0]))
                self.cpu_freq_max.setText(str(mustatus[1][2]))
                self.cpu_freq_min.setText(str(mustatus[1][1]))
                self.cpu_temp.setText(str(mustatus[2]))
                self.syncro = 1
            memstatus = jrT.fun_raspy_memstatus()  #
            self.ram.setText(str(memstatus[0][1]))
            self.tram.setText(str(memstatus[0][0]))
            self.fram.setText(str(memstatus[0][2]))
            self.mem_ssd.setText(str(memstatus[1][1]))
            self.tmem_ssd.setText(str(memstatus[1][0]))
            self.fmem_ssd.setText(str(memstatus[1][2]))

            charge = jrT.fun_battVtoPerc(float(mcu_vars[3]))
            self.batt.setValue(charge)  # Update Battery Displays
            self.batt_2.setValue(charge)  #
            self.batt_3.setValue(charge)  #
            self.batt_4.setValue(charge)  #
            self.batt_5.setValue(charge)  #
            self.batt_6.setValue(charge)  #

            self.gps_lat.setText(mcu_vars[1])
            self.gps_lon.setText(mcu_vars[2])
            self.voltag.setText(mcu_vars[3])
            self.amper.setText(mcu_vars[4])
            if self.mainTab.currentIndex() != 4:  # Update only hide tab
                self.sb_L1pcal.setValue(float(mcu_vars[6]))
                self.sb_R1pcal.setValue(float(mcu_vars[8]))
            self.lcon_rawL1.setText(mcu_vars[7])
            self.lcon_rawR1.setText('0')  # Right 1 Load Cell not used
            self.lcon_rawL2.setText('0')  # Left 2 Load Cell not used
            self.lcon_rawR2.setText('0')  # Right 2 Load Cell not used
            self.ext_temp.setText(mcu_vars[13])
            self.ext_hum.setText(str(abs(float(mcu_vars[14]))))
            self.ext_press.setText(mcu_vars[15])
            altitud = min(abs(float(mcu_vars[16])),9999.99)
            self.ext_alt.setText(str(altitud))
            flags = (int(float(mcu_vars[17])), int(float(mcu_vars[18])),
                     int(float(mcu_vars[19])))
            if flags != self.mcu_flags:  # Log only on change
                self.mcu_flags = flags
                print("SENSOR FAIL INA260=%d BME280=%d HX711=%d" % flags)
            self.ok_mcu = True
        elif((int(float(mcu_vars[0])) == 1) and (self.flaGUI_error == 0)):  # MCU Failure
            jrT.fun_popMessage('CRITICAL FAILURE', "ERROR - PLC", 3)
            self.flaGUI_error = 1

    # Function to Capture Code from Barcode Reader
    def capture_barcode(self, barc_params):
        try:
            if ((barc_params[0] == 0) and (self.ok_mcu)):  
                self.barcode = barc_params[1]  # CAPTURE BARCODE
                self.lcon_codbarras_rd.setText(self.barcode)
                self.barcoder.bar_paramth = [0, '']  # Clear Barcode from Thread
                self.flag_exec = 0  # RESET execution flag
                self.flaGUI_error = 0
            elif((barc_params[0] == 0) and (self.flaGUI_error == 0) and (not self.ok_mcu)):
                self.barcode = ''
                self.barcoder.bar_paramth = [0, '']  # Clear Barcode from Thread
                jrT.fun_popMessage(self.langGUI['#QMESSAGE'][1], self.langGUI['#QMESSAGE'][33],2)
                self.flaGUI_error = 1  # Block GUI_error popup

        except Exception:
            self.flag_exec = 1
            trace = traceback.format_exc()
            jrT.fun_logexception(trace)
            jrT.fun_popMessage(self.langGUI['#QMESSAGE'][0], self.langGUI['#QMESSAGE'][34], 3)
        # ALL OK -> GO TO THE MOLTEN CORE
        if ((self.flag_exec == 0) and (self.block_core_flag == 0) and (self.ok_mcu)):
            if ((self.barcode != '') and (self.barcode != [])):
                self.the_core()  # ====  START THE MAIN THREAD =====
            else:
                pass  # No barcode readed
        else:
            jrT.fun_popMessage(self.langGUI['#QMESSAGE'][0], 
                                self.langGUI['#QMESSAGE'][35], 3)

    # =====================================================#
    # ============== CORE PROCESS FUNCTION ================#
    def the_core(self):
        self.block_core_flag = 1  # BLOCK CORE_PROCESS
        if (self.mainTab.currentIndex() == 0 and not self.wait_bv_stat):  # VISION
            self.rly_stat[0][1] = False  # Green Light
            self.rly_stat[1][1] = False  # Red Light
            self.rly_stat[2][1] = True  # Vision Light
            self.fun_set_relays(self.rly_stat)
            doc_id, aux = jrT.fun_codifyUser(self.barcode, ' ')
            rdy = nwDB.fun_worker_rdy(doc_id, self.db_local, self.db_password)
            if rdy == -1 or rdy == []:  # if Worker doesn't ready to work( Don't exist or Disable)
                self.rly_stat[2][1] = False  # Vision Light
                self.fun_set_relays(self.rly_stat)
            else:  # WORKER RDY!
                # ===PROCESS TIME STAMP===
                self.bin_date, self.bin_time, self.date_f, self.time_f \
                = jrT.fun_formatDateTime(self.rtc_date, self.rtc_time)
                # ===NEW WORKER===
                if (self.barcode != self.workers_id[0]):
                    # WORKERS_ID(DNI, NAME, SURNAME, ENABLE, ROLE, LANGUAGE, PASSWORD, GANG, CONTR)
                    self.workers_id[0] = self.barcode  # Decoded /rdy[0][0] Coded
                    self.workers_id[1] = rdy[0][1]
                    self.workers_id[2] = rdy[0][2]
                    self.workers_id[3] = rdy[0][3]
                    self.workers_id[4] = rdy[0][4]
                    self.workers_id[5] = rdy[0][5]
                    self.workers_id[6] = rdy[0][6]
                    self.workers_id[7] = rdy[0][7]
                    self.workers_id[8] = rdy[0][8]
                    # WORKERS_LOG(#ID (AUTO), FIELD[0], ORCHARD[1], SECTOR[2], RIDGE[3],
                    # DATE_LOG[4],TIME_LOG[5], DNI[6], SPECIE[7], QUALITY[8], KGS[9], TAM[10],
                    # TRYS[11], BIN_ID[12], BIN_KGS[13], BIN_TAM[14], BIN_END[15], GPS_LAT[16],
                    # GPS_LON[17],TEMP[18], HUMIDITY[19], PRESSURE[20], ALTITUDE[21],
                    # PHOTO_URL[22], GOOD[23])
                    self.workers_log[11] = 0  # INIT TRY COUNTER
                    
                # ===NEW BIN===
                if self.new_bin:
                    self.cubos = 0
                    self.bin_weight = 0.0
                    self.bin_tamMedio = 0.0
                    # Time beggining
                    self.bin_date_start = self.bin_date
                    self.bin_time_start = self.bin_time
                    # sha256/16 Code bin = date_start + time_start + doc_id(Uncoded)
                    code = self.bin_date_start + self.bin_time_start + \
                        self.workers_id[0]
                    self.bin_code = jrT.fun_codify_sha256(code)
                    self.pri_code = self.bin_code[0:self.slice_bcode]  # First X values
                    jrT.fun_code128_barcode(self.pri_code, self.pri_footf)
                    self.new_bin = False
                # === TAKE PHOTO ===
                self.runCamThreads()
                    
        elif self.mainTab.currentIndex() == 1:  # Using ACCESS TAB
            doc_id, aux = jrT.fun_codifyUser(self.barcode, ' ')
            res = nwDB.fun_find_worker(doc_id, self.db_local, self.db_password)
            if ((res != -1) and (res != [])):  # if Worker exist
                doc_id, pass_id = jrT.fun_decodifyUser(res[0][0], res[0][6])
                self.fun_logout()  # Clean fields
                self.textUsuario.setText(doc_id)  # Complete DNI field
                self.textContrasena.setText(pass_id)  # Complete PASS field
                self.fun_checkUser()  # buttonLogin pushed
            else:
                jrT.fun_popMessage(self.langGUI['#QMESSAGE'][11], 
                                    self.langGUI['#QMESSAGE'][13],2)
        # JH
        elif ((self.mainTab.currentIndex() == 4) and
            (self.tabSetup.currentIndex() == 0)):  # Using SETUP TAB 0
            cpu = jrT.fun_raspy_microstatus(1)
            self.core.setText(str(cpu[0][0]))
            self.cpu_freq.setText(str(cpu[1][0]))
            self.cpu_freq_min.setText(str(cpu[1][1]))
            self.cpu_freq_max.setText(str(cpu[1][2]))
            self.cpu_temp.setText(str(cpu[2]))

        elif ((self.mainTab.currentIndex() == 4) and
            (self.tabSetup.currentIndex() == 1)):  # Using SETUP TAB 1
            jrT.fun_displaymage(self.image, self.boxVideo_Crop)  
        else:
            pass
        self.block_core_flag = 0  # RELEASE CORE_FUNCTION
        
        
    def start_main(self):
        # if self.image_OK:
        #JH name_file = self.boxCampo.text() + self.boxHuerto.text() + \
        #JH            self.date_f +'.csv'
        #JH self.image, self.tray_tamMedio = nwP.fun_featurLmn(self.image, name_file,
        #JH                   Btn2 -or- Mand                   self.cam_list)
        #JHself.img_proc, self.tray_tamMedio = nwP.fun_featurMand(self.image, name_file,
        #JH                                                       self.cam_list)
        # === # === # === 
        # JH self.undist_img = nwP.undist_photo (self.image)
        
        # JH self.img_proc = nwP.fun_predict (self.undist_img, self.model_frozzed, self.class_labels,
        # JH                                 self.cam_list, 3, 0.70)
        # === # === # ===
        
        #self.img_proc, self.tray_tamMedio = nwP.fun_orange(self.undist_img, name_file,
        #  ===                                                self.cam_list)
        self.img_proc=self.img_2proc # JH 
        jrT.fun_displaymage(self.img_proc,self.boxV_Artificial)

        """self.tray_tamMedio = 33"""
        opt = 1
        opt = jrT.fun_popQuestion('TEST_MODE',
                                  '¿LA CALIDAD DE LA FRUTA ES CORRECTA?',
                                  self.langGUI['#QMESSAGE'][6],
                                  self.langGUI['#QMESSAGE'][7])
        if opt == 0:
            good = True  #JH TEST
            ok = 'Y'
        if opt == 1:
            good = False
            ok = 'N'
        """if (self.barcode != all(self.cod_defect)):
            ok = "OK"
            good = True
        else:
            ok = str(self.barcode)
            good = False"""
            
        directory = self.textp_list[10] + self.date_f + "/" + \
                    self.vision_combcalib.currentText() + \
                    "/" + self.vision_combcat.currentText()\
                    + "/" + ok + "/"
        
        if jrT.fun_check_make_dir(directory) == 0:
            photo_folder = directory + self.time_f + '.jpg'
            cv2.imwrite(photo_folder, self.img_2proc) # SAVE IMAGE RAW
        else:
            jrT.fun_popMessage(self.langGUI['#QMESSAGE'][1], 
                                self.langGUI['#QMESSAGE'][38],2)

        if good == False:
            self.rly_stat[1][1] = True  # Red Light
            self.fun_set_relays(self.rly_stat)
            self.fun_nook(False)  # GUI led NOOK
        else:  # Quality is GOOD
            self.rly_stat[2][1] = False  # Vision Light
            self.rly_stat[0][1] = True  # Green Light
            self.rly_stat[1][1] = False  # Red Light
            self.fun_set_relays(self.rly_stat)
            self.fun_nook(True)  # GUI led NOOK
            
            self.cubos = self.cubos + 1  # Add new bucket
            self.bin_weight = self.bin_weight + self.tray_weight  # ADD WEIGHT
            if self.cubos == 1:  # TAM PROMEDIO
                self.bin_tamMedio = self.tray_tamMedio
            else:
                self.bin_tamMedio = round(((self.bin_tamMedio + self.tray_tamMedio)/2),0)
            self.wait_bv_stat = True  # Now BLOCK AND WAIT to drop BV
        # UPDATE self.workers_log
        self.workers_log[0] = self.act_fosr[0][0]       
        self.workers_log[1] = self.act_fosr[1][0]
        self.workers_log[2] = self.act_fosr[2]
        self.workers_log[3] = self.act_fosr[3]
        self.workers_log[4] = self.bin_date
        self.workers_log[5] = self.bin_time
        self.workers_log[6] = self.workers_id[0]
        self.workers_log[7] = self.vision_combcalib.currentText()
        self.workers_log[8] = self.vision_combcat.currentText()
        self.workers_log[9] = self.tray_weight
        self.workers_log[10] = self.tray_tamMedio
        self.workers_log[11] = self.workers_log[11] + 1  # New attempt
        self.workers_log[12] = self.bin_code
        self.workers_log[13] = self.bin_weight
        self.workers_log[14] = self.bin_tamMedio
        if (self.bin_weight >= float(self.bin_min_w)):  # min BIN_FULL
            self.bin_end = 'FINISHED'
        else:
            self.bin_end = 'CONTINUE'
        self.workers_log[15] = self.bin_end
        self.workers_log[16] = self.gps_lat.text()
        self.workers_log[17] = self.gps_lon.text()
        self.workers_log[18] = self.ext_temp.text()
        self.workers_log[19] = self.ext_hum.text()
        self.workers_log[20] = self.ext_press.text()
        self.workers_log[21] = self.ext_alt.text()
        self.workers_log[22] = photo_folder
        self.workers_log[23] = good
        
        #print(self.workers_log)  #JH
        # SAVE DB self.workers_log
        if nwDB.fun_reg_worker_log(self.workers_log, self.db_local, self.db_password) == -1:
            jrT.fun_popMessage(self.langGUI['#QMESSAGE'][0],
                               self.langGUI['#QMESSAGE'][45],3)
        if good == True:
            self.workers_log[11] = 0  # INIT TRY COUNTER = worker + cubos
            
        self.fun_dropBV()  #
        
    # INSERT NVS # ######################################
    def initCams(self):
        ok = True
        try:
            self.cam = cv2.VideoCapture(int(self.cam_list[0]), 
                                        cv2.CAP_V4L2)  # X
            self.cam.set(3, int(self.cam_list[1]))  # Width Camera
            self.cam.set(4, int(self.cam_list[2]))  # Height Camera
        except Exception:
            ok = False
            trace = traceback.format_exc()
            jrT.fun_logexception(trace)
        return ok

    def runCamThreads(self):
        self.image_OK = False
        # self.b_Photo.setEnabled(False)
        if self.initCams():
            # Step 2: Create a QThread object
            self.threadX = QThread()
            # Step 3: Create a worker object
            self.CamX = Camera(self.cam)
            # Step 4: Move worker to the thread
            self.CamX.moveToThread(self.threadX)
            # Step 5: Connect signals and slots
            self.threadX.started.connect(self.CamX.run)
            self.CamX.finished.connect(self.threadX.quit)
            self.CamX.finished.connect(self.CamX.deleteLater)
            self.CamX.photo.connect(self.get_photo) # 
            # Step 6: Start the thread
            self.threadX.start()
        else:
            # self.b_Photo.setEnabled(True)
            jrT.fun_popMessage('CRITICAL FAILURE', 
                "ERROR - Fallo en la captura de imagen", 3)

    def transform_photo(self, photo):
        photo_flag = False
        try:
            self.img_raw = photo
            if (int(self.confg_list[21]) == 1):  # UNDISTORSION
                self.img_undist = nwP.fun_undist_photo(self.img_raw, 
                                                    self.cam_list[14], 
                                                    self.cam_list[15])
            else:
                self.img_undist = self.img_raw
            if (int(self.confg_list[22]) == 1):  # ROTATE 90 RIGHT        
                self.img_rotated = cv2.rotate(self.img_undist, 
                                        cv2.ROTATE_90_CLOCKWISE)
            elif (int(self.confg_list[22]) == 2):  # ROTATE 180        
                self.img_rotated = cv2.rotate(self.img_undist, 
                                        cv2.ROTATE_180)
            elif (int(self.confg_list[22]) == 3):  # ROTATE 90 LEFT       
                self.img_rotated = cv2.rotate(self.img_undist, 
                                        cv2.ROTATE_90_COUNTERCLOCKWISE)  
            else:
                self.img_rotated = self.img_undist
            if (int(self.confg_list[23]) == 1):  # CROP IMAGE
                self.img_2proc = self.fun_crop_image(self.img_rotated)
            else:
                self.img_2proc = self.img_rotated
            photo_flag = True
        except Exception:
            trace = traceback.format_exc()
            jrT.fun_logexception(trace)
        return photo_flag
        
    def get_photo(self, photo):
        if np.any(photo):
            try:
                self.image_OK = self.transform_photo(photo)
            except Exception:
                self.image_OK = False
                trace = traceback.format_exc()
                jrT.fun_logexception(trace)
                
            if self.image_OK:
                self.start_main()
     
    # Function to crop images from csv values
    def fun_crop_image(self, img):
        wRight = int(self.cam_list[8])  # hUp
        wLeft = int(self.cam_list[9])  # hDown
        hUp = int(self.cam_list[10])  # wLeft
        hDown = int(self.cam_list[11])  # wRight
        cropped = jrT.fun_cropImageHW(img, hUp, hDown, 
                                        wLeft, wRight)
        return cropped
        
    # Function Principal for TAKE PHOTO
    def fun_take_photo(self):
        self.b_capture.setEnabled(False)
        try:
            self.cam = cv2.VideoCapture(int(self.cam_list[0]),
                                        cv2.CAP_V4L2)
            self.cam.set(3, int(self.cam_list[1]))  # 
            self.cam.set(4, int(self.cam_list[2]))  #
            time.sleep(int(self.cam_list[12]))
            ret, frame = self.cam.read()
            if ret:
                photo = frame.view(np.uint8)  # CAPTURE PHOTO
                # photo = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                if self.transform_photo(photo):
                    self.fun_crop_test(self.img_rotated)
                    end = 0
                else:
                    end = -1
            self.cam.release()
            self.b_capture.setEnabled(True)
            return end
        except Exception:
            self.b_capture.setEnabled(True)
            self.flag_exec = 1
            trace = traceback.format_exc()
            jrT.fun_logexception(trace)
            print('No image capture!!')
            return -1  

    # ########################
    """def fun_take_photo(self):
        # time.sleep(float(self.cam_list[12]))  # Exposure time
        try:
            # cam = cv2.VideoCapture(0)
            # if self.cam_list[13] == 'OFF':
            #     self.cam.set(cv2.CAP_PROP_AUTOFOCUS, 0)  #
            self.cam = cv2.VideoCapture(int(self.cam_list[0]),cv2.CAP_V4L2)  #  Relaunch CAMERA .CSV
            self.cam.set(3, int(self.cam_list[1]))  # 
            self.cam.set(4, int(self.cam_list[2]))  #
            ret, frame = self.cam.read()
            if ret == True:
                self.image = frame.view(np.uint8)  # CAPTURE PHOTO
                #  USE CROP FUNCTION
                cropped = self.fun_crop()
            self.cam.release()
            return 0
        except Exception:
            self.flag_exec = 1
            trace = traceback.format_exc()
            jrT.fun_logexception(trace)
            print('No image capture!!')
            return -1"""     

    def fun_dropBV(self):  # Function to take action when dropBV
        """if ((self.bv_stat == self.tray_logicNC) and (self.wait_bv_stat == True) and
            (self.bv_stat_before == False)):  # DROPPED BV
            print("DROPED BV")"""
        # SANTACRUZ
        self.boxKilosAcumulados.setText(str(self.bin_weight))  # Update BIN_Kg
        self.tamMedio.setText(str(self.bin_tamMedio))  # Update BIN_TamMedio
        if (self.bin_weight >= float(self.bin_min_w)):  # min BIN_FULL
            if (self.bin_weight > float(self.bin_max_w)):  # max BIN_OVERLOADED
                overload = str(self.bin_weight - float(self.bin_min_w))
                jrT.fun_popMessage(self.langGUI['#QMESSAGE'][1], self.langGUI['#QMESSAGE'][36]+' '+overload+' Kg',2)
            else:
                # Make and Print tickets
                self.fun_end_ticket_bin()
                if jrT.fun_print(self.pri_current_ticket, self.pri_num_tickets, 'f',
                                 queue=self.pri_queue,
                                 media='X48MMY297MM') != 0:
                    jrT.fun_popMessage(self.langGUI['#QMESSAGE'][1],
                                       self.langGUI['#QMESSAGE'][21], 2)
                self.new_bin = True
                jrT.fun_popMessage(self.langGUI['#QMESSAGE'][1], self.langGUI['#QMESSAGE'][37]+' '+str(self.pri_num_tickets)+' tickets',1)

        self.wait_bv_stat = False  # Reset vars
        self.rly_stat[0][1] = False  # Green Light off
        self.fun_set_relays(self.rly_stat)
        self.fun_nook(False)  # GUI led NOOK
        self.fun_game(self.workers_log[6], self.workers_log[4])  # GAMIFICATION

    def fun_game(self, search_dni, cur_date):  # Function GAME
        log = nwDB.fun_workers_today(cur_date, self.db_local, self.db_password)
        if log == -1:  # DB read failure
            return
        TRY = 12  # pos
        KGS = 10
        DNI = 7
        matches = []
        res_dni = []
        while log != []:
            matches = [reg for reg in log if reg[DNI] == log[0][DNI]]
            res_dni.append(matches)
            indices = [indx for indx,reg in enumerate(log) if reg[DNI]==matches[0][DNI]]
            for i in reversed(indices):
                log.pop(i)

        RANKING = []
        ranking_C = []
        for worker in res_dni:
            participante = []
            kgs = 0
            for indx,log in enumerate(worker, start=0):
                if indx < len(worker)-1:
                    if worker[indx+1][TRY] <= log[TRY]:
                        kgs= kgs + log[KGS]
                else:
                    kgs= kgs + log[KGS]
            participante.append(kgs)  # FIRST KGS¡¡ We need it to (reversed(sorted())
            participante.append(worker[0][DNI])
            RANKING.append(participante)
        Position = list(reversed(sorted(RANKING)))  # Sorted by KGS and reversed or position
        for dni in Position:
            ranking_C.append(dni[1])
        #print(ranking_C)  
        #print(Position)  # >> return [KG ,'DNI']
        cur_pos = (ranking_C.index(search_dni) + 1)  # Index +1 to show Order#
        self.cur_pos.setText(str(cur_pos))  # SHOW IN GUI
        #return(kgs)

    # Functions to start and stop WaittingSpinner
    def spinner_start(self):
        self.spinner.start()

    def spinner_stop(self):
        self.spinner.stop()
        
    # Function to Close program and kill all Threats
    def closeProgram(self):
        seemon.close(self)
    
    # Function to Close program and kill all Threats
    def closeEvent(self, eventQCloseEvent):
        if self.flag_exec == 0:   
            box = QMessageBox(self)
            box.setIcon(QMessageBox.Question)
            box.setWindowTitle(self.langGUI['#QMESSAGE'][4])
            box.setText(self.langGUI['#QMESSAGE'][5])
            box.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
            buttonY = box.button(QMessageBox.Yes)
            buttonY.setText(self.langGUI['#QMESSAGE'][6])
            buttonN = box.button(QMessageBox.No)
            buttonN.setText(self.langGUI['#QMESSAGE'][7])
            box.exec_()
            if box.clickedButton() == buttonY:
                # STOP THREADS
                self.barcoder.exit_barth = 1
                self.mcu.exit_sericomth = 1
                # self.cam.release()
                self.rly_stat[0][1] = False  # Green Light Turn off
                self.rly_stat[1][1] = False  # Red Light Turn off
                self.rly_stat[2][1] = False  # Vision Light Turn off
                self.fun_set_relays(self.rly_stat)
                time.sleep(1)
                eventQCloseEvent.accept()  # Shutdown machine?
                box2 = QMessageBox(self)
                box2.setIcon(QMessageBox.Question)
                box2.setWindowTitle(self.langGUI['#QMESSAGE'][43])
                box2.setText(self.langGUI['#QMESSAGE'][44])
                box2.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
                b_shutdown = box2.button(QMessageBox.Yes)
                b_shutdown.setText(self.langGUI['#QMESSAGE'][6])
                b_no_shut = box.button(QMessageBox.No)
                b_no_shut.setText(self.langGUI['#QMESSAGE'][7])
                box2.exec_()
                if box2.clickedButton() == b_shutdown:
                    os.system('shutdown -h now')
                elif box2.clickedButton() == b_no_shut:
                    pass
                return
            elif box.clickedButton() == buttonN:
                eventQCloseEvent.ignore()
        else:
            eventQCloseEvent.accept()

# *******************************************************************
#       MAIN PROGRAM - GUI
# *******************************************************************
app = QApplication(sys.argv)
app.setStyle('cleanlooks')  # We can show all styles: print(QStyleFactory.keys())
window = seemon()
window.show()
sys.exit(app.exec_())
