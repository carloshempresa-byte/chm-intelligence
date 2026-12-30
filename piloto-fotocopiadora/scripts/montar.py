"""Monta o vídeo final: voz, efeitos e batida (tudo sintetizado) + quadros de build/seq."""
import json,subprocess,os,numpy as np
from scipy.io import wavfile
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..'))
W=json.load(open('scripts/tempos.json'));T=lambda i:W[i]['t0'];SR=48000;FIM=57.4;DUR=FIM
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
    for i in (27,): poe(T(i),scan(1.2),.16)
    for i in (37,43,50,54,56,78,83,87,100,109): poe(T(i),boom(.5,64),.32)
    for k in range(20): poe(T(21)+k*.09,r.standard_normal(700)*np.exp(-np.arange(700)/90),.10)
    for k in range(14): poe(T(46)+k*.03,vento(.05),.12)
    poe(T(48),vento(1.4),.22)
    for n,i in enumerate((57,62,67,74)): poe(T(i),scan(.5)*(1+.5*np.sign(np.sin(tt(.5)*(20+n*30)))*(n>0)),.15)
    poe(T(84)+.05,vento(.8),.2)
    for k in range(12): poe(T(88)+k*.08,tique(1700+r.random()*600),.13); poe(T(95)+k*.085,tique(700+60*k),.15)
    for n,i in enumerate((110,112,115,118)): poe(T(i),tique(400*2**(n/4)),.3); poe(T(i),scan(.35),.1)
    for k in range(14): poe(T(165)+k*.11,tique(900+(k%3)*220),.15)
    for k in range(12): poe(T(171)+.12+k*.04,tique(1300+k*70),.12)
    poe(T(172),scan(T(176)-T(172)+.5),.26);poe(T(176),boom(1,48),.6)
    # batida: o motor da copiadora em 100 bpm; some nos silêncios dramáticos
    bt=np.zeros_like(x);b=.6
    for k in range(int(FIM/b*2)):
        a=int(k*b/2*SR);q=tt(.16);k0=np.sin(2*np.pi*(52*q+6*(1-np.exp(-q*40))))*np.exp(-q*22) if k%2==0 else suave(r.standard_normal(len(q)),3)*np.exp(-q*38)*.5
        n=min(len(q),len(bt)-a);bt[a:a+n]+=k0[:n]
    tg=np.arange(len(x))/SR;bx=np.sign(np.sin(2*np.pi*55*tg))*.12*(np.sin(2*np.pi*tg/b*2)>0);bt+=suave(bx,60)
    gan=np.where((tg<T(4))|((tg>T(101))&(tg<T(110)))|((tg>T(147))&(tg<T(163)))|(tg>T(172)),0,1).astype(float);gan=suave(gan,4800)
    m=np.tanh((x*1.2+fx*.85+bt*gan*.2)*1.05)*.9;wavfile.write('build/mix.wav',SR,(m*32767).astype(np.int16))
    os.makedirs('entrega',exist_ok=True)
    C=['ffmpeg','-y','-v','error','-framerate','30','-i','build/seq/f%05d.jpg'];V=['-c:v','libx264','-b:v','3000k','-preset','slow','-pix_fmt','yuv420p','-passlogfile','build/pl']
    subprocess.run(C+V+['-pass','1','-an','-f','null','-'],check=True)
    subprocess.run(C+['-i','build/mix.wav']+V+['-pass','2','-af','loudnorm=I=-14:TP=-1.5','-ar','48000','-c:a','aac','-b:a','160k','-t',str(FIM),'-movflags','+faststart','entrega/fotocopiadora.mp4'],check=True)
