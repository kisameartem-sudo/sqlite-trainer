const base='https://cdn.jsdelivr.net/pyodide/v0.27.7/full/';
let runtime;
async function initialize(){
  importScripts(base+'pyodide.js');
  const p=await loadPyodide({indexURL:base});
  await p.loadPackage('sqlite3');
  const res=await fetch('runner.py'); if(!res.ok) throw Error('Не удалось загрузить runner.py');
  p.runPython(await res.text());
  return p;
}
self.onmessage=async({data})=>{
 try{
  if(!runtime){self.postMessage({type:'loading'});runtime=initialize();}
  const p=await runtime;
  self.postMessage({type:'running'});
  p.globals.set('_request_json',JSON.stringify(data));
  try{const result=JSON.parse(p.runPython('run_request(_request_json)')); self.postMessage({type:'result',result});}
  finally{p.globals.delete('_request_json');}
 }catch(e){self.postMessage({type:'error',message:String(e.message||e)});}
};
