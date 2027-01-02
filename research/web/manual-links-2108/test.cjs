const http=require('http'),fs=require('fs'),assert=require('assert'),path=require('path');
const {chromium}=require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const route='/docs/manual/grain-effect-and-clarity/';
const anchor='shooting-menu--clarity';
let variant='baseline';
const server=http.createServer((req,res)=>{
  if(req.url==='/bundle.js'){res.setHeader('Content-Type','text/javascript');res.end(fs.readFileSync(variant+'.js'));return;}
  res.setHeader('Content-Type','text/html');res.end('<!doctype html><html><body><div id="app"></div><script src="/bundle.js"></script></body></html>');
});
(async()=>{
  await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
  const url='http://127.0.0.1:'+server.address().port+route;
  const browser=await chromium.launch({executablePath:process.env.CHROMIUM_EXECUTABLE,headless:true,args:['--no-sandbox']});
  for(const v of ['baseline','candidate']){
    variant=v;
    for(const type of ['initial','same-document','malformed','manual-show','history','lifecycle']){
      const pg=await browser.newPage(); const errors=[];pg.on('pageerror',e=>errors.push(String(e)));
      await pg.goto(url+(type==='initial'?'#'+anchor:type==='malformed'?'#%ZZ':''));
      await pg.waitForTimeout(250);
      let life=null;
      if(type==='lifecycle'){
        const count=()=>pg.evaluate(()=>window.__listenerCount());
        const initial=await count(); await pg.locator('#toggle').click(); await pg.waitForTimeout(100);
        const unmounted=await count(); await pg.locator('#toggle').click();await pg.waitForTimeout(100);const remounted=await count();
        await pg.locator('#toggle').click();await pg.waitForTimeout(100);const final=await count();
        life={initial,unmounted,remounted,final};
      }
      const before=await pg.locator('#'+anchor).count();
      if(type==='same-document'||type==='history'){await pg.evaluate(()=>window.__sentinel=42);await pg.locator('#search-hit').click();await pg.waitForTimeout(250);}
      if(type==='manual-show'){await pg.getByRole('button',{name:'Show'}).click();await pg.waitForTimeout(100);}
      const after=await pg.locator('#'+anchor).count();
      let historyGood=null; if(type==='history'){ await pg.goBack(); await pg.waitForTimeout(150); const back=await pg.locator('#'+anchor).count(); await pg.goForward(); await pg.waitForTimeout(150); const forward=await pg.locator('#'+anchor).count(); historyGood=back===0&&forward===1&&await pg.evaluate(()=>window.__sentinel===42); }
      const same=type==='same-document'?await pg.evaluate(()=>window.__sentinel===42):null;
      const good=type==='lifecycle'?life.unmounted===0&&life.final===0&&life.initial===life.remounted:type==='history'?historyGood:type==='malformed'?errors.length===0:type==='same-document'?before===0&&same&&after===1:after===1;
      console.log(JSON.stringify({variant:v,test:type,before,after,same_document:same,errors,historyGood,life,pass:good}));
      await pg.close();
    }
  }
  await browser.close();server.close();
})().catch(e=>{console.error(e);server.close();process.exitCode=1});
