#!/usr/bin/python3
# **********************************************************************
# **********************************************************************
# Program: JuanriorTools_v2.py
# Info: Package with a great collection of usefull Lemon_functions
# Author: Juan H. Mañas Méndez
# Email: grunhauer@hotmail.es
# Date: March 2024
# Version: v1
# **********************************************************************
# **********************************************************************
# LIBRARIES
# **********************************************************************
# General libraries
import os
from datetime import datetime
import time
import traceback
import glob
import shutil
import tempfile
import subprocess  # Check Output Comand line
import itertools
import random  # See also secret library
# Encode libraries
import base64  # base64
from hashlib import sha256  # sha256

# Avoid warning messages
import warnings
import code128
# Graphical Interface
from PyQt5.QtGui import *
from PyQt5.QtWidgets import *
from PyQt5 import QtCore
# Specific libraries
import cv2  # OpenCV
# Manage images
from PIL import Image, ImageDraw, ImageFont
warnings.filterwarnings("ignore")
warnings.simplefilter(action='ignore', category=FutureWarning)
warnings.simplefilter(action='ignore', category=UserWarning)

import psutil  # Raspy STATUS

# **********************************************************************
# -----------------------      FUNCTIONS       -------------------------
# **********************************************************************
# **********************************************************************
#                              GENERAL
# **********************************************************************


# Function to log warnings
def fun_logexception(trace):
    try:
        if os.path.isfile('Xception_Log.txt'):
            f = open('Xception_Log.txt', 'a')
            now = datetime.now()
            dateT = now.strftime(" %Y / %m / %d, %H: %M: %S")
            f.write('\n' + str(dateT))
            f.write('\n' + trace)
            f.close()
        else:
            f = open('Xception_Log.txt', 'w+')
            now = datetime.now()
            dateT = now.strftime(" %Y / %m / %d, %H: %M: %S")
            f.write('\n' + str(dateT))
            f.write('\n' + trace)
            f.close()

    except Exception:
        print('Error in fun_logexception')
        trace = traceback.format_exc()
        print(trace)


# Function to create (if not exist) a directory
def fun_check_make_dir(directory):
    try:
        if not os.path.exists(directory):
            os.makedirs(directory)
        return 0
    except Exception:
        print('Error in fun_check_make_dir')
        trace = traceback.format_exc()
        print(trace)
        return -1


# Function to load all specified files from specified folder
def fun_getFilenames(extensions):
    filenames = [glob.glob(exts) for exts in extensions]
    filenames = list(itertools.chain.from_iterable(filenames))
    return filenames


# Function to get time format from QTDateTime
def fun_formatDateTime(qdate, qtime):
    try:
        year = qdate.year()
        month = qdate.month()
        day = qdate.day()

        ano = str(year)
        if int(month) < 10:
            mes = '0' + str(month)
        else:
            mes = str(month)
        if int(day) < 10:
            dia = '0' + str(day)
        else:
            dia = str(day)
        date = ano +'/'+ mes +'/'+ dia
        date_folder = ano +'_'+ mes +'_'+ dia
        hour = qtime.hour()
        minute = qtime.minute()
        second = qtime.second()
        if int(hour) < 10:
            h = '0' + str(hour)
        else:
            h = str(hour)
        if int(minute) < 10:
            m = '0' + str(minute)
        else:
            m = str(minute)
        if int(second) < 10:
            s = '0' + str(second)
        else:
            s = str(second)
        time = h + ':' + m + ':' + s
        time_folder = h + '_' + m + '_' + s
        return date, time, date_folder, time_folder
    except Exception:
        print(traceback.format_exc())


# Function to get time format
def fun_formatime(now):
    try:
        timeNow = now.strftime("%d/%m/%Y, %H:%M:%S")
        timeNow2 = ''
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
        timeNow2 = hour + '_' + minute + '_' + second
    except Exception:
        print(traceback.format_exc())
    return timeNow, timeNow2


