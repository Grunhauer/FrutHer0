#!/usr/bin/python3
#**********************************************************************
#**********************************************************************
# Program: FH0_Pack_v1.py
# Info: Package with all the functions required to classify lemons
# Author: Juan H. Mañas Méndez
# Email: grunhauer@hotmail.es
# Date: March 2025
# Version: v1
#**********************************************************************
#**********************************************************************
# LIBRARIES
#**********************************************************************
# General libraries
import os
import time
# Neural Networks
# from object_detection.utils import label_map_util
# import tensorflow as tf
# GUI
from PyQt5.QtGui import *
from PyQt5.QtCore import *
from PyQt5 import QtCore
#import matplotlib.pyplot as plt
import pandas as pd
import numpy as np
import serial # Serial library to comm mcu
# Library to manage InputDevice and Events
from evdev import InputDevice, list_devices, ecodes, categorize
import traceback
import warnings
# Specific libraries
import cv2 #OpenCV
import imutils
# NN
import torch
# DEVICE = torch.device('cuda:0' if torch.cuda.is_available() else 'cpu')
# DEVICE = 'gpu' # 42.6 ms
DEVICE = 'cpu'  # 45 s
FAST_SAM_CHECKPOINT_PATH = f"GreenLib/NN/FastSAM/weights/FastSAM.pt"
# SAM_SAM_CHECKPOINT_PATH = f"GreenLib/NN/FastSAM/weights/sam_vit_h_4b8939.pth"
# from GreenLib.NN.FastSAM.fastsam import FastSAM, FastSAMPrompt
import GreenLib.JuanriorTools_FH0_v1 as jrT  # PowerTools library for lm
#**********************************************************************
#                               CLASES
#**********************************************************************
# CAMERA thread
class Camera(QThread):
    def __init__(self, cam):
        super(Camera,self).__init__()
        self.cam = cam
    finished = pyqtSignal()
    photo = pyqtSignal(np.ndarray)
    @pyqtSlot()
    def run(self):
        try:
            ret, frame = self.cam.read()
            # subprocess.Popen("fswebcam -d /dev/video3 --no-banner 
            # -r 3840x2160 test.jpg", shell=True).communicate()
            if ret:
                img = frame.view(np.uint8)  # CAPTURE PHOTO
                self.cam.release()
                self.photo.emit(img)
        except Exception:
            trace = traceback.format_exc()
            jrT.fun_logexception(trace)
        self.finished.emit() 

# SERIAL_COM thread
class SeriComm(QThread):
    def __init__(self, parent = None):
        try:
            QThread.__init__(self,parent)
            self.sampling_sericomth = 0.1
            self.serial_dev = '/dev/ttyUSB0'
            self.serial_baud = 9600  # 115200
            # [0]stath, [1]BV_STAT, [2]LATITUD, [3]LONGITUD, [4]V_BATT, 
            # [5]I_BATT, [6]Weight, [7]calL1, [8]rawL1, [9]calR1, 
            # [10]rawR1, [11]calL2, [12]rawL2, [13]calR2, [14]rawR2,
            # [15]TARE, [16]RTC, [17]Date, [18]Hour, [19]BME, [20]Temp, 
            # [21]Humidity, [22]Pressure, [23]Altitud
            self.seri_paramth = [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
                                 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]
            self.cmd = 'T\r\n'
            self.seri_send = 0  # Set to 1 to Send cmd
            self.exit_sericomth = 0
            self.ser = None  # serial.Serial(serial_dev, serial_baud)
        except Exception:
            self.seri_paramth[0] = 1  # Threath status ERROR
            trace = traceback.format_exc()
            jrT.fun_logexception(trace)
    seric_list = pyqtSignal(list)  # parameters from this thread to the GUI thread
    def my_readline(self):
        iol = b'<'
        liol = len(iol)
        eol = b'\n'
        leneol = len(eol)
        line = bytearray()
        c = self.ser.read(1)
        line += c
        if line [-liol:] == iol:
            while True:
                c = self.ser.read(1)
                if c:
                    line += c
                    if line [-leneol:] == eol:
                        break
                else:
                    break
        return bytes(line)

    def run(self):
        while self.exit_sericomth == 0 :
            try:
                if self.ser is None or not self.ser.is_open:  # OPEN JUST ONCE
                    self.ser = serial.Serial(self.serial_dev, self.serial_baud,
                                             timeout=1)
                    time.sleep(2.0)  # Wait MCU boot after DTR reset
                    self.ser.reset_input_buffer()
                if self.seri_send == 1:  # SEND Comand to MCU
                    command_to_send = self.cmd.encode()
                    # print(command_to_send)
                    self.ser.write(command_to_send)
                    self.seri_send = 0  # Reset Flag
                s = str(self.my_readline())
                # print(s)
                if (s[0:4]=="b'<=") and (s[-7:-1]=="=>\\r\\n"):
                    fields = s[4:-7].split('=')  # Remove "b'<=" and "=>\r\n"
                    if len(fields) == len(self.seri_paramth):
                        self.seri_paramth = fields
                        self.seri_paramth[0] = 0 # Threath status OK
            except Exception:
                trace = traceback.format_exc()
                jrT.fun_logexception(trace)
                self.seri_paramth[0] = 1  # Threath status ERROR
                if self.ser is not None:  # Force reopen on next loop
                    try:
                        self.ser.close()
                    except Exception:
                        pass
                    self.ser = None
            self.seric_list.emit(self.seri_paramth)
            time.sleep(self.sampling_sericomth)
        if self.ser is not None:
            try:
                self.ser.close()
            except Exception:
                pass

