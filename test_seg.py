import cv2
import numpy as np
from preprocessing.image_enhancement import preprocess_pipeline

def test_segmentation(image_path):
    print(f"Testing {image_path}")
    binary_image = preprocess_pipeline(image_path)
    
    inverted_binary = cv2.bitwise_not(binary_image)
    
    h, w = binary_image.shape
    kernel_length = max(50, w // 10) # 10% of image width
    horizontal_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (kernel_length, max(2, h // 100)))
    dilated = cv2.dilate(inverted_binary, horizontal_kernel, iterations=2)
    
    contours, _ = cv2.findContours(dilated, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    
    lines_bboxes = []
    min_area = 0.005 * h * w  # 0.5% of image area
    for cnt in contours:
        x, y, rw, rh = cv2.boundingRect(cnt)
        bbox_area = rw * rh
        if bbox_area > min_area and rh < h * 0.5 and rw > w * 0.1:
            lines_bboxes.append((y, x, y+rh, x+rw, bbox_area))
            print(f"Accepted Contour: y={y}, x={x}, w={rw}, h={rh}, area={bbox_area}")
        else:
            # uncomment to see skipped contours
            # print(f"Skipped Contour: w={rw}, h={rh}, area={area} < {min_area}")
            pass
            
    lines_bboxes.sort(key=lambda bbox: bbox[0])
    print(f"Detected {len(lines_bboxes)} text lines.")

if __name__ == '__main__':
    import os
    uploads = os.listdir("uploads")
    if uploads:
        test_segmentation("uploads/" + uploads[-1])