# Function to save lifeproof log
def fun_lifeproof(logname="life_proof.txt", test_time_min=5):
    test_time_sec = test_time_min * 60
    file1 = open(logname, "a")
    now = datetime.now()
    L = now.strftime(" %Y / %m / %d, %H:%M:%S")
    # print(L)
    # print('\n')
    file1.writelines(L)
    file1.writelines('\n')
    file1.close()
    time.sleep(test_time_sec)  # save data

# **********************************************************************
#                         IMAGES/DISPLAY
# **********************************************************************
# Function to crop an image
def fun_cropImageHW(img, hUp, hDown, wLeft, wRight):
    try:
        height, width = img.shape[:2]
        imgCrop = img[hUp:(height - hDown), 
                        wLeft:(width - wRight)].copy()
    except:
        trace = traceback.format_exc()
        fun_logexception(trace)
        imgCrop = img
    return imgCrop

# Function to show images in QT GUI
def fun_showImageQt(img_path, qLabel):
    try:
        iconBGR = cv2.imread(img_path)
        icon = cv2.cvtColor(iconBGR, cv2.COLOR_BGR2RGB)
        qformat = QImage.Format_Indexed8
        if len(icon.shape) == 3:  # row[0], cols[1], channels[2]
            if icon.shape[2] == 4:
                qformat = QImage.Format_ARGB32
            elif icon.shape[2] == 3:
                qformat = QImage.Format_RGB888
        img = QImage(icon, icon.shape[1], icon.shape[0], icon.strides[0], qformat)
        # srcBGR = cv2.imread("sample.png")
        # destRGB = cv2.cvtColor(srcBGR, cv2.COLOR_BGR2RGB)

        w = qLabel.width()
        h = qLabel.height()
        qLabel.setPixmap(QPixmap.fromImage(img).scaled(w, h, QtCore.Qt.KeepAspectRatio))
        qLabel.setAlignment(QtCore.Qt.AlignHCenter | QtCore.Qt.AlignVCenter)
        return 0
    except:
        return -1

# Function to display images
def fun_displaymage(photo, window):
    if photo is not None:
        qformat = QImage.Format_Indexed8
        if len(photo.shape) == 3:  # row[0], cols[1], channels[2]
            if(photo.shape[2]) == 4:
                qformat = QImage.Format_RGBA8888
            else:
                qformat = QImage.Format_RGB888
        img = QImage(photo, photo.shape[1], photo.shape[0], photo.strides[0], qformat)
        # BGR > RGB
        img = img.rgbSwapped()
        w = window.width()
        h = window.height()
        window.setPixmap(QPixmap.fromImage(img).scaled(w, h, QtCore.Qt.KeepAspectRatio))
        window.setAlignment(QtCore.Qt.AlignHCenter | QtCore.Qt.AlignVCenter)
    else:
        pass


# **********************************************************************
#                         POPUP MESSAGES
# **********************************************************************
# Displaying messages in pop-up windows
def fun_popMessage(tittle, message, level):
    # message = message.decode('latin1')
    # level 1 = INFORMACION// level 2 = AVISO// level 3 = ALERTA
    msgBox = QMessageBox()
    if level == 1:
        msgBox.setIcon(QMessageBox.Information)
        msgBox.setFont(QFont('Ubuntu', 14))
    if level == 2:
        msgBox.setIcon(QMessageBox.Warning)
        msgBox.setFont(QFont('Ubuntu', 16))
    if level == 3:
        msgBox.setIcon(QMessageBox.Critical)
        msgBox.setFont(QFont('Ubuntu', 20))
    msgBox.setWindowTitle(tittle)
    msgBox.setText(message)
    msgBox.setStandardButtons(QMessageBox.Ok)
    msgBox.exec_()

# Displaying question in pop-up windows and get choosen option
def fun_popQuestion(title, question, optionY, optionN):
    box = QMessageBox()
    box.setIcon(QMessageBox.Question)
    box.setWindowTitle(title)
    box.setText(question)
    box.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
    buttonY = box.button(QMessageBox.Yes)
    buttonY.setText(optionY)
    buttonN = box.button(QMessageBox.No)
    buttonN.setText(optionN)
    box.exec_()
    if box.clickedButton() == buttonY:
        option = 0
    elif box.clickedButton() == buttonN:
        option = 1
    return option