# BARCODE READER thread
class BarcodeR(QThread):
    def __init__(self, parent = None):
        try:
            QThread.__init__(self,parent)
            self.id_barcoderth = 'USB Adapter USB Device'
            self.bar_paramth = [0,'']  # [Status, CodeReaded]
            self.exit_barth = 0
            self.CODE_MAP_CHAR = {
                'KEY_MINUS': "-",
                'KEY_SPACE': " ",
                'KEY_U': "U",
                'KEY_W': "W",
                'KEY_BACKSLASH': "\\",
                'KEY_GRAVE': "`",
                'KEY_NUMERIC_STAR': "*",
                'KEY_NUMERIC_3': "3",
                'KEY_NUMERIC_2': "2",
                'KEY_NUMERIC_5': "5",
                'KEY_NUMERIC_4': "4",
                'KEY_NUMERIC_7': "7",
                'KEY_NUMERIC_6': "6",
                'KEY_NUMERIC_9': "9",
                'KEY_NUMERIC_8': "8",
                'KEY_NUMERIC_1': "1",
                'KEY_NUMERIC_0': "0",
                'KEY_E': "E",
                'KEY_D': "D",
                'KEY_G': "G",
                'KEY_F': "F",
                'KEY_A': "A",
                'KEY_C': "C",
                'KEY_B': "B",
                'KEY_M': "M",
                'KEY_L': "L",
                'KEY_O': "O",
                'KEY_N': "N",
                'KEY_I': "I",
                'KEY_H': "H",
                'KEY_K': "K",
                'KEY_J': "J",
                'KEY_Q': "Q",
                'KEY_P': "P",
                'KEY_S': "S",
                'KEY_X': "X",
                'KEY_Z': "Z",
                'KEY_KP4': "4",
                'KEY_KP5': "5",
                'KEY_KP6': "6",
                'KEY_KP7': "7",
                'KEY_KP0': "0",
                'KEY_KP1': "1",
                'KEY_KP2': "2",
                'KEY_KP3': "3",
                'KEY_KP8': "8",
                'KEY_KP9': "9",
                'KEY_5': "5",
                'KEY_4': "4",
                'KEY_7': "7",
                'KEY_6': "6",
                'KEY_1': "1",
                'KEY_0': "0",
                'KEY_3': "3",
                'KEY_2': "2",
                'KEY_9': "9",
                'KEY_8': "8",
                'KEY_LEFTBRACE': "[",
                'KEY_RIGHTBRACE': "]",
                'KEY_COMMA': ",",
                'KEY_EQUAL': "=",
                'KEY_SEMICOLON': ";",
                'KEY_APOSTROPHE': "'",
                'KEY_T': "T",
                'KEY_V': "V",
                'KEY_R': "R",
                'KEY_Y': "Y",
                'KEY_TAB': "\t",
                'KEY_ENTER': "\n",
                'KEY_DOT': ".",
                'KEY_SLASH': "/",
            }
        except Exception:
            trace = traceback.format_exc()
            jrT.fun_logexception(trace)
            self.bar_paramth[0] = 1

    bar_list = pyqtSignal(list)  # Barcodereader parameter to be returned to the GUI thread

    def parse_key_to_char(self, val):
        return self.CODE_MAP_CHAR[val] if val in self.CODE_MAP_CHAR else ""

    def run(self):
        rcd = None
        code_readed = ''
        devices = [InputDevice(fn) for fn in list_devices()]
        for device in devices:
            if device.name == self.id_barcoderth :  # STRING TO .CSV CONFIG FILE
                rcd = device  # print(rcd)
                self.bar_paramth[0] = 0
            else:
                self.bar_paramth[0] = 1

        if rcd:
            rcd = InputDevice(rcd.path)
            rcd.grab()  # if int(exclusive_access) == 1:

            for event in rcd.read_loop():
                if event.type == ecodes.EV_KEY:
                    e = categorize(event)  # print(e)
                    if e.keystate == e.key_up:
                        if self.parse_key_to_char(e.keycode) != '\n':
                            code_readed += (self.parse_key_to_char(e.keycode))
                        else:
                            self.bar_paramth = [0, code_readed]
                            self.bar_list.emit(self.bar_paramth)
                            code_readed = ''
                if self.exit_barth == 1:
                    self.bar_list.emit(self.bar_paramth)
                    env.close()
                    break
        else:
            self.bar_paramth[0] = 1
            self.bar_list.emit(self.bar_paramth)

#**********************************************************************
#    NEURAL NETWORK FUNCTIONS
#**********************************************************************
def fun_get_mask(image, confidence=0.5, inter_over_union=0.6):   
    # LOAD FastSAM
    fast_sam = FastSAM(FAST_SAM_CHECKPOINT_PATH)
    results = fast_sam(
        source=image,
        device=DEVICE,
        retina_masks=True,
        imgsz=1024,
        conf=confidence,
        iou=inter_over_union,
        verbose=False)  # Added Verbose = False
    
    prompt_process = FastSAMPrompt(image, results, device=DEVICE)
    masks = prompt_process.everything_prompt()
    # print(len(masks))
    return masks

def fun_masks_to_contour(masks):
    # NOTE: prompt_process.everything_prompt returns torch.Tensor
    all_contours=[]
    for mask in masks:
        mask_origin = mask.cpu().numpy().astype(bool)
        # print(masks_origin)
        # cnts= cv2.findContours(mask_origin.astype(np.uint8), cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
        cnts = cv2.findContours(mask_origin.astype(np.uint8), 
                                cv2.RETR_EXTERNAL, 
                                cv2.CHAIN_APPROX_SIMPLE)
        contours = imutils.grab_contours(cnts)[0]
        all_contours.append(contours)
    return all_contours

#**********************************************************************
#                           FUNCTIONS
#**********************************************************************
# Funtion to avoid camera distorsion (Radial, Tangencial)
def fun_undist_photo(raw_img_origin, f_camMatrix, f_camdist):
    raw_img = raw_img_origin.copy()
    cameraMatrix = np.load(f_camMatrix)
    dist = np.load(f_camdist)
    h,  w = raw_img.shape[:2]
    newCameraMatrix, roi = cv2.getOptimalNewCameraMatrix(cameraMatrix, 
                                                        dist, (w,h), 1, 
                                                        (w,h))
    undist_img = cv2.undistort(raw_img, cameraMatrix, dist, None, 
                                newCameraMatrix)
    x, y, w, h = roi  # crop the image
    undist_img = undist_img[y:y+h, x:x+w]
    return undist_img
    

