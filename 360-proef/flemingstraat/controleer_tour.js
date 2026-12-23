// node controleer_tour.js <map> <voorvoegsel>: test alle standpunten, kaart, pijlen en wisselknop op drie formaten
const{chromium,devices}=require('playwright'),http=require('http'),fs=require('fs'),path=require('path');
const map=process.argv[2],srv=http.createServer((q,r)=>{const f=path.join(map,q.url==='/'?'index.html':q.url.split('?')[0]);fs.readFile(f,(e,d)=>{r.writeHead(e?404:200,{'Content-Type':f.endsWith('html')?'text/html':'image/jpeg'});r.end(d)})});
srv.listen(0,async()=>{const url='http://127.0.0.1:'+srv.address().port+'/',b=await chromium.launch({args:['--use-gl=swiftshader','--enable-unsafe-swiftshader']});
for(const[n,o]of[['desktop',{viewport:{width:1280,height:760}}],['smal',{viewport:{width:720,height:800}}],['telefoon',devices['iPhone 13']]]){
const{defaultBrowserType,...opt}=o,p=await(await b.newContext(opt)).newPage(),v=process.argv[3]+n;p.on('pageerror',e=>console.log(n,'FOUT',e.message));
const tik=x=>o.hasTouch?p.tap(x):p.click(x),st=()=>p.evaluate(()=>toestand()),wacht=i=>p.waitForFunction(i=>toestand().plek===i&&!document.getElementById('c').classList.contains('wissel'),i);
await p.goto(url);await wacht(0);const N=await p.locator('#plek button').count();let ok=true;
for(let i=0;i<N;i++){if(i){await tik(`#kaart button:nth-of-type(${i+1})`);await wacht(i)}await p.waitForTimeout(350);await p.screenshot({path:`${v}_${i}.png`});if((await st()).glfout)ok=false}
await tik('#b0');await p.waitForTimeout(300);const model=(await st()).versie===0;await p.screenshot({path:v+'_model.png'});await tik('#b1');await tik('#plek button:first-child');await wacht(0);
let pijl=N<2;for(let i=0;i<70&&!pijl;i++){pijl=!!(await p.$('.pijl:not([hidden])'));if(!pijl){await p.focus('#c');await p.keyboard.press('ArrowRight');await p.waitForTimeout(30)}}
const past=await p.evaluate(()=>{const k=document.getElementById('kaart').getBoundingClientRect();return document.documentElement.scrollWidth<=innerWidth&&k.left>=0&&k.right<=innerWidth&&[...document.querySelectorAll('.balk')].every(x=>{const r=x.getBoundingClientRect();return r.left>=0&&r.right<=innerWidth&&(r.right<=k.left||r.left>=k.right||r.bottom<=k.top||r.top>=k.bottom)})});
console.log(n,'| standpunten via kaart:',N,ok,'| model/impressie:',model,'| pijlen:',pijl,'| past:',past)}
await b.close();srv.close()})
