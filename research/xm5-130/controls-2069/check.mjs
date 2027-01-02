import assert from 'node:assert/strict';
import {existsSync,readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
import path from 'node:path';
const root=path.resolve(process.argv[2]);
const {drawings,models,chordViews,markup}=await import(pathToFileURL(root+'/apps/web/src/ui/camera-views/library.ts').href);
const {bodyId}=await import(pathToFileURL(root+'/apps/web/src/ui/camera-views/specs.ts').href);
let controls=0,sd=0,firmware=0,highlight=0;const results=[];
for (const model of models){
 const p=root+'/catalog/bodies/'+bodyId(model)+'/controls.json';
 if(!existsSync(p))continue;
 const c=JSON.parse(readFileSync(p));const views=drawings(model);const ids=new Set(views.flatMap(v=>v.parts.map(p=>p.split('.')[0])));
 for(const [id,ctrl] of (process.argv.includes("--firmware-only")?[]:Object.entries(c.controls))){if(ctrl.location==='lens'&&id==='aperture_ring')continue;assert(ids.has(id),model+' '+id);controls++;}
 for(const kind of (process.argv.includes('--firmware-only')?['firmware_update']:['sd','firmware_update'])){
   const hold=c.boot?.[kind]?.hold;
   if(!hold)continue;
   const actual=chordViews(views,hold);
   assert.deepEqual(actual.flatMap(x=>x.ids).sort(),hold.map(x=>x.id).sort(),model+' '+kind);
   if(kind==='sd')sd++;else firmware++;
   for(const {drawing,ids} of actual){
     const svg=markup(drawing,ids,'test');
     for(const id of ids){assert.equal(svg.split('data-part="'+id+'" data-active').length-1,1,model+' '+kind+' '+id);highlight++;}
   }
   if(['X-M5','X-H2S','X-H2','X-T5','X-T50','X-S20'].includes(model)&&kind==='firmware_update')results.push({model,hold,view:actual.map(x=>x.drawing.view)});
 }
}
console.log(JSON.stringify({controls,sd,firmware,highlight,results},null,2));