# def fun_predict (img_in, model_frozzed, class_labels, cam_param, num_classes=3, min_confidence=0.5):
    # # initialize a set of colors for our class labels
    # #COLORS = np.random.uniform(0, 255, size=(num_classes, 3))
    # COLORS = [(51,255,51),(51,255,255),(0,0,255)]  # GREEN, YELLOW, RED
    # # initialize the model
    # model = tf.Graph()
    # # create a context manager that makes this model the default one for
    # # execution
    # with model.as_default():
        # # initialize the graph definition
        # graphDef = tf.compat.v1.GraphDef()
        # # load the graph from disk: tf.io.gfile.GFile
        # with tf.gfile.GFile(model_frozzed, "rb") as f:
            # serializedGraph = f.read()
            # graphDef.ParseFromString(serializedGraph)
            # tf.import_graph_def(graphDef, name="")

    # # load the class labels from disk
    # labelMap = label_map_util.load_labelmap(class_labels)
    # categories = label_map_util.convert_label_map_to_categories(
        # labelMap, max_num_classes=num_classes,
        # use_display_name=True)
    # categoryIdx = label_map_util.create_category_index(categories)

    # # create a session to perform inference
    # with model.as_default():
        # with tf.compat.v1.Session(graph=model) as sess:
            # # grab a reference to the input image tensor and the boxes
            # # tensor
            # imageTensor = model.get_tensor_by_name("image_tensor:0")
            # boxesTensor = model.get_tensor_by_name("detection_boxes:0")
            # # for each bounding box we would like to know the score
            # # (i.e., probability) and class label
            # scoresTensor = model.get_tensor_by_name("detection_scores:0")
            # classesTensor = model.get_tensor_by_name("detection_classes:0")
            # numDetections = model.get_tensor_by_name("num_detections:0")

            # (Ho, Wo) = img_in.shape[:2]
            # output = img_in.copy()

            # # check to see if we should resize along the width
            # if Wo > Ho and Wo > 1000:
                # img = imutils.resize(img_in, width=1000)

            # # otherwise, check to see if we should resize along the
            # # height
            # elif Ho > Wo and Ho > 1000:
                # img = imutils.resize(img_in, height=1000)

            # # prepare the image for detection
            # (H, W) = img.shape[:2]

            # img = cv2.cvtColor(img.copy(), cv2.COLOR_BGR2RGB)
            # img = np.expand_dims(img, axis=0)

            # # perform inference and compute the bounding boxes,
            # # probabilities, and class labels
            # (boxes, scores, labels, N) = sess.run([boxesTensor, scoresTensor, 
                                                   # classesTensor, numDetections], 
                                                   # feed_dict={imageTensor: img})
            # # squeeze the lists into a single dimension
            # boxes = np.squeeze(boxes)
            # scores = np.squeeze(scores)
            # labels = np.squeeze(labels)
            # fruits = [] # [[lenX,lenY,areamm, R,G,B], ...]
            # PG = []  # [[areamm,(PX,PY)],...]
            # # loop over the bounding box predictions
            # for (box, score, label) in zip(boxes, scores, labels):
                # # if the predicted probability is less than the minimum
                # # confidence, ignore it
                # if score < min_confidence:
                    # continue
                # # scale the bounding box from the range [0, 1] to [Wo, Ho]
                # (startY, startX, endY, endX) = box
                # startX = int(startX * Wo)
                # startY = int(startY * Ho)
                # endX = int(endX * Wo)
                # endY = int(endY * Ho)
                # """# midpoint
                # tltrX = int((endX-startX)/2)+startX
                # tltrY = startY
                # #(blbrX, blbrY) = midpoint(endX, endY)
                # blbrX = tltrX
                # blbrY = endY
                # # compute the midpoint between the top-left and top-right points,
                # # followed by the midpoint between the top-righ and bottom-right
                # tlblX = startX 
                # tlblY = int((endY-startY)/2)+startY
                # #(trbrX, trbrY) = midpoint(tr, br)
                # trbrX = endX
                # trbrY = tlblY"""

                # #correction = ((tltrX/Wo)* int(cam_param[15])) + ((tlblY/Ho)* int(cam_param[16]))
                # #pixCorrected = correction + int(cam_param[7])
                # #pix2mm = int(cam_param[6]) /pixCorrected


                # label = categoryIdx[label]
                # idx = int(label["id"]) - 1
                # label = "{}: {:.2f}".format(label["name"], score)
                # cv2.rectangle(output, (startX, startY), (endX, endY),
                              # COLORS[idx], 4)
                # y = startY - 10 if startY - 10 > 10 else startY + 10
                # cv2.putText(output, label, (startX, y),
                            # cv2.FONT_HERSHEY_SIMPLEX, 0.3, COLORS[idx], 1)


    # return output  #, fruits, PG


