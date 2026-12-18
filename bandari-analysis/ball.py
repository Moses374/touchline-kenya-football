"""Run the dedicated small-ball model at the same source times as player detection."""
import argparse
import json
import math
from pathlib import Path
import time
import cv2
import numpy as np
import onnxruntime as ort

def run(args):
    cv2.setNumThreads(1)
    opts=ort.SessionOptions()
    opts.intra_op_num_threads=3
    session=ort.InferenceSession(str(args.weights),sess_options=opts,providers=["CPUExecutionProvider"])
    inp=session.get_inputs()[0]
    size=inp.shape[2] if isinstance(inp.shape[2],int) else 1280
    video=cv2.VideoCapture(str(args.video))
    if not video.isOpened():
        raise RuntimeError("Unable to decode match")
    fps=video.get(cv2.CAP_PROP_FPS)
    first=round(args.start*fps)
    video.set(cv2.CAP_PROP_POS_FRAMES,first)
    count=0
    idx=first
    then=time.monotonic()
    with args.output.open("w",encoding="utf-8",buffering=1) as out:
        while idx/fps<args.end and video.grab():
            if idx>=round((args.start+count/args.rate)*fps):
                ok,frame=video.retrieve()
                if not ok:
                    break
                hh,ww=frame.shape[:2]
                hsv=cv2.cvtColor(frame,cv2.COLOR_BGR2HSV)
                grass=(hsv[:,:,0]>=24)&(hsv[:,:,0]<=100)&(hsv[:,:,1]>=36)&(hsv[:,:,2]>=36)
                found=[]
                if grass.mean()>=.37:
                    image=cv2.resize(frame,(size,size))
                    tensor=np.ascontiguousarray(image[:,:,::-1].transpose(2,0,1)[None],dtype=np.float32)/255
                    raw=session.run(None,{inp.name:tensor})[0][0]
                    if raw.shape[0]==5:
                        raw=raw.T
                    assert raw.shape[1]==5,raw.shape
                    for i in np.argsort(raw[:,4])[-12:][::-1]:
                        x,y,w,h,score=raw[i]
                        x,y,w,h=(x*ww/size,y*hh/size,w*ww/size,h*hh/size)
                        if score<.095 or not (2<x<ww-2 and 12<y<hh-3 and 1<w<18 and 1<h<20):
                            continue
                        if x>ww*.80 and y>hh*.82:
                            continue
                        if any(math.hypot(x-a[1]-a[3]/2,y-a[2]-a[4]/2)<5 for a in found):
                            continue
                        found.append([0,round(float(x-w/2),1),round(float(y-h/2),1),round(float(w),1),round(float(h),1),round(float(score),3)])
                        if len(found)==3:
                            break
                out.write(json.dumps([round(idx/fps,3),found],separators=(",",":"))+"\n")
                count+=1
                if count%120==0:
                    print(f"{count} ball samples; {idx/fps:.0f}s into source; {time.monotonic()-then:.0f}s elapsed",flush=True)
            idx+=1
    print(f"{count} ball samples; {time.monotonic()-then:.0f}s elapsed",flush=True)
    video.release()

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for field in ("video","weights","output"):p.add_argument(field,type=Path)
    for field in ("start","end","rate"):p.add_argument("--"+field,type=float,required=True)
    run(p.parse_args())
