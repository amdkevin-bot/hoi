// node controleer_tour.js <map met index.html> <voorvoegsel>: test lopen, wisselen en kijkrichting op desktop en telefoon
const{chromium,devices}=require('playwright'),http=require('http'),fs=require('fs'),path=require('path');
const map=process.argv[2],srv=http.createServer((q,r)=>{const f=path.join(map,q.url==='/'?'index.html':q.url.split('?')[0]);fs.readFile(f,(e,d)=>{r.writeHead(e?404:200,{'Content-Type':f.endsWith('html')?'text/html':'image/jpeg'});r.end(d)})});
srv.listen(0,async()=>{const url='http://127.0.0.1:'+srv.address().port+'/';const b=await chromium.launch({args:['--use-gl=swiftshader','--enable-unsafe-swiftshader']});
await Promise.all([['desktop',{viewport:{width:1280,height:760}}],['smal',{viewport:{width:720,height:800}}],['telefoon',devices['iPhone 13']]].map(async([n,o])=>{
const{defaultBrowserType,...opt}=o,p=await(await b.newContext(opt)).newPage(),v=process.argv[3]+n;p.on('pageerror',e=>console.log(n,'FOUT',e.message));
const tik=x=>o.hasTouch?p.tap(x):p.click(x),st=()=>p.evaluate(()=>toestand()),wacht=i=>p.waitForFunction(i=>toestand().plek===i&&!document.getElementById('c').classList.contains('wissel'),i);
const shot=async s=>{await p.waitForTimeout(400);await p.screenshot({path:v+s+'.png'})};
await p.goto(url);await wacht(0);await shot('1');
const w=p.viewportSize();await p.mouse.move(w.width*.3,w.height/2);await p.mouse.down();await p.mouse.move(w.width*.7,w.height/2+30,{steps:4});await p.mouse.up();
await p.focus('#c');for(let i=0;i<70&&!(await p.$('.pijl:not([hidden])'));i++){await p.keyboard.press('ArrowRight');await p.waitForTimeout(40)}
const s1=await st();await shot('2');
const pijl=await p.$('.pijl:not([hidden])');const doel=+(await pijl.getAttribute('data-naar'));await pijl.evaluate(e=>e.click());await wacht(doel);const s2=await st();await shot('3');
await tik('#b0');const s3=await st();await shot('4');await tik('#b1');
const n3=await p.locator('#plek button').count()-1;await tik('#plek button:last-child');await wacht(n3);const s4=await st();await shot('5');
const hash=await p.evaluate(()=>location.hash);
await tik('#kaart button:nth-of-type(1)');await wacht(0);const s5=await st();const waaier=await p.getAttribute('#kijk','d');await shot('6');
const kaartOk=s5.plek===0&&waaier.startsWith('M3.95 2.25')&&await p.evaluate(()=>{const k=document.getElementById('kaart').getBoundingClientRect();return k.left>=0&&k.right<=innerWidth&&[...document.querySelectorAll('.balk')].every(x=>{const r=x.getBoundingClientRect();return r.right<=k.left||r.left>=k.right||r.bottom<=k.top||r.top>=k.bottom})});
await p.goto(url+'#keuken');await p.reload();await wacht(1);
const past=await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth&&[...document.querySelectorAll('.balk')].every(x=>{const r=x.getBoundingClientRect();return r.left>=0&&r.right<=innerWidth})&&[...document.querySelectorAll('.balk button')].every(x=>x.getBoundingClientRect().height>=44));
console.log(n,'| pijl werkt:',s2.plek===doel,'| kijkrichting blijft:',s1.yaw===s2.yaw&&s2.yaw===s4.yaw,'| wissel:',s3.versie===0,'| menu:',s4.plek===n3,'| standpunten:',n3+1,'| hash:',hash,'| link naar keuken:',(await st()).plek===1,'| plattegrond:',kaartOk,'| past:',past,'| glfout:',s4.glfout)}));
await b.close();srv.close()})
