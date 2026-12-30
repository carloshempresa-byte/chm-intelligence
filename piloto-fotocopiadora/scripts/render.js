// node render.js <pasta> t1 t2 ...        quadros soltos
// node render.js <pasta> --faixa ini fim fps   sequência f00000.jpg
const {chromium}=require('playwright'),http=require('http'),fs=require('fs'),path=require('path');
const RAIZ=path.join(__dirname,'..'),MT={'.html':'text/html','.js':'text/javascript','.json':'application/json'};
(async()=>{const [dir,...a]=process.argv.slice(2);fs.mkdirSync(dir,{recursive:true});
const srv=http.createServer((q,r)=>{const f=path.join(RAIZ,decodeURIComponent(q.url.split('?')[0]));if(!f.startsWith(RAIZ)||!fs.existsSync(f)){r.writeHead(404);return r.end()}r.writeHead(200,{'content-type':MT[path.extname(f)]||'application/octet-stream'});fs.createReadStream(f).pipe(r)}).listen(0);
const b=await chromium.launch({args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist']});const p=await b.newPage({viewport:{width:1080,height:1920}});
p.on('pageerror',e=>console.log('ERRO',e.message));p.on('console',m=>{if(m.type()=='error')console.log('LOG',m.text())});
await p.goto(`http://localhost:${srv.address().port}/scripts/video.html`);await p.waitForFunction('window.pronto',null,{timeout:60000});
let l=a.map((t,i)=>[+t,`t${(+t).toFixed(2)}.png`]);if(a[0]=='--faixa'){const [i,f,q]=a.slice(1).map(Number);l=[];for(let k=Math.round(i*q);k<Math.round(f*q);k++)l.push([k/q,`f${String(k).padStart(5,'0')}.jpg`])}
const t0=Date.now();for(const [t,n] of l){const j=n.endsWith('jpg'),u=await p.evaluate(([t,j])=>{quadro(t);return document.getElementById('out').toDataURL(j?'image/jpeg':'image/png',.95)},[t,j]);fs.writeFileSync(path.join(dir,n),Buffer.from(u.split(',')[1],'base64'))}
console.log(l.length,'quadros',((Date.now()-t0)/1000/l.length).toFixed(2),'s/quadro');await b.close();srv.close()})();
