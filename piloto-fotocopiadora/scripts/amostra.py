"""Amostra curta (gancho + clímax) com voz e efeitos sintetizados. Não é o vídeo completo."""
import json,subprocess,os,numpy as np
from scipy.io import wavfile
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..'))
W=json.load(open('scripts/tempos.json'));T=lambda i:W[i]['t0'];SR=48000;DUR=W[-1]['t1']+1
FAIXAS=[(0,7.64),(37.4,50.3)]
if __name__=='__main__':
    sr,v=wavfile.read('build/voz_t.wav');v=v.astype(float)/32768;x=np.zeros(int(DUR*SR));x[:min(len(v),len(x))]=v[:len(x)]*1.0
    fx=np.zeros_like(x);r=np.random.default_rng(3)
    def poe(t,s,g):
        i=int(t*SR);n=min(len(s),len(fx)-i);fx[i:i+n]+=s[:n]*g
    tt=lambda d:np.arange(int(d*SR))/SR
    def boom(d=1.2,f=58):
        t=tt(d);return np.sin(2*np.pi*(f*t+30*(1-np.exp(-t*18))/18*3))*np.exp(-t*4)+.25*r.standard_normal(len(t))*np.exp(-t*45)
    def suave(s,k): return np.convolve(s,np.ones(k)/k,'same')
    def vento(d): t=tt(d);return suave(r.standard_normal(len(t)),9)*np.sin(np.pi*t/d)**2*2
    def scan(d): t=tt(d);return (np.sin(2*np.pi*(180*t+160*t*t/d))*.5+.3*np.sin(2*np.pi*(362*t+330*t*t/d)))*np.sin(np.pi*t/d)**.6
    def tique(f): t=tt(.07);return np.sin(2*np.pi*f*t)*np.exp(-t*60)
    for i in range(3): poe(T(1+i),boom(.6,70+i*14),.5)
    for k in range(9): poe(.08+k*.05,tique(1900+r.random()*500),.12)
    for i in (4,8,9,10,11): poe(T(i)-.08,vento(.28),.14)
    poe(T(16),scan(.9),.16)
    for k in range(12): poe(T(16)+.5+k*.11,vento(.22),.12)
    for k in range(30): u=(k/30)**.6; poe(T(119)+u*(T(123)-T(119)),tique(500*2**(k/11)),.2)
    t=tt(T(147)-T(119));poe(T(119),np.sin(2*np.pi*(38*t+4*t*t))*(t/t[-1])**1.5,.22)
    poe(T(129),boom(1.4),.6)
    for i in (138,141,144): poe(T(i),boom(.8,50),.5)
    for k in range(18): poe(T(147)-.1+k*.1,scan(.16),.12)
    poe(T(150),boom(1.8,44),.9)
    m=np.tanh((x*1.15+fx)*1.1)*.9;wavfile.write('build/mix.wav',SR,(m*32767).astype(np.int16))
    fs=[]
    for k,(a,b) in enumerate(FAIXAS):
        o=f'build/p{k}.mp4';fs.append(o);subprocess.run(['ffmpeg','-y','-v','error','-framerate','30','-start_number',str(round(a*30)),'-i','build/seq/f%05d.jpg','-ss',str(a),'-i','build/mix.wav','-t',str(b-a),'-c:v','libx264','-crf','24','-pix_fmt','yuv420p','-c:a','aac','-b:a','192k',o],check=True)
    open('build/l.txt','w').write(''.join(f"file '{os.path.basename(f)}'\n" for f in fs));os.makedirs('amostra',exist_ok=True)
    subprocess.run(['ffmpeg','-y','-v','error','-f','concat','-i','build/l.txt','-c','copy','-movflags','+faststart','amostra/amostra_gancho_e_climax.mp4'],check=True)
