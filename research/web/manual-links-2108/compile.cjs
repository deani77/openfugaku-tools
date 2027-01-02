const fs=require('fs'), path=require('path'), os=require('os'), assert=require('assert');
const cache=process.env.PNPM_VIRTUAL_STORE; assert(cache, 'Set PNPM_VIRTUAL_STORE to a cached pnpm virtual store');
const pkg=(prefix,name)=>path.join(cache,fs.readdirSync(cache).find(n=>n.startsWith(prefix)), 'node_modules',name);
const esbuild=require(pkg('esbuild@','esbuild')), babel=require(pkg('@babel+core@','@babel/core')), solid=require(pkg('@solidjs+babel-plugin@','@solidjs/babel-plugin'));
const aliases={'solid-js':pkg('solid-js@2.0.0','solid-js'),'@solidjs/web':pkg('@solidjs+web@2.0.0','@solidjs/web')};
const sections=JSON.parse(fs.readFileSync('sections.json'));
const fixturePath='/docs/manual/grain-effect-and-clarity/';
for (const name of ['baseline','candidate']) {
  const src=`import { For, Show, createSignal, createEffect, onSettled, onCleanup } from 'solid-js';
import { render } from '@solidjs/web';
type ManualSection = { anchor: string; title: string };
function ManualEntry(props: any) { return <section id={props.row.section.anchor}>{props.row.section.title}</section> }
${fs.readFileSync(name+'.txt','utf8')}
const sections = ${JSON.stringify(sections)};
const [mounted,setMounted]=createSignal(true);
const listeners=new Set();
const add=window.addEventListener.bind(window),remove=window.removeEventListener.bind(window);
window.addEventListener=(type,fn,options)=>{if(type==='hashchange')listeners.add(fn);return add(type,fn,options)};
window.removeEventListener=(type,fn,options)=>{if(type==='hashchange')listeners.delete(fn);return remove(type,fn,options)};
(window as any).__listenerCount=()=>listeners.size;
render(() => <main><h1>Grain and clarity · X-E5</h1><a id="search-hit" href={'${fixturePath}#' + sections[0].anchor}>CLARITY — Not on X-E5</a><button id="toggle" onClick={()=>setMounted(v=>!v)}>Toggle</button><Show when={mounted()}><OtherCameras sections={sections} path="${fixturePath}"/></Show></main>, document.getElementById('app')!);`;
  const js=esbuild.transformSync(src,{loader:'tsx',jsx:'preserve',target:'es2022'}).code;
  const result=babel.transformSync(js,{filename:name+'.jsx',babelrc:false,configFile:false,plugins:[[solid,{generate:'dom',hydratable:false,moduleName:'@solidjs/web'}]]});
  esbuild.buildSync({stdin:{contents:result.code,resolveDir:process.cwd(),loader:'js'},conditions:["browser"],bundle:true,platform:'browser',format:'iife',outfile:name+'.js'});
}
