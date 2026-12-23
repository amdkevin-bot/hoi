// node controleer_vergelijker.js <absoluut pad html> <voorvoegsel>: test wisselknop en kijkrichting op desktop en telefoon
const{chromium,devices}=require('playwright');(async()=>{const b=await chromium.launch({args:['--use-gl=swiftshader','--enable-unsafe-swiftshader']});
await Promise.all([['desktop',{viewport:{width:1280,height:760}}],['telefoon',devices['iPhone 13']]].map(async([n,o])=>{
const{defaultBrowserType,...opt}=o,p=await(await b.newContext(opt)).newPage(),v=process.argv[3]+n;p.on('console',m=>console.log(n,m.text()));p.on('pageerror',e=>console.log(n,'FOUT',e.message));
await p.goto('file://'+process.argv[2]);await p.waitForFunction(()=>document.getElementById('m').textContent.startsWith('Sleep'));
const w=p.viewportSize(),st=()=>p.evaluate(()=>[yaw,pitch,fov].join()),shot=async s=>{await p.waitForTimeout(500);await p.screenshot({path:v+s+'.png'})};
await shot('1_nb');
await p.mouse.move(w.width*.8,w.height/2);await p.mouse.down();await p.mouse.move(w.width*.3,w.height/2+20,{steps:4});await p.mouse.up();
await shot('2_nb');const s1=await st();const tik=x=>o.hasTouch?p.tap(x):p.click(x);
await tik('#b0');await shot('2_blender');const s2=await st(),k=await p.getAttribute('#b0','aria-pressed');
await tik('#b1');const s3=await st();
const uit=await p.evaluate(()=>document.documentElement.scrollWidth>innerWidth||[...document.querySelectorAll('button')].some(x=>{const r=x.getBoundingClientRect();return r.left<0||r.right>innerWidth||r.height<44}));
console.log(n,'kijkrichting gelijk:',s1===s2&&s2===s3,'| wissel:',k==='true','| knoppen passen:',!uit,'| glfout:',await p.evaluate(()=>g.getError()))}));
await b.close()})()
