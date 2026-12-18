const http=require('http'),fs=require('fs'),path=require('path');const {chromium}=require('playwright');
const root=__dirname;const types={'.html':'text/html','.js':'text/javascript','.json':'application/json','.bin':'application/octet-stream'};
const srv=http.createServer((q,r)=>{const p=path.join(root,decodeURIComponent(q.url.split('?')[0]));fs.readFile(p,(e,d)=>{if(e){r.writeHead(404);r.end();return;}r.writeHead(200,{'Content-Type':types[path.extname(p)]||'application/octet-stream'});r.end(d);});});
srv.listen(8765,async()=>{const qs=process.argv[2]||'';const out=process.argv[3]||'out.png';
 const m=/w=(\d+)/.exec(qs),n=/h=(\d+)/.exec(qs);const W=m?+m[1]:1600,H=n?+n[1]:900;
 const b=await chromium.launch({args:['--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist']});
 const pg=await b.newPage({viewport:{width:W,height:H}});pg.on('console',c=>console.log('PAGE',c.text()));pg.on('pageerror',e=>console.log('ERR',e.message));
 const t=Date.now();await pg.goto('http://localhost:8765/scene.html?'+qs);await pg.waitForFunction('window.DONE===true',null,{timeout:600000});
 await pg.screenshot({path:out});console.log('ok',(Date.now()-t)/1000,'s');await b.close();srv.close();});
