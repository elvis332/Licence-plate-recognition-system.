"""Optional local ONNX adapter for offline tracking experiments only.

Model contract: RGB float32 NCHW, stretched square input, values 0..1;
post-NMS output [N,6] or [1,N,6]: normalized x1,y1,x2,y2,score,class_id.
Not a universal YOLO adapter. Only IT-approved, compatible local models.
"""
from pathlib import Path
import math
import cv2
import numpy as np
from ..trajectory import validate_box

def decode_rows(output, class_ids, threshold=.6):
    rows=np.asarray(output)
    if rows.ndim==3 and rows.shape[0]==1:
        rows=rows[0]
    if rows.ndim!=2 or rows.shape[1]!=6 or len(rows)>10000:
        raise ValueError("Unexpected detector output; expected post-NMS rows with six fields")
    boxes=[]
    for row in rows:
        if not np.isfinite(row).all():
            raise ValueError("Nonfinite detector output")
        score,cls=float(row[4]),float(row[5])
        if not 0<=score<=1 or cls<0 or not cls.is_integer():
            raise ValueError("Invalid detector score or class")
        if int(cls) in class_ids and score>=threshold:
            boxes.append(validate_box(tuple(float(v) for v in row[:4])))
    if len(boxes)>100:
        raise ValueError("Too many qualifying boxes")
    return boxes

class LocalVehicleDetector:
    def __init__(self,model:Path,class_ids,input_size=640,threshold=.6):
        model=model.resolve()
        if not model.is_file() or model.suffix.lower()!=".onnx":
            raise ValueError("Provide an approved local ONNX file")
        if not 128<=input_size<=1280 or not 0<threshold<=1 or not class_ids:
            raise ValueError("Invalid detector configuration")
        self.net=cv2.dnn.readNetFromONNX(str(model))
        self.class_ids=set(class_ids)
        self.input_size=input_size
        self.threshold=threshold

    def detect(self,frame):
        blob=cv2.dnn.blobFromImage(frame,1/255.,(self.input_size,self.input_size),
                                  swapRB=True,crop=False)
        self.net.setInput(blob)
        return decode_rows(self.net.forward(),self.class_ids,self.threshold)