# **********************************************************************
#                         USERS/PASSWORD
# **********************************************************************
# Function to check the user
def fun_verifyUser(csv_login, csv_password, csv_privilege, login, password):
    privilege = 0  # User not found. Unable to use Maintenance GUI
    loginOK = login
    passwordOK = password
    index = 0
    for users in csv_login:
        log = base64.b64decode(csv_login[index])
        passw = base64.b64decode(csv_password[index])
        logindc = str(log, 'utf-8')
        passworddc = str(passw, 'utf-8')
        if (logindc == login) and (passworddc == password):
            privilege = int(csv_privilege[index])
            loginOK = logindc
            passwordOK = passworddc
        index = index + 1
    return privilege, loginOK, passwordOK


# **********************************************************************
#                         USERS/PASSWORD
# **********************************************************************

# Function to randomize numbers
def fun_rand_unif(minimal, maximun, rounded):
    fnum = random.uniform(minimal, maximun)
    if rounded:
        fnum = round(fnum)
    return fnum


# Function to decode - 64 user/password
def fun_decodifyUser(login, password):
    log = base64.b64decode(login)
    passw = base64.b64decode(password)
    logindc = str(log, 'utf-8')
    passworddc = str(passw, 'utf-8')
    return logindc, passworddc


# Function to encode - 64 user/password
def fun_codifyUser(login, password):
    codecloginb = base64.b64encode(bytes(str(login), 'utf-8'))
    codecpasswordb = base64.b64encode(bytes(str(password), 'utf-8'))
    codeclogin = str(codecloginb, 'ascii')
    codecpassword = str(codecpasswordb, 'ascii')
    return codeclogin, codecpassword


# Function to encode SHA256
def fun_codify_sha256(data):
    block_hash = []
    datc = data.encode("utf-8")
    block_hash = sha256(datc).hexdigest()
    return block_hash

# **********************************************************************
#                  PRINTER, TICKETS AND BARCODES
# **********************************************************************
# Ancho nativo de una impresora de 58 mm a 203 ppp: 48 mm utiles de impresion
# equivalen a 384 puntos. Un ticket de 384 px de ancho se imprime 1:1, sin
# remuestreo; cualquier otro ancho lo reescala el filtro y pierde nitidez.
TICKET_NATIVE_W = 384


# Function to resolve a font file with fallbacks
def fun_resolve_font(fontype, fontsize):
    candidates = []
    if fontype:
        candidates.append(fontype)
        base = os.path.basename(str(fontype))
        candidates.append(base)
        candidates.append(os.path.join('/usr/share/fonts/truetype/liberation', base))
        candidates.append(os.path.join('/usr/share/fonts/truetype/dejavu', base))
        candidates.append(os.path.join('/usr/share/fonts/truetype/freefont', base))
    for candidate in candidates:
        try:
            return ImageFont.truetype(candidate, fontsize)
        except (OSError, IOError):
            continue
    # Ultimo recurso: fuente interna de Pillow, siempre disponible
    return ImageFont.load_default()


# Function to shorten a text so that it fits a given width
def fun_fit_text(draw, text, fnt, max_width):
    text = '' if text is None else str(text)
    try:
        if draw.textlength(text, font=fnt) <= max_width:
            return text
        ellipsis = '...'
        while text and draw.textlength(text + ellipsis, font=fnt) > max_width:
            text = text[:-1]
        return text + ellipsis
    except Exception:
        return text


# Function to paste an image honouring its alpha channel
def fun_paste_alpha(base, overlay, position):
    overlay = overlay.convert('RGBA')
    base.paste(overlay, position, overlay)


# Function to draw code128 barcode image
def fun_code128_barcode(data, img_name, quiet_zone=10):
    try:
        barcode = code128.image(str(data)).convert('L')
        # Zona de silencio blanca: sin ella muchos lectores no decodifican
        width, height = barcode.size
        canvas = Image.new('L', (width + 2 * quiet_zone, height + 2 * quiet_zone), 255)
        canvas.paste(barcode, (quiet_zone, quiet_zone))
        folder = os.path.dirname(img_name)
        if folder:
            os.makedirs(folder, exist_ok=True)
        canvas.save(img_name)
        return 0
    except Exception:
        fun_logexception(traceback.format_exc())
        return -1


