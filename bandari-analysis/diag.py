import cv2,numpy as np,onnxruntime as ort,sys,json
s=ort.InferenceSession("ball.onnx",providers=["CPUExecutionProvider"])
i=s.get_inputs()[0];print(i.name,i.shape,[o.shape for o in s.get_outputs()])
v=cv2.VideoCapture("match.webm");fps=v.get(5);print(fps,v.get(3),v.get(4))
size=i.shape[2] if isinstance(i.shape[2],int) else 1280
def run(img,mode):
    h,w=img.shape[:2]
    if mode=="stretch":
        im=cv2.resize(img,(size,size));px=py=0;r=(size/w,size/h)
    else:
        r0=min(size/w,size/h);nw,nh=round(w*r0),round(h*r0)
        im=np.full((size,size,3),114,np.uint8);px=(size-nw)//2;py=(size-nh)//2
        im[py:py+nh,px:px+nw]=cv2.resize(img,(nw,nh),interpolation=cv2.INTER_CUBIC);r=(r0,r0)
    t=np.ascontiguousarray(im[:,:,::-1].transpose(2,0,1)[None],dtype=np.float32)/255
    raw=s.run(None,{i.name:t})[0][0]
    if raw.shape[0]==5:raw=raw.T
    idx=np.argsort(raw[:,4])[-3:][::-1]
    return [(round(float((raw[k,0]-px)/r[0]),0),round(float((raw[k,1]-py)/r[1]),0),round(float(raw[k,4]),3)) for k in idx]
for t in [3712,3716,3720,1355,1360,1365]:
    v.set(1,round(t*fps));ok,f=v.read()
    if not ok:continue
    cv2.imwrite(f"C:/Users/Moses/AppData/Local/Temp/claude/s/287304300692/scratchpad/f{t}.jpg",f)
    print(t,f.shape,"stretch",run(f,"stretch"),"letter",run(f,"letter"))
