FAST_SAM_CHECKPOINT_PATH = f"FastSAM/weights/FastSAM.pt"
SAM_SAM_CHECKPOINT_PATH = f"FastSAM/weights/sam_vit_h_4b8939.pth"

# IMPORTS
import os
import cv2
import torch
#import roboflow
import base64

# import supervision as sv
import numpy as np

#from roboflow import Roboflow
from FastSAM.fastsam import FastSAM, FastSAMPrompt
#from segment_anything import sam_model_registry, SamAutomaticMaskGenerator, SamPredictor

#IMAGE_PATH = f"FastSAM/images/mandarina.png"
IMAGE_PATH = f"L0.jpg"
# DEVICE = torch.device('cuda:0' if torch.cuda.is_available() else 'cpu')
# DEVICE = 'gpu' # 42.6 ms
DEVICE = 'cpu'  # 560.1 ms
# print(DEVICE)

def fun_get_mask():   
    # LOAD FastSAM
    fast_sam = FastSAM(FAST_SAM_CHECKPOINT_PATH)

    results = fast_sam(
        source=IMAGE_PATH,
        device=DEVICE,
        retina_masks=True,
        imgsz=1024,
        conf=0.5,
        iou=0.6,
        verbose=False)  # Added Verbose = False
    
    prompt_process = FastSAMPrompt(IMAGE_PATH, results, device=DEVICE)
    masks = prompt_process.everything_prompt()
    # print(len(masks))
    return masks

def fun_masks_to_contour(masks):
    # NOTE: prompt_process.everything_prompt returns torch.Tensor
    image = cv2.imread(IMAGE_PATH)
    for mask in masks:
        mask_origin = mask.cpu().numpy().astype(bool)
        # print(masks_origin)
        contours, _ = cv2.findContours(mask_origin.astype(np.uint8), 
                                        cv2.RETR_TREE, 
                                        cv2.CHAIN_APPROX_SIMPLE)
        #print(contours)
        ####
        # # Calculate the convex hull of the contour
        # convex_hull = cv2.convexHull(contours[0])

        # # Initialize minimum distance as a large value
        # min_distance = float('inf')

        # # Calculate minimum distance
        # for i in range(len(convex_hull)):
        #     for j in range(i + 1, len(convex_hull)):
        #         dist = np.linalg.norm(convex_hull[i] - convex_hull[j])
        #         if dist < min_distance:
        #             min_distance = dist

        # # Display the minimum distance
        # print("Minimum Distance Inside Polygon:", min_distance)

        # Optionally, draw the polygon, convex hull, and minimum distance on the original image
        cv2.drawContours(image, contours, -1, (0, 255, 0), 2)
        #cv2.drawContours(image, convex_hull, -1, (0, 0, 255), 2)
        #cv2.putText(image, f"Min Dist: {min_distance:.2f}", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
    cv2.imshow('Polygon Analysis', image)
    cv2.waitKey(0)
    cv2.destroyAllWindows()

# # LOAD FastSAM
# fast_sam = FastSAM(FAST_SAM_CHECKPOINT_PATH)

# """
# FastSAM =>> INFERENCE
#     retina_masks=True determines whether the model uses retina masks for generating segmentation masks.
#     imgsz=1024 sets the input image size to 1024x1024 pixels for processing by the model.
#     conf=0.4 sets the minimum confidence threshold for object detection.
#     iou=0.9 sets the minimum intersection over union threshold for non-maximum suppression to filter out duplicate detections.
# """
# results = fast_sam(
#     source=IMAGE_PATH,
#     device=DEVICE,
#     retina_masks=True,
#     imgsz=1024,
#     conf=0.5,
#     iou=0.6)
# prompt_process = FastSAMPrompt(IMAGE_PATH, results, device=DEVICE)
# masks = prompt_process.everything_prompt()

ALL_MASK = fun_get_mask()

fun_masks_to_contour(ALL_MASK)