# Function to make tickets
def fun_make_tickets(fields, datas, img_W, img_H, margin_W, gap_colum_W, gap_H,
                     fontype, fontsize, head_file, foot_file, output_file):
    tmp_dir = None
    try:
        fields = list(fields)
        datas = list(datas)
        if len(fields) != len(datas):
            raise ValueError('fields y datas tienen distinta longitud: %d != %d'
                             % (len(fields), len(datas)))

        img_W = int(img_W)
        img_H = int(img_H)
        margin_W = int(margin_W)
        gap_colum_W = int(gap_colum_W)
        gap_H = int(gap_H)
        fontsize = int(fontsize)

        # Los ficheros auxiliares van a un directorio temporal propio, no al
        # directorio de trabajo: dos instancias no pueden pisarse entre si.
        tmp_dir = tempfile.mkdtemp(prefix='fh0_ticket_')

        # Fondo blanco opaco: un fondo transparente se imprime en negro o
        # produce basura al pasar por el filtro del controlador.
        ticket = Image.new('RGB', (img_W, img_H), (255, 255, 255))

        # Cabecera: logotipo escalado al ancho del ticket
        head_height = 0
        if head_file and os.path.isfile(head_file):
            head = Image.open(head_file).convert('RGBA')
            headw, headh = head.size
            ratio = min(img_W / float(headw), img_H / float(headh))
            head = head.resize((max(1, int(headw * ratio)),
                                max(1, int(headh * ratio))), Image.LANCZOS)
            headw, headh = head.size
            fun_paste_alpha(ticket, head, ((img_W - headw) // 2, 0))
            head_height = headh

        # Cuerpo: pares campo/valor
        draw = ImageDraw.Draw(ticket)
        fnt = fun_resolve_font(fontype, fontsize)
        col_data = margin_W + gap_colum_W
        max_field_w = max(1, gap_colum_W - margin_W)
        max_data_w = max(1, img_W - col_data - margin_W)
        y = head_height + gap_H
        for field, data in zip(fields, datas):
            if y + fontsize > img_H:
                break  # No se sale del ticket
            draw.text((margin_W, y),
                      fun_fit_text(draw, field, fnt, max_field_w),
                      font=fnt, fill=(0, 0, 0))
            draw.text((col_data, y),
                      fun_fit_text(draw, data, fnt, max_data_w),
                      font=fnt, fill=(0, 0, 0))
            y += gap_H

        # Pie: codigo de barras centrado en la base
        if foot_file and os.path.isfile(foot_file):
            foot = Image.open(foot_file).convert('RGBA')
            footw, footh = foot.size
            ratio = min(img_W / float(footw), img_H / float(footh))
            foot = foot.resize((max(1, int(footw * ratio)),
                                max(1, int(footh * ratio))), Image.LANCZOS)
            footw, footh = foot.size
            fun_paste_alpha(ticket, foot, ((img_W - footw) // 2, img_H - footh))

        folder = os.path.dirname(output_file)
        if folder:
            os.makedirs(folder, exist_ok=True)
        ticket.save(output_file, format='PNG')
        return 0
    except Exception:
        fun_logexception(traceback.format_exc())
        return -1
    finally:
        if tmp_dir and os.path.isdir(tmp_dir):
            shutil.rmtree(tmp_dir, ignore_errors=True)


# Function to print barcode image
def fun_print(filetext, num_cop, option, queue=None, raw=False, timeout=20,
              media=None):
    """Envia un trabajo a CUPS. option: 'f' fichero, 't' texto.

    Devuelve 0 si el trabajo se encolo y -1 en cualquier otro caso. El codigo
    de salida de lp se comprueba de verdad: os.system no lanza excepcion y
    devolver siempre 0 ocultaba los fallos de impresion.

    Los ficheros se imprimen a tamano natural (ppi=203, 1 px = 1 punto) y en
    vertical forzada. Con 'fit-to-page' el filtro imagetoraster de CUPS
    auto-rota la imagen cuando es mas ancha que alta y reescribe el ancho de
    pagina al largo del papel: el codigo de barras salia girado y recortado
    8 mm por lado, y el lector no lo decodificaba. media fija la pagina al
    alto real del ticket para que no se recorte.
    """
    try:
        num_cop = int(num_cop)
    except (TypeError, ValueError):
        return -1
    if num_cop < 1:
        num_cop = 1

    lp = shutil.which('lp')
    if lp is None:
        fun_logexception('No se encontro la orden lp (paquete cups-bsd)')
        return -1

    command = [lp, '-n', str(num_cop)]
    if queue:
        command += ['-d', str(queue)]

    if option == 'f':
        if not os.path.isfile(filetext):
            fun_logexception('No existe el fichero a imprimir: %s' % filetext)
            return -1
        command += ['-o', 'orientation-requested=3', '-o', 'ppi=203']
        if media:
            command += ['-o', 'media=' + str(media)]
        command += [filetext]
        payload = None
    elif option == 't':
        if raw:
            command += ['-o', 'raw']
        payload = (str(filetext) + '\n').encode('utf-8')
    else:
        return -1

    try:
        result = subprocess.run(command, input=payload, capture_output=True,
                                timeout=timeout, check=False)
    except (subprocess.TimeoutExpired, OSError):
        fun_logexception(traceback.format_exc())
        return -1

    if result.returncode != 0:
        detail = result.stderr.decode('utf-8', 'replace').strip()
        fun_logexception('lp fallo (%d): %s' % (result.returncode, detail))
        return -1
    return 0


# Function to erase files or directories (would use '*')
def fun_delete(filenames):
    try:
        for filename in filenames:
            if os.path.isdir(filename):
                shutil.rmtree(filename, ignore_errors=True)
            elif os.path.exists(filename):
                os.remove(filename)
        return 0
    except Exception:
        fun_logexception(traceback.format_exc())
        return -1

# **********************************************************************
#                         PC STATUS FUNCTIONS
# **********************************************************************
# Function to know Raspberry microStatus (micro_load, micro_speed, micro_temp)
def fun_raspy_microstatus(cores):
    mustatus = []
    try:
        if cores == 4:
            cpusag = psutil.cpu_percent(interval=1, percpu=True)  # CORE USAGE/LOAD [0,1,2,3]
        else:
            cpusag = psutil.cpu_percent(interval=1, percpu=False)  # CORE USAGE[0]
        cpufreq = psutil.cpu_freq()  # CPU FREQUENCY [0]=current, [1]=min, [2]=max
        cpuaux = subprocess.check_output("cat /sys/class/thermal/thermal_zone0/temp",shell=True)
        cputemp = (int(cpuaux)/1000)
        mustatus =[cpusag, cpufreq, cputemp]
        return mustatus
    except:
        return -1

# Function to know Raspberry microStatus (ram_usage, hdd_usage)
def fun_raspy_memstatus():
    memstatus = []
    btogb = 1073741824
    try:
        ram = psutil.virtual_memory()
        # [0]Total,[1]% Usage,[2]Free
        ramusag = [round((ram[0]/btogb),2), ram[2], round((ram[4]/btogb),2)]
        hdd = psutil.disk_usage('/')
        # [0] Total, [1] % Usage, [2] Free
        hddusag = [round((hdd[0]/btogb),2), hdd[3], round((hdd[2]/btogb),2)]
        memstatus =[ramusag, hddusag]
        return memstatus
    except:
        return -1

# Function to transform voltage into % batt
def fun_battVtoPerc(voltage):
    charge = ''
    full_load = 12.4  # 100%
    empty = 10  # 0%
    if voltage > full_load:
        voltage = full_load
    if voltage < empty:
        voltage = empty
    charge = int((voltage - 10)/ 0.024)

    return charge


# EOF
