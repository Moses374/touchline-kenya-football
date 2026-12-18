"""Sample the provided broadcast with a football-specific ONNX detector."""
import argparse
import json
from pathlib import Path
import time
import cv2
import numpy as np
import onnxruntime as ort

def options():
    parser = argparse.ArgumentParser()
    parser.add_argument("video", type=Path)
    parser.add_argument("weights", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--rate", type=float, default=1.0)
    parser.add_argument("--start", type=float, default=0)
    parser.add_argument("--end", type=float)
    return parser.parse_args()

def detections(frame, model):
    height, width = frame.shape[:2]
    ratio = min(640 / width, 640 / height)
    resized = cv2.resize(frame, (round(width * ratio), round(height * ratio)))
    xpad = (640 - resized.shape[1]) // 2
    ypad = (640 - resized.shape[0]) // 2
    picture = np.full((640,640,3),114,np.uint8)
    picture[ypad:ypad+resized.shape[0], xpad:xpad+resized.shape[1]] = resized
    value = np.ascontiguousarray(picture[:,:,::-1].transpose(2,0,1)[None],dtype=np.float32) / 255
    raw = model[0].run(None,{model[1]:value})[0][0]
    if raw.shape[0] == 8 or raw.shape[1] == 8:
        raw = raw.T if raw.shape[0] == 8 else raw
        scores = raw[:,4:].max(1)
        classes = raw[:,4:].argmax(1)
        xywh = raw[:,:4].copy()
        xywh[:,:2] -= xywh[:,2:]/2
        boxes = xywh
    elif raw.shape[1] == 6:
        boxes = raw[:,:4].copy()
        boxes[:,2:] -= boxes[:,:2]
        scores, classes = raw[:,4], raw[:,5].astype(int)
    else:
        raise ValueError(f"Unsupported detector output {raw.shape}")
    hsv = cv2.cvtColor(frame,cv2.COLOR_BGR2HSV)
    turf = ((hsv[:,:,0]>=22)&(hsv[:,:,0]<=98)&(hsv[:,:,1]>=34)&(hsv[:,:,2]>=31))
    grass = float(turf.mean())
    found = []
    for klass in (0,1,2):
        threshold = .20 if klass==0 else .36
        ids = np.where((scores>=threshold)&(classes==klass))[0]
        if not len(ids):
            continue
        kept = cv2.dnn.NMSBoxes(boxes[ids].tolist(),scores[ids].tolist(),threshold,.45)
        for i in np.asarray(kept).reshape(-1):
            index = ids[int(i)]
            x,y,w,h = boxes[index]
            x,y,w,h=(x-xpad)/ratio,(y-ypad)/ratio,w/ratio,h/ratio
            xc,yc = x+w/2,y+h/2
            if not 0<=xc<width or not 0<=yc<height:
                continue
            item = [int(klass),*[round(float(a),1) for a in (x,y,w,h)], round(float(scores[index]),3)]
            if klass in (1,2):
                x1,x2=max(0,int(x+w*.21)), min(width,int(x+w*.79)+1)
                y1,y2=max(0,int(y+h*.19)), min(height,int(y+h*.52)+1)
                shirt = hsv[y1:y2,x1:x2].reshape(-1,3)
                if len(shirt):
                    # Hue/color shares preserve mixed jerseys better than a single sample.
                    H,S,V=shirt.T
                    groups = [(S<57)&(V>115),(H>=34)&(H<99)&(S>=70),(H>=92)&(H<133)&(S>=70),((H<17)|(H>165))&(S>=85),(H>=17)&(H<37)&(S>=85),V<72]
                    item.extend(round(float(mask.mean()),2) for mask in groups)
                else:
                    item.extend([0.0]*6)
            found.append(item)
    return grass, found

def main():
    args=options()
    cv2.setNumThreads(1)
    session_opts=ort.SessionOptions()
    session_opts.intra_op_num_threads=5
    session=ort.InferenceSession(str(args.weights),sess_options=session_opts,providers=["CPUExecutionProvider"])
    attrs=session.get_modelmeta().custom_metadata_map
    print(attrs.get("names"),session.get_inputs()[0].shape, flush=True)
    model=(session,session.get_inputs()[0].name)
    cap=cv2.VideoCapture(str(args.video))
    if not cap.isOpened():
        raise RuntimeError("Could not read broadcast")
    fps=cap.get(cv2.CAP_PROP_FPS)
    frame_i=round(args.start*fps)
    cap.set(cv2.CAP_PROP_POS_FRAMES,frame_i)
    sampled=0
    then=time.monotonic()
    with args.output.open("w",encoding="utf-8") as output:
        while args.end is None or frame_i/fps<args.end:
            if not cap.grab():
                break
            target=round((args.start+sampled/args.rate)*fps)
            if frame_i>=target:
                ok, frame = cap.retrieve()
                if not ok:
                    break
                grass, found = detections(frame,model)
                output.write(json.dumps([round(frame_i/fps,3),round(grass,3),found],separators=(",",":"))+"\n")
                sampled+=1
                if sampled%180==0:
                    output.flush()
                    print(f"{sampled} samples; {frame_i/fps:.0f}s into source; {time.monotonic()-then:.0f}s elapsed",flush=True)
            frame_i+=1
    cap.release()
    print(f"{sampled} samples",flush=True)
if __name__=="__main__":
    main()

