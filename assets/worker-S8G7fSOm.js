const e=new URL(`/Proyekt-x/device/`,self.location.origin).href;let t=null,n=null,r=null;const i=/* @__PURE__ */ new Map,a=[],o=e=>self.postMessage(e),s=(e,t)=>o({type:`progress`,step:e,pct:t});let c=!1;async function l(e){if(t&&!c){c=!0;try{await new Promise(n=>t.FS.syncfs(e,e=>{e&&console.warn(`syncfs`,e),n()}))}finally{c=!1}}}async function u(t,n){let r=await fetch(t,n);if(!r.ok)throw Error(`${t.slice(e.length)||t}: HTTP ${r.status}`);return r}async function d(r){let i=performance.now();s(`python`,3);let a=await(await u(e+`manifest.json`,{cache:`no-store`})).json();t=await(await import(
/* @vite-ignore */
e+`pyodide/pyodide.mjs`)).loadPyodide({indexURL:e+`pyodide/`,stdout:()=>void 0,stderr:e=>console.warn(e)}),s(`packages`,25),await t.loadPackage(a.packages,{messageCallback:()=>void 0,errorCallback:e=>console.warn(e)}),s(`code`,60),t.FS.mkdirTree(`/tmp/wheels`);for(let n of a.wheels)t.FS.writeFile(`/tmp/wheels/${n}`,new Uint8Array(await(await u(`${e}wheels/${n}`)).arrayBuffer()));let c=await(await u(e+a.backend)).json();for(let[e,n]of Object.entries(c.files)){let r=`/robot/apps/backend/${e}`;t.FS.mkdirTree(r.slice(0,r.lastIndexOf(`/`))),t.FS.writeFile(r,n)}t.FS.mkdirTree(`/data`),t.FS.mount(t.FS.filesystems.IDBFS,{},`/data`),await l(!0),s(`start`,80),t.globals.set(`boot_env`,t.toPy(r)),await t.runPythonAsync(`
import importlib, os, site, sys, zipfile
sp = site.getsitepackages()[0]
for w in sorted(os.listdir('/tmp/wheels')):
    zipfile.ZipFile('/tmp/wheels/' + w).extractall(sp)
importlib.invalidate_caches()
sys.path.insert(0, '/robot/apps/backend')
import json
from app.device import server
try:
    await server.start('/data', dict(boot_env))
finally:
    del boot_env
boot_result = json.dumps(server.broker_error)
`),n=t.pyimport(`app.device`).server;let d=JSON.parse(String(t.globals.get(`boot_result`)));await l(!1),setInterval(()=>void l(!1),15e3),o({type:`ready`,ms:Math.round(performance.now()-i),brokerError:d})}async function f(e){let t=n;if(!t)a.push(e);else switch(e.type){case`http`:try{let n=await t.request_js(e.method,e.url,JSON.stringify(e.headers),e.body??void 0),[r,i,a]=n.toJs();n.destroy(),o({type:`http`,id:e.id,status:r,headers:JSON.parse(i),body:a})}catch(t){console.error(t),o({type:`http`,id:e.id,status:500,headers:[],body:`{"detail":{"code":"internal_error","params":{}}}`})}break;case`ws-open`:{let n=t.ws_open(e.path,(t,n,r)=>o({type:`ws`,id:e.id,kind:n,data:r}));i.set(e.id,n);break}case`ws-send`:{let n=i.get(e.id);n!==void 0&&t.ws_send(n,e.data);break}case`ws-close`:{let n=i.get(e.id);i.delete(e.id),n!==void 0&&t.ws_close(n);break}case`flush`:await l(!1)}}self.onmessage=e=>{let t=e.data;t.type===`boot`?r??=d(t.env).then(()=>{for(let e of a.splice(0))f(e)}).catch(e=>{console.error(e),o({type:`error`,message:e instanceof Error?e.message:String(e)})}):f(t)};