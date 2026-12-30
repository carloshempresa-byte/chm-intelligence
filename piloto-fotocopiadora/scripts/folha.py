import glob,sys
from PIL import Image
f=sorted(glob.glob(sys.argv[1]+'/t*.png'),key=lambda s:float(s.split('/t')[-1][:-4]));n=len(f);c=min(n,5)
s=Image.new('RGB',(400*c,712*((n+c-1)//c)))
for i,x in enumerate(f): s.paste(Image.open(x).convert('RGB').resize((400,712)),(i%c*400,i//c*712))
s.save(sys.argv[2])
