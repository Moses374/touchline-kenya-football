"""Test the ball model on high-resolution footage (letterbox preprocessing) and dump top candidates + crops for manual checking."""
import cv2,numpy as np,onnxruntime as ort,json,sys,os
DOWN=int(os.environ.get('DOWN','0'))  # DOWN=360 resizes frames to 640x360 to mimic the Bandari source
video,start,end,rate,out=sys.argv[1],float(sys.argv[2]),float(sys.argv[3]),float(sys.argv[4]),sys.argv[5]
s=ort.InferenceSession("ball.onnx",providers=["CPUExecutionProvider"]);nm=s.get_inputs()[0].name;SZ=1280
v=cv2.VideoCapture(video);fps=v.get(5)
def detect(img):
    h,w=img.shape[:2];r=min(SZ/w,SZ/h);nw,nh=round(w*r),round(h*r)
    im=np.full((SZ,SZ,3),114,np.uint8);px=(SZ-nw)//2;py=(SZ-nh)//2
    im[py:py+nh,px:px+nw]=cv2.resize(img,(nw,nh),interpolation=cv2.INTER_CUBIC)
    raw=s.run(None,{nm:np.ascontiguousarray(im[:,:,::-1].transpose(2,0,1)[None],dtype=np.float32)/255})[0][0].T
    res=[]
    for k in np.argsort(raw[:,4])[::-1][:30]:
        x,y,bw,bh,sc=raw[k];x,y,bw,bh=(x-px)/r,(y-py)/r,bw/r,bh/r
        if sc<.05:break
        if any(abs(x-a[0])<8 and abs(y-a[1])<8 for a in res):continue
        res.append([round(float(x),1),round(float(y),1),round(float(bw),1),round(float(bh),1),round(float(sc),3)])
        if len(res)==3:break
    return res
t=start;rows=[]
with open(out+".jsonl","w") as f:
    while t<end:
        v.set(cv2.CAP_PROP_POS_MSEC,t*1000);ok,fr=v.read()
        if ok:
            if DOWN: fr=cv2.resize(fr,(DOWN*16//9,DOWN),interpolation=cv2.INTER_AREA)
            d=detect(fr);f.write(json.dumps([t,d])+"\n");rows.append((t,fr,d))
        t+=1/rate
tiles=[]
for t,fr,d in rows:
    if not d:continue
    x,y=int(d[0][0]),int(d[0][1]);x0=min(max(0,x-80),fr.shape[1]-160);y0=min(max(0,y-60),fr.shape[0]-120)
    c=cv2.resize(fr[y0:y0+120,x0:x0+160],(320,240));cv2.circle(c,((x-x0)*2,(y-y0)*2),18,(0,0,255),1)
    cv2.putText(c,f"{t:.0f}s {d[0][4]:.2f}",(4,16),0,.5,(255,255,0),1);tiles.append(c)
print("samples",len(rows),"with candidate",len(tiles))
for i in range(0,len(tiles),20):
    b=tiles[i:i+20];b+= [np.zeros_like(tiles[0])]*(20-len(b))
    cv2.imwrite(f"{out}_{i//20}.jpg",np.vstack([np.hstack(b[j:j+5]) for j in range(0,20,5)]))
