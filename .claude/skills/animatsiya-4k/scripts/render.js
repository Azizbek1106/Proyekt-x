// node render.js scene.html out.mp4 [sec=2] [fps=30] [w=3840] [h=2160]
const {chromium}=require('playwright'),http=require('http'),fs=require('fs'),path=require('path'),{spawn}=require('child_process');
const [scene,out,sec=2,fps=30,w=3840,h=2160]=process.argv.slice(2);
(async()=>{
 const root=process.cwd(),types={'.html':'text/html','.js':'text/javascript','.json':'application/json'};
 const srv=http.createServer((q,a)=>{const f=path.join(root,path.normalize(decodeURIComponent(q.url.split('?')[0])));
  fs.readFile(f,(e,d)=>{a.writeHead(e?404:200,{'content-type':types[path.extname(f)]||'application/octet-stream'});a.end(d)})}).listen(0,'127.0.0.1');
 await new Promise(r=>srv.on('listening',r));
 const b=await chromium.launch({args:['--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist']});
 const p=await b.newPage({viewport:{width:+w,height:+h},deviceScaleFactor:1});
 p.on('pageerror',e=>console.error('PAGE',e.message));
 await p.goto(`http://127.0.0.1:${srv.address().port}/${scene}`);await p.waitForFunction('window.ready',null,{timeout:60000});
 const ff=spawn('ffmpeg',['-v','error','-y','-f','image2pipe','-c:v','mjpeg','-r',fps,'-i','-','-vf','scale=out_color_matrix=bt709:out_range=tv','-c:v','libx264','-preset','medium','-crf','16','-pix_fmt','yuv420p','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-movflags','+faststart',out],{stdio:['pipe','inherit','inherit']});
 const n=Math.round(sec*fps),t0=Date.now();
 for(let i=0;i<n;i++){const d=await p.evaluate(t=>{renderAt(t);return document.querySelector('canvas').toDataURL('image/jpeg',.97)},i/n);
  if(!ff.stdin.write(Buffer.from(d.split(',')[1],'base64')))await new Promise(r=>ff.stdin.once('drain',r))}
 const s=(Date.now()-t0)/1000;ff.stdin.end();const code=await new Promise(r=>ff.on('close',r));
 await b.close();srv.close();console.log(`${n} frames, ${(s/n).toFixed(2)} s/frame`);process.exit(code);
})().catch(e=>{console.error(e);process.exit(1)});
