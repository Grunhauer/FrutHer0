#!/usr/bin/env python3
#**********************************************************************
#**********************************************************************
# Program: TEST_CAM.py
# Info: Script to test camera on minimal GUI with AI models
# Author: Juan H. Mañas Méndez
# Email: grunhauer@hotmail.es
# Date: March 2026
# Version: v1
#**********************************************************************
#**********************************************************************
import sys
import cv2
from PyQt5.QtWidgets import QApplication, QMainWindow, QLabel
from PyQt5.QtCore import QTimer
from PyQt5.QtGui import QImage, QPixmap
from ultralytics import YOLO
import MySQLdb

class EdgeApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("TEST_CAM AI")
        self.setGeometry(100, 100, 800, 600)
        
        # Label para mostrar video
        self.label = QLabel(self)
        self.label.resize(640, 480)
        
        # Conexión a BD
        # self.db = MySQLdb.connect(
            # host="localhost",
            # user="edge_user",
            # passwd="Password123",
            # db="edge_db"
        # )
        
        # Modelo YOLO
        self.model = YOLO("yolov8n.pt")  # << Modelo de PRUEBA
        
        # Cámara
        self.cap = cv2.VideoCapture(0)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        
        # Timer para actualizar frames
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_frame)
        self.timer.start(30)  # ~33 FPS
        
    def update_frame(self):
        ret, frame = self.cap.read()
        if not ret:
            return
        
        # Inferencia YOLO
        results = self.model(frame, verbose=False)
        annotated = results[0].plot()
        
        # Convertir a Qt
        h, w, ch = annotated.shape
        bytes_per_line = ch * w
        qt_image = QImage(annotated.data, w, h, bytes_per_line, QImage.Format_RGB888).rgbSwapped()
        self.label.setPixmap(QPixmap.fromImage(qt_image))
        
    def closeEvent(self, event):
        self.cap.release()
        #self.db.close()
        event.accept()

if __name__ == '__main__':
    app = QApplication(sys.argv)
    window = EdgeApp()
    window.show()
    sys.exit(app.exec_())
