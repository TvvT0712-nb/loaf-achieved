import math,os,random,struct,zlib
W=H=1024
def canvas_size(): return (W,H)
class C:
 def __init__(s):
  s.b=bytearray(W*H*3)
 def px(s,x,y,c):
  if 0<=x<W and 0<=y<H:
   i=(y*W+x)*3;s.b[i:i+3]=bytes(c)
 def rect(s,x0,y0,x1,y1,c):
  for y in range(max(0,y0),min(H,y1)):
   for x in range(max(0,x0),min(W,x1)):s.px(x,y,c)
 def ell(s,cx,cy,rx,ry,c):
  for y in range(cy-ry,cy+ry):
   t=(y-cy)/ry
   if abs(t)<1:
    dx=int(rx*math.sqrt(1-t*t));s.rect(cx-dx,y,cx+dx,y+1,c)
 def circ(s,cx,cy,r,c):s.ell(cx,cy,r,r,c)
 def line(s,x0,y0,x1,y1,w,c):
  n=max(abs(x1-x0),abs(y1-y0),1)
  for i in range(n+1):s.circ(int(x0+(x1-x0)*i/n),int(y0+(y1-y0)*i/n),w,c)
 def poly(s,pts,c):
  ys=[p[1] for p in pts]
  for y in range(min(ys),max(ys)):
   xs=[]
   for (x0,y0),(x1,y1) in zip(pts,pts[1:]+pts[:1]):
    if (y0<=y<y1) or (y1<=y<y0):xs.append(int(x0+(y-y0)*(x1-x0)/(y1-y0)))
   xs.sort()
   for a,b in zip(xs[::2],xs[1::2]):s.rect(a,y,b,y+1,c)
def render():
 random.seed(7);a=C()
 for y in range(H):
  t=y/H;a.rect(0,y,W,y+1,(int(250-55*t),int(226-70*t),int(190-65*t)))
 a.rect(0,760,W,H,(150,96,62));a.rect(0,760,W,782,(190,130,82))
 for x in range(0,W,128):a.line(x,782,x-60,H,3,(125,78,50))
 a.rect(70,150,300,430,(255,244,220));a.rect(88,168,282,412,(185,220,235))
 a.line(185,168,185,412,5,(255,244,220));a.line(88,290,282,290,5,(255,244,220))
 a.circ(225,225,38,(255,205,90))
 a.rect(720,120,950,150,(130,82,52))
 for x,c in [(760,(220,80,70)),(830,(80,150,180)),(900,(240,190,80))]:
  a.rect(x,70,x+42,120,c);a.rect(x-4,62,x+46,72,(90,60,40))
 # robot body
 a.ell(512,650,190,210,(105,170,190));a.ell(512,650,155,175,(140,205,220))
 a.poly([(390,610),(634,610),(675,850),(350,850)],(250,248,240))
 a.line(390,610,350,850,5,(210,205,190));a.line(634,610,675,850,5,(210,205,190))
 a.rect(390,700,640,730,(225,90,80))
 # head
 a.ell(512,410,185,165,(120,185,205));a.ell(512,410,160,140,(165,220,232))
 a.circ(512,255,18,(240,90,80));a.line(512,270,512,300,6,(90,120,135))
 # chef hat askew
 a.ell(455,250,105,72,(255,255,252));a.ell(545,225,115,82,(255,255,252));a.ell(610,265,82,58,(250,250,246))
 a.poly([(390,285),(650,250),(665,320),(405,355)],(252,252,248))
 for x in range(420,650,38):a.line(x,330,x+12,285,3,(225,225,218))
 # face flour, eyes, grin
 for _ in range(90):a.circ(random.randint(380,650),random.randint(330,540),random.randint(2,7),(255,252,240))
 a.circ(450,405,34,(40,55,70));a.circ(575,405,22,(40,55,70))
 a.circ(462,393,10,(255,255,255));a.circ(582,397,6,(255,255,255))
 a.line(425,365,480,350,8,(70,90,105));a.line(545,350,605,365,8,(70,90,105))
 for i in range(41):
  t=i/40;x=int(455+115*t);y=int(485+42*math.sin(math.pi*t));a.circ(x,y,7,(120,55,55))
 a.ell(405,470,42,25,(245,150,145));a.ell(625,470,42,25,(245,150,145))
 # arms raised to board
 a.line(365,640,250,470,34,(105,170,190));a.line(660,640,775,470,34,(105,170,190))
 a.circ(245,465,42,(80,140,165));a.circ(780,465,42,(80,140,165))
 for dx in (-28,0,28):
  a.line(245+dx,440,235+dx,395,11,(80,140,165));a.line(780+dx,440,790+dx,395,11,(80,140,165))
 # board and lopsided loaf
 a.poly([(205,430),(830,390),(855,445),(230,490)],(185,125,75))
 a.poly([(205,430),(830,390),(835,412),(215,455)],(220,165,105))
 a.ell(515,365,255,105,(205,130,62));a.ell(475,335,220,88,(232,165,88));a.ell(620,385,150,72,(190,112,52))
 for x,y in [(360,320),(455,295),(555,310),(650,345)]:
  a.line(x-45,y+25,x+45,y-25,9,(255,225,175))
 for _ in range(130):a.circ(random.randint(300,740),random.randint(270,440),random.randint(2,6),(255,240,205))
 for x,y in [(300,500),(720,470),(780,540),(250,570)]:a.ell(x,y,18,10,(225,165,95))
 # starter jar
 a.rect(795,610,905,760,(235,245,248));a.ell(850,690,48,58,(245,215,165));a.rect(790,590,910,615,(210,70,65))
 a.circ(832,675,7,(60,60,60));a.circ(868,675,7,(60,60,60));a.line(835,705,865,705,5,(120,70,50))
 # flour spill and boots
 a.ell(512,890,330,62,(255,250,238))
 for _ in range(160):a.circ(random.randint(210,820),random.randint(835,945),random.randint(2,8),(255,255,248))
 a.poly([(390,850),(475,850),(490,925),(350,925)],(70,80,105));a.poly([(555,850),(640,850),(700,920),(565,925)],(70,80,105))
 a.rect(340,915,500,945,(45,50,70));a.rect(555,915,715,945,(45,50,70))
 return bytes(a.b)
def png(raw):
 rows=b''.join(b'\0'+raw[y*W*3:(y+1)*W*3] for y in range(H))
 def chunk(t,d):return struct.pack('>I',len(d))+t+d+struct.pack('>I',zlib.crc32(t+d)&0xffffffff)
 return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',W,H,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(rows,6))+chunk(b'IEND',b'')
def main():
 out=os.environ.get('ENTRY_OUTPUT','/output/entry.png')
 os.makedirs(os.path.dirname(os.path.abspath(out)),exist_ok=True)
 open(out,'wb').write(png(render()))
if __name__=='__main__':main()
