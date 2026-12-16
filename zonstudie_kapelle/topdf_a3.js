const { chromium } = require('playwright');
const fs = require('fs');
(async () => {
  const b = await chromium.launch();
  for (const svg of process.argv.slice(2)) {
    const p = await b.newPage();
    const html = `<html><head><style>@page{size:420mm 297mm;margin:0}html,body{margin:0}</style></head><body>${fs.readFileSync(svg,'utf8')}</body></html>`;
    await p.setContent(html);
    await p.pdf({ path: svg.replace(/\.svg$/, '.pdf'), width: '420mm', height: '297mm', printBackground: true });
    await p.setViewportSize({ width: 1587, height: 1122 });
    await p.screenshot({ path: svg.replace(/\.svg$/, '.png'), fullPage: false });
    await p.close();
  }
  await b.close();
})();