# Funtion to take size SANTACRUZ ORANGE
def fun_orange (cimg, name_file, c_param):
    ##### PARAMETERS #######
    mm2pix = 0.54
    greenLower = (0, 0, 0)  #16,17,18
    greenUpper = (105, 220, 220)  #19,20,21
    color = ('b','g','r')
    Tmin = 10  # 29 Canny
    Tmax = 200  # 30 Canny
    height, width, _ = cimg.shape
    IMG = cimg.copy()
    tamM = 0
    ##################
    # Preprocess Image
    ##################

    hsv = cv2.cvtColor(cimg, cv2.COLOR_BGR2HSV)

    # construct a mask for the color "green", then perform
    # a series of dilations and erosions to remove any small
    # blobs left in the mask
    mask = cv2.inRange(hsv, greenLower, greenUpper)

    erosion_size = 1
    erosion_shape = cv2.MORPH_ELLIPSE
    element = cv2.getStructuringElement(erosion_shape, (2 * erosion_size + 1, 2 * erosion_size + 1),
                                        (erosion_size, erosion_size))

    #  #########  DILATE
    mask = cv2.dilate(mask, element, iterations=2)  # element= None
    # #########  ERODE
    #  mask = cv2.erode(mask, element, iterations=1)
    
    masked = cv2.bitwise_and(cimg, cimg, mask=mask)

    img = cv2.cvtColor(masked,cv2.COLOR_BGR2GRAY)
    img = cv2.GaussianBlur(img, (5, 5), 0)
    img = cv2.medianBlur(img, 5)

    cimg = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)

    greenLower2 = (100, 0, 0)  #16,17,18
    greenUpper2 = (255, 255, 255)  #19,20,21
    mask2 = cv2.inRange(hsv, greenLower2, greenUpper2)
    img2Canny = cv2.medianBlur(mask2, 5)
    cani = cv2.Canny(img, Tmin, Tmax)

    # element Erode/dileta
    erosion_size = 1
    erosion_shape = cv2.MORPH_CROSS
    element = cv2.getStructuringElement(erosion_shape, (2 * erosion_size + 1, 2 * erosion_size + 1),
                                        (erosion_size, erosion_size))
    #  #########  DILATE
    cani = cv2.dilate(cani, element, iterations=2)  # element= None

    # #########  ERODE
    cani = cv2.erode(cani, element, iterations=2)

    cnts = cv2.findContours(cani, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    contours = imutils.grab_contours(cnts)
    posible =[]
    fruitlwa=[]
    center = None
    #print(contours)
    # only proceed if at least one contour was found
    for cnt in contours:
        if ((cv2.contourArea(cnt) < 50000) and (cv2.contourArea(cnt) > 10000)):
        #if ((cv2.contourArea(cnt) < 20000) and (cv2.contourArea(cnt) > 10)):  # ALL IN
             if len(cnt)>5:   
                cv2.drawContours(img, cnt, -1, (255, 255, 255), 1)
                ((x, y), radius) = cv2.minEnclosingCircle(cnt)
                hull = cv2.convexHull(cnt)
                ellipse = cv2.fitEllipse(hull)  # OJO
                #print(ellipse) = ((x,y), (a,b), angle)
                M = cv2.moments(cnt)
                center = (int(M["m10"] / M["m00"]), int(M["m01"] / M["m00"]))
                #print(center)
                cent_color = []
                cent_color = cimg[center[1],center[0]]
                area = cv2.contourArea(cnt)
                # print(str(radius) +" Area= " +str(area))
                # only proceed if the radius meets a minimum size
                if ((cent_color[0] != 0) and (cent_color[1] != 0)and(cent_color[2] != 0) and
                    (radius <= 120.0) and (radius >= 75.0)):
                    # draw the circle and centroid on the frame
                    # cv2.circle(frame, (int(x), int(y)), int(radius),(0, 255, 255), 2)
                    x=int(ellipse[0][0])
                    y=int(ellipse[0][1])
                    a = max(ellipse[1])
                    b = min(ellipse[1])
                    a2=int(a/2)
                    b2=int(b/2)
                    pnt = np.array((x,y))
                    #cv2.circle(IMG, center, 5, (0, 0, 255), -1)
                    #cv2.ellipse(IMG, ellipse, (0, 255, 255), 2)
                    posible.append([pnt,a,b,ellipse])
    oranges = []
    j=1
    for pnt in posible:
        i=j
        flag = 0
        aux=pnt
        while (i<len(posible)):
            dist = np.linalg.norm(pnt[0]-posible[i][0])
            a_max = max(pnt[1], posible[i][1])
            b_min = min(pnt[2], posible[i][2])
            #a_max = pnt[1]+ possible[i][1]
            #print(str(dist)+" "+str(a_max))
            aux=pnt
            if ((dist <= (b_min)) and (flag ==0)):
                if a_max == pnt[1]:
                    aux=pnt
                    flag = 1
                else:
                    aux=posible[i]
                    flag = 1
            i= i+1
        j=j+1
        if flag != 1:
            oranges.append(aux)
                  
    #print(oranges)
    #print(len(posible))
    #print(len(oranges))
    num_oran = 0
    for oran in oranges:
        black_image = np.zeros((height, width, 3), np.uint8)
        num_oran = num_oran + 1
        x=oran[0][0]
        y=oran[0][1]
        a=oran[1]
        b=oran[2]
        a2=int(oran[1]/2)
        b2=int(oran[2]/2)
        rMax = round((a*mm2pix),2)
        rMin = round((b*mm2pix),2)
        area = round((rMax*rMin*3.1415),2) 
        val_text = str(rMax) +" "+str(rMin)+" " + str(area)
        # print(str(rMax) +" "+str(rMin)+" " + str(area))
        fruitlwa.append([rMax,rMin,area,0,0,0]) # convert pixels to MM
        #
        lmmask=cv2.ellipse2Poly((x,y),(a2,b2),int(ellipse[2]),0,360,1)
        # print(lmmask)
        lmmask2 = np.array(lmmask, 'int32')
        cv2.fillPoly(black_image, [lmmask2], (255,255,255))
        maskSingle= cv2.cvtColor(black_image, cv2.COLOR_BGR2GRAY);
        #cv2.imshow("Black_lmmask", maskSingle )
        #cv2.waitKey(0)
        for i,col in enumerate(color):
            histr = cv2.calcHist([IMG],[i],maskSingle,[256],[0,256])
            histr /= histr.sum()
            # print(histr)
            peak = histr.max()
            plt.plot(histr,color = col)
            plt.xlim([0,256])
            auxh = list(histr)
            bgr=auxh.index(peak)
            fruitlwa[-1][i+3] = bgr
            
        font = cv2.FONT_HERSHEY_PLAIN
        cv2.putText(IMG, str(num_oran), (x-15,y+10), font, 3, (0,0,255), 3, cv2.LINE_AA)
        cv2.putText(IMG, val_text, (x-75,y+50), font, 1, (0,0,0), 1, cv2.LINE_AA)
        cv2.ellipse(IMG, oran[3], (0, 255, 255), 2)
        
    if fruitlwa:
        largo = [larg[0] for larg in fruitlwa]
        tamM = int(sum(largo)/len(largo))
        ancho = [anch[1] for anch in fruitlwa]
        areapix = [apix[2] for apix in fruitlwa]
        erre = [er[3] for er in fruitlwa]
        ge = [g[4] for g in fruitlwa]
        be = [b[5] for b in fruitlwa]
        if os.path.exists(name_file):
            my_df = fruitlwa
            df = pd.DataFrame(my_df)
            df.to_csv(name_file, mode='a', header=False, index=False)
        else:
            my_df = {'LARGO':largo, 'ANCHO':ancho, 'AREA':areapix, 'R':erre, 'G':ge, 'B':be}
            df = pd.DataFrame(my_df)
            df.to_csv(name_file, index=False)
        
    return IMG, tamM


# Function to extract features from lemons
def fun_featurLmn(img, name_file, c_param):
    mmxpixel = int(c_param[6])/int(c_param[7])
    greenLower = (int(c_param[16]), int(c_param[17]), int(c_param[18]))  # (15, 0, 51)#16,17,18
    greenUpper = (int(c_param[19]), int(c_param[20]), int(c_param[21]))  # (109, 170, 255)#19,20,21
    minarea_pxl = int(c_param[14])  # 500  #14
    maxarea_pxl = int(c_param[15])  # 30000  #15
    color = ('b','g','r')
    num_lim = 0
    lemonlwa =[]  # [a, b, area, R, G, B]
    height, width, _ = img.shape
    # ######### MASK IN RANGE
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, greenLower, greenUpper)
    # #########  ERODE
    erosion_size = 3
    erosion_shape = cv2.MORPH_ELLIPSE
    element = cv2.getStructuringElement(erosion_shape, (2 * erosion_size + 1, 2 * erosion_size + 1),
                                        (erosion_size, erosion_size))
    mask = cv2.erode(mask, element, iterations=2)
    # #########  DILATE
    mask = cv2.dilate(mask, None, iterations=3)
    # #########  FULL HISTOGRAM
    for i,col in enumerate(color):
        histr = cv2.calcHist([img],[i],mask,[256],[0,256])
        histr /= histr.sum()
        plt.plot(histr,color = col)
        plt.xlim([0,256])
    # Naming the x-axis, y-axis and the whole graph
    plt.xlabel("Intensidad")
    plt.ylabel("% Pixels")
    plt.title("Histograma RGB")
    if os.path.exists('histogram.png'):
        os.system('rm -r histogram.png')
    plt.savefig('histogram.png')
    #plt.show()
    # #########  FIND CONTOURS
    cnts = cv2.findContours(mask.copy(), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    contours = imutils.grab_contours(cnts)
    
    #print(contours)
    # only proceed if at least one contour was found
    for cnt in contours:
        area = cv2.contourArea(cnt)
        if ((area <= maxarea_pxl) and (area >= minarea_pxl)):
            # Create new black image for mask
            black_image = np.zeros((height, width, 3), np.uint8)
            num_lim = num_lim + 1  # Update lemon #index 
            hull = cv2.convexHull(cnt)
            ellipse = cv2.fitEllipse(hull)  # OJO
            # print(ellipse) = ((x,y), (a,b), angle)
            x=int(ellipse[0][0])
            y=int(ellipse[0][1])
            a2=int(ellipse[1][0]/2)
            b2=int(ellipse[1][1]/2)
            # CONVERSION PIXEL TO MM
            a = round(((max(ellipse[1]))*mmxpixel), 2)
            b = round(((min(ellipse[1]))*mmxpixel), 2)
            areamm = round((a*b*3.1415), 2)
            lemonlwa.append([a,b,areamm,0,0,0])
            #
            lmmask=cv2.ellipse2Poly((x,y),(a2,b2),int(ellipse[2]),0,360,1)
            # print(lmmask)
            lmmask2 = np.array(lmmask, 'int32')
            cv2.fillPoly(black_image, [lmmask2], (255,255,255))
            maskSingle= cv2.cvtColor(black_image, cv2.COLOR_BGR2GRAY);
            #cv2.imshow("Black_lmmask", maskSingle )
            #cv2.waitKey(0)
        
            for i,col in enumerate(color):
                histr = cv2.calcHist([img],[i],maskSingle,[256],[0,256])
                histr /= histr.sum()
                # print(histr)
                peak = histr.max()
                plt.plot(histr,color = col)
                plt.xlim([0,256])
                auxh = list(histr)
                bgr=auxh.index(peak)
                lemonlwa[-1][i+3] = bgr
                #print(auxh.index(peak))
            # only proceed if the radius meets a minimum size
            if b >= 10:
                # draw num_lim and ellipse on the frame
                font = cv2.FONT_HERSHEY_PLAIN
                cv2.putText(img, str(num_lim), (x-20,y+15), font, 3, (0,0,255), 3, cv2.LINE_AA)
                cv2.ellipse(img, ellipse, (0, 255, 255), 2)

    largo = [larg[0] for larg in lemonlwa]
    tamM = int(sum(largo)/len(largo))
    ancho = [anch[1] for anch in lemonlwa]
    areapix = [apix[2] for apix in lemonlwa]
    erre = [er[3] for er in lemonlwa]
    ge = [g[4] for g in lemonlwa]
    be = [b[5] for b in lemonlwa]
    if os.path.exists(name_file):
        my_df = lemonlwa
        df = pd.DataFrame(my_df)
        df.to_csv(name_file, mode='a', header=False, index=False)
    else:
        my_df = {'LARGO':largo, 'ANCHO':ancho, 'AREA':areapix, 'R':erre, 'G':ge, 'B':be}
        df = pd.DataFrame(my_df)
        df.to_csv(name_file, index=False)
    
    #  show the frame to our screen
    # cv2.imshow("Frame", frame)
    # cv2.waitKey(0)
    return img, tamM


# Function to extract features from Buttons (lemons or oranges)
def fun_featurBtn(imgO, name_file, c_param):
    imgBC=imgO
    mmxpixel = 0.274 # float(c_param[22])
    minl_pxl = int(c_param[23]) # 17
    maxl_pxl = int(c_param[24]) # 102
    # Crop Function
    hUp = int(c_param[25]) #0 # 25
    hDown = int(c_param[26]) #0 # 26
    wLeft = int(c_param[27]) # 450 # 27
    wRight = int(c_param[28]) # 300 # 28
    CTmin = int(c_param[29]) #10  # 29 Canny
    CTmax = int(c_param[30]) # 200  # 30 Canny
    
    color = ('b','g','r')
    num_lim = 0
    lemonlwa =[]  # [a, b, area, R, G, B]
    height, width, _ = imgO.shape
    imgCrop = imgBC[hUp:(height - hDown), wLeft: (width - wRight)].copy()
    # Create new black image
    height2, width2, _ = imgCrop.shape
    black_image = np.zeros((height2, width2, 3), np.uint8)

    """# #########  FULL HISTOGRAM
    for i,col in enumerate(color):
        histr = cv2.calcHist([img],[i],mask,[256],[0,256])
        histr /= histr.sum()
        plt.plot(histr,color = col)
        plt.xlim([0,256])
    # Naming the x-axis, y-axis and the whole graph
    plt.xlabel("Intensidad")
    plt.ylabel("% Pixels")
    plt.title("Histograma RGB")
    if os.path.exists('histogram.png'):
        os.system('rm -r histogram.png')
    plt.savefig('histogram.png')
    #plt.show()"""
    gray = cv2.cvtColor(imgCrop, cv2.COLOR_BGR2GRAY)
    blurred = cv2.GaussianBlur(gray, (5,5), 0)
    cani = cv2.Canny(blurred, CTmin, CTmax)
    # #########  FIND CONTOURS
    cnts = cv2.findContours(cani, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    contours = imutils.grab_contours(cnts)
    
    #print(contours)
    for cnt in contours:
        if len(cnt)> 5:
            hull = cv2.convexHull(cnt)
            ellipse = cv2.fitEllipse(hull)  # OJO
            # print(ellipse) = ((x,y), (a,b), angle)
            x=int(ellipse[0][0])
            y=int(ellipse[0][1])
            a2=int(ellipse[1][0]/2)
            b2=int(ellipse[1][1]/2)
            # CONVERSION PIXEL TO MM
            a = max(ellipse[1])
            b = min(ellipse[1])
            if ((a <= maxl_pxl) and (b >= minl_pxl)):
                # Create new black image for mask
                black_image = np.zeros((height2, width2, 3), np.uint8)
                num_lim = num_lim + 1  # Update lemon #index 
                rMax = round((a*mmxpixel),2)
                rMin = round((b*mmxpixel),2)
                areamm = rMax*rMin*3.1415
                lemonlwa.append([a*mmxpixel,b*mmxpixel,areamm,0,0,0])
                #
                lmmask=cv2.ellipse2Poly((x,y),(a2,b2),int(ellipse[2]),0,360,1)
                # print(lmmask)
                lmmask2 = np.array(lmmask, 'int32')
                cv2.fillPoly(black_image, [lmmask2], (255,255,255))
                maskSingle= cv2.cvtColor(black_image, cv2.COLOR_BGR2GRAY);
                #cv2.imshow("Black_lmmask", maskSingle )
                #cv2.waitKey(0)
            
                for i,col in enumerate(color):
                    histr = cv2.calcHist([imgCrop],[i],maskSingle,[256],[0,256])
                    histr /= histr.sum()
                    # print(histr)
                    peak = histr.max()
                    plt.plot(histr,color = col)
                    plt.xlim([0,256])
                    auxh = list(histr)
                    bgr=auxh.index(peak)
                    lemonlwa[-1][i+3] = bgr
                    #print(auxh.index(peak))
                # only proceed if the radius meets a minimum size
                # if b >= 10:
                # draw num_lim and ellipse on the frame
                font = cv2.FONT_HERSHEY_PLAIN
                cv2.putText(imgCrop, str(num_lim), (x-20,y+15), font, 3, (0,0,255), 3, cv2.LINE_AA)
                cv2.ellipse(imgCrop, ellipse, (0, 255, 255), 2)

    largo = [larg[0] for larg in lemonlwa]
    # tamM = int(sum(largo)/len(largo))
    tamM = 0
    ancho = [anch[1] for anch in lemonlwa]
    areapix = [apix[2] for apix in lemonlwa]
    erre = [er[3] for er in lemonlwa]
    ge = [g[4] for g in lemonlwa]
    be = [b[5] for b in lemonlwa]
    if os.path.exists(name_file):
        my_df = lemonlwa
        df = pd.DataFrame(my_df)
        df.to_csv(name_file,encoding='utf_8_sig', mode='a', header=False, index=False)
    else:
        my_df = {'LARGO':largo, 'ANCHO':ancho, 'AREA':areapix, 'R':erre, 'G':ge, 'B':be}
        df = pd.DataFrame(my_df)
        df.to_csv(name_file,encoding='utf_8_sig', index=False)
    
    #  show the frame to our screen
    # cv2.imshow("Frame", frame)
    # cv2.waitKey(0)
    return imgCrop, tamM



# Function to extract features from Buttons (lemons or oranges)
def fun_featurBtn2(imgO, name_file, c_param):
    imgtoCrop = imgO.copy()
    hUp = 0
    hDown = 0
    wLeft = 300
    wRight = 300
    height, width, _ = imgtoCrop.shape
    img = imgtoCrop[hUp:(height - hDown), wLeft: (width - wRight)].copy()
    height, width, _ = img.shape
    mmxpixel = 0.565 #0.274
    minarea_pxl = 5  #int(c_param[14])  # 500  #14
    maxarea_pxl = 30000  #int(c_param[15])  # 30000  #15
    color = ('b','g','r')
    greenLower=(0, 0, 0)
    greenUpper=(116, 255, 255)
    num_lim = 0
    lemonlwa =[]  # [a, b, area, R, G, B]
    
    
    # #########  MASK IN RANGE
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, greenLower, greenUpper)
    # #########  ERODE
    erosion_size = 3
    erosion_shape = cv2.MORPH_ELLIPSE
    element = cv2.getStructuringElement(erosion_shape, (2 * erosion_size + 1, 2 * erosion_size + 1),
                                        (erosion_size, erosion_size))
    mask = cv2.erode(mask, element, iterations=1)
    # #########  DILATE
    mask = cv2.dilate(mask, element, iterations=1)
    # #########  FULL HISTOGRAM
    for i,col in enumerate(color):
        histr = cv2.calcHist([img],[i],mask,[256],[0,256])
        histr /= histr.sum()
        plt.plot(histr,color = col)
        plt.xlim([0,256])
    # Naming the x-axis, y-axis and the whole graph
    plt.xlabel("Intensidad")
    plt.ylabel("% Pixels")
    plt.title("Histograma RGB")
    if os.path.exists('histogram.png'):
        os.system('rm -r histogram.png')
    plt.savefig('histogram.png')
    #plt.show()
    # #########  FIND CONTOURS
    cnts = cv2.findContours(mask.copy(), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    contours = imutils.grab_contours(cnts)
    
    #print(contours)
    # only proceed if at least one contour was found
    for cnt in contours:
        area = cv2.contourArea(cnt)
        if ((area <= maxarea_pxl) and (area >= minarea_pxl)):
            # Create new black image for mask
            black_image = np.zeros((height, width, 3), np.uint8)
            num_lim = num_lim + 1  # Update lemon #index 
            hull = cv2.convexHull(cnt)
            ellipse = cv2.fitEllipse(hull)  # OJO
            # print(ellipse) = ((x,y), (a,b), angle)
            x=int(ellipse[0][0])
            y=int(ellipse[0][1])
            a2=int(ellipse[1][0]/2)
            b2=int(ellipse[1][1]/2)
            # CONVERSION PIXEL TO MM
            a = (max(ellipse[1]))*mmxpixel
            b = (min(ellipse[1]))*mmxpixel
            areamm = area*mmxpixel
            lemonlwa.append([a,b,areamm,0,0,0])
            #
            lmmask=cv2.ellipse2Poly((x,y),(a2,b2),int(ellipse[2]),0,360,1)
            # print(lmmask)
            lmmask2 = np.array(lmmask, 'int32')
            cv2.fillPoly(black_image, [lmmask2], (255,255,255))
            maskSingle= cv2.cvtColor(black_image, cv2.COLOR_BGR2GRAY);
            #cv2.imshow("Black_lmmask", maskSingle )
            #cv2.waitKey(0)
        
            for i,col in enumerate(color):
                histr = cv2.calcHist([img],[i],maskSingle,[256],[0,256])
                histr /= histr.sum()
                # print(histr)
                peak = histr.max()
                plt.plot(histr,color = col)
                plt.xlim([0,256])
                auxh = list(histr)
                bgr=auxh.index(peak)
                lemonlwa[-1][i+3] = bgr
                #print(auxh.index(peak))
            # only proceed if the radius meets a minimum size
            # if b >= 10:
            # draw num_lim and ellipse on the frame
            font = cv2.FONT_HERSHEY_PLAIN
            cv2.putText(img, str(num_lim), (x-20,y+15), font, 3, (0,0,255), 3, cv2.LINE_AA)
            cv2.ellipse(img, ellipse, (0, 255, 255), 2)

    largo = [larg[0] for larg in lemonlwa]
    tamM = int(sum(largo)/len(largo))
    ancho = [anch[1] for anch in lemonlwa]
    areapix = [apix[2] for apix in lemonlwa]
    erre = [er[3] for er in lemonlwa]
    ge = [g[4] for g in lemonlwa]
    be = [b[5] for b in lemonlwa]
    if os.path.exists(name_file):
        my_df = lemonlwa
        df = pd.DataFrame(my_df)
        df.to_csv(name_file, mode='a', header=False, index=False)
    else:
        my_df = {'LARGO':largo, 'ANCHO':ancho, 'AREA':areapix, 'R':erre, 'G':ge, 'B':be}
        df = pd.DataFrame(my_df)
        df.to_csv(name_file, index=False)
    
    #  show the frame to our screen
    # cv2.imshow("Frame", frame)
    # cv2.waitKey(0)
    return img, tamM


# Function to extract features from Buttons (lemons or oranges)
def fun_featurMand(imgO, name_file, c_param):
    imgtoCrop = imgO.copy()
    hUp = 0
    hDown = 0
    wLeft = 30
    wRight = 30
    height, width, _ = imgtoCrop.shape
    img = imgtoCrop[hUp:(height - hDown), wLeft: (width - wRight)].copy()
    height, width, _ = img.shape
    mmxpixel =0.274 #0.565 #0.274
    minarea_pxl = 25  #int(c_param[14])  # 500  #14
    maxarea_pxl = 300  #int(c_param[15])  # 30000  #15
    color = ('b','g','r')
    greenLower=(0, 0, 0)
    greenUpper=(90, 255, 255)
    num_lim = 0
    lemonlwa =[]  # [a, b, area, R, G, B]
    
    
    # #########  MASK IN RANGE
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, greenLower, greenUpper)
    # #########  ERODE
    erosion_size = 3
    erosion_shape = cv2.MORPH_ELLIPSE
    element = cv2.getStructuringElement(erosion_shape, (2 * erosion_size + 1, 2 * erosion_size + 1),
                                        (erosion_size, erosion_size))
    mask = cv2.erode(mask, element, iterations=1)
    # #########  DILATE
    mask = cv2.dilate(mask, element, iterations=1)
    # #########  FULL HISTOGRAM
    for i,col in enumerate(color):
        histr = cv2.calcHist([img],[i],mask,[256],[0,256])
        histr /= histr.sum()
        plt.plot(histr,color = col)
        plt.xlim([0,256])
    # Naming the x-axis, y-axis and the whole graph
    plt.xlabel("Intensidad")
    plt.ylabel("% Pixels")
    plt.title("Histograma RGB")
    if os.path.exists('histogram.png'):
        os.system('rm -r histogram.png')
    plt.savefig('histogram.png')
    #plt.show()
    # #########  FIND CONTOURS
    cnts = cv2.findContours(mask.copy(), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    contours = imutils.grab_contours(cnts)
    
    #print(contours)
    # only proceed if at least one contour was found
    for cnt in contours:
        area = cv2.contourArea(cnt)
        if ((area <= maxarea_pxl) and (area >= minarea_pxl)):
            # Create new black image for mask
            black_image = np.zeros((height, width, 3), np.uint8)
            num_lim = num_lim + 1  # Update lemon #index 
            hull = cv2.convexHull(cnt)
            ellipse = cv2.fitEllipse(hull)  # OJO
            # print(ellipse) = ((x,y), (a,b), angle)
            x=int(ellipse[0][0])
            y=int(ellipse[0][1])
            a2=int(ellipse[1][0]/2)
            b2=int(ellipse[1][1]/2)
            # CONVERSION PIXEL TO MM
            a = (max(ellipse[1]))*mmxpixel
            b = (min(ellipse[1]))*mmxpixel
            areamm = area*mmxpixel
            lemonlwa.append([a,b,areamm,0,0,0])
            #
            lmmask=cv2.ellipse2Poly((x,y),(a2,b2),int(ellipse[2]),0,360,1)
            # print(lmmask)
            lmmask2 = np.array(lmmask, 'int32')
            cv2.fillPoly(black_image, [lmmask2], (255,255,255))
            maskSingle= cv2.cvtColor(black_image, cv2.COLOR_BGR2GRAY);
            #cv2.imshow("Black_lmmask", maskSingle )
            #cv2.waitKey(0)
        
            for i,col in enumerate(color):
                histr = cv2.calcHist([img],[i],maskSingle,[256],[0,256])
                histr /= histr.sum()
                # print(histr)
                peak = histr.max()
                plt.plot(histr,color = col)
                plt.xlim([0,256])
                auxh = list(histr)
                bgr=auxh.index(peak)
                lemonlwa[-1][i+3] = bgr
                #print(auxh.index(peak))
            # only proceed if the radius meets a minimum size
            # if b >= 10:
            # draw num_lim and ellipse on the frame
            font = cv2.FONT_HERSHEY_PLAIN
            cv2.putText(img, str(num_lim), (x-20,y+15), font, 3, (0,0,255), 3, cv2.LINE_AA)
            cv2.ellipse(img, ellipse, (0, 255, 255), 2)

    largo = [larg[0] for larg in lemonlwa]
    tamM = int(sum(largo)/len(largo))
    ancho = [anch[1] for anch in lemonlwa]
    areapix = [apix[2] for apix in lemonlwa]
    erre = [er[3] for er in lemonlwa]
    ge = [g[4] for g in lemonlwa]
    be = [b[5] for b in lemonlwa]
    if os.path.exists(name_file):
        my_df = lemonlwa
        df = pd.DataFrame(my_df)
        df.to_csv(name_file, mode='a', header=False, index=False)
    else:
        my_df = {'LARGO':largo, 'ANCHO':ancho, 'AREA':areapix, 'R':erre, 'G':ge, 'B':be}
        df = pd.DataFrame(my_df)
        df.to_csv(name_file, index=False)
    
    #  show the frame to our screen
    # cv2.imshow("Frame", frame)
    # cv2.waitKey(0)
    return img, tamM



# Function to detect the vegetables (computer vision) and return position to grasp them
def fun_detectLmn(img):

    COLOR = [255, 255, 255]
    img = cv2.copyMakeBorder(img, 5, 5, 5, 5, cv2.BORDER_CONSTANT, value=COLOR)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    gray_blur = cv2.bilateralFilter(gray, 15, 150, 150)  # eliminate more noise that we have in the image
    gray_blur = cv2.GaussianBlur(gray_blur, (15, 15), 0)  # eliminate the noise that we have in the image

    # Adaptive Thresholding
    thresh = cv2.adaptiveThreshold(gray_blur, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 11, 1)
    kernel = np.ones((3, 3), np.uint8)
    # Closing operation: operation of erosion (close borders of vegetable)
    closing = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, kernel, iterations=2)
    cont_img = closing.copy()

    #cv2.imshow('contornos', cont_img)
    #cv2.waitKey()

    contours, hierarchy = cv2.findContours(cont_img, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)[-2:] #[-2] Modification 3.0+ OpenCV function

    #print(contours)
    lemonLenght = 0
    lemonWidth = 0
    numLemon = len(contours)
    for cnt in contours:
        if len(cnt) < 10:
            continue
        rect = cv2.minAreaRect(cnt)  # bounding rectangle
        h = int(rect[1][0])
        w = int(rect[1][1])
        a = max(h, w)  # height of the rectangle
        b = min(h, w)  # width of the rectangle
        cX = int(rect[0][0])  # center point X
        cY = int(rect[0][1])  # center point Y
        color = img[cY, cX]
        #if (a < 400): #and (b > 80) or (color[2] > (color[1] + 20)):
        """if(b < 100):
            continue
        if(abs(color[2] - color[1]) < 20):
            continue"""
        lemonLenght = a
        lemonWidth = b
        box = cv2.boxPoints(rect)
        box = np.int0(box)
        cv2.drawContours(img, [box], 0, (255, 0, 255), 5)

    return img, numLemon, lemonLenght, lemonWidth


# Function to find Lemons into a image
def fun_findLmn (img):
    numLemon = 0
    img1 = cv2.cvtColor(img,cv2.COLOR_BGR2GRAY)
    img1 = cv2.medianBlur(img1,1)
    # cv2.imshow("Blur",img1)
    # cimg = cv2.cvtColor(img,cv2.COLOR_GRAY2BGR)
    circles=cv2.HoughCircles(img1,cv2.HOUGH_GRADIENT,1, 30, np.array([]), 80, 20, 3, 50)

    circles = np.uint16(np.around(circles))
    numLemon = circles.shape[1]
    if 1 <= numLemon <= 255:
        for i in circles[0,:]:

            cv2.circle(img,(i[0],i[1]),i[2],(0,255,0),2)

        font = cv2.FONT_HERSHEY_SIMPLEX
        cv2.putText(img,str(circles.shape[1])+' lemons detected',(10,50), font, 0.8,(255,255,255),2,cv2.LINE_AA)

    return img, numLemon

def fun_blackdotsLmn (img):
    gray_img = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    binary_img = cv2.adaptiveThreshold(gray_img, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                       cv2.THRESH_BINARY_INV, 131, 15)

    _, _, boxes, _ = cv2.connectedComponentsWithStats(binary_img)
    # first box is the background
    boxes = boxes[1:]
    filtered_boxes = []
    for x,y,w,h,pixels in boxes:
        if pixels < 10000 and h < 200 and w < 200 and h > 10 and w > 10:
            filtered_boxes.append((x,y,w,h))

    for x,y,w,h in filtered_boxes:
        cv2.rectangle(img, (x,y), (x+w,y+h), (0,0,255),2)

    return img

#EOF
