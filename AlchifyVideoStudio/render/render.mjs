import {readFile,stat} from 'node:fs/promises';
import {createReadStream} from 'node:fs';
import {createServer} from 'node:http';
import {randomUUID} from 'node:crypto';
import {fileURLToPath} from 'node:url';
import {bundle} from '@remotion/bundler';
import {renderMedia,selectComposition} from '@remotion/renderer';

const input = JSON.parse(await readFile(process.argv[2],'utf8'));
const paths = [...input.clips,input.voice,...[input.brand,input.ui].filter(Boolean)];
const voiceIndex=input.clips.length;
const secret=randomUUID();
const server=createServer(async(req,res)=>{
  try {
    const match=req.url?.match(new RegExp(`^/${secret}/(\\d+)$`));
    if(!match || !paths[Number(match[1])]) {res.writeHead(404).end();return;}
    const index=Number(match[1]);
    const path=paths[index];
    const {size}=await stat(path);
    const range=req.headers.range?.match(/^bytes=(\d+)-(\d*)$/);
    const start=range?Number(range[1]):0, end=range&&range[2]?Math.min(Number(range[2]),size-1):size-1;
    if(start>end||start>=size){res.writeHead(416).end();return;}
    res.writeHead(range?206:200,{'Content-Type':index===voiceIndex?'audio/wav':index>voiceIndex?(path.endsWith('.png')?'image/png':'image/jpeg'):'video/mp4','Accept-Ranges':'bytes','Content-Length':end-start+1,
      ...(range?{'Content-Range':`bytes ${start}-${end}/${size}`}:{})});
    createReadStream(path,{start,end}).pipe(res);
  } catch {res.writeHead(500).end();}
});
await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
try {
  const base=`http://127.0.0.1:${server.address().port}/${secret}`;
  const inputProps={timeline:input.timeline,clips:input.clips.map((_,i)=>`${base}/${i}`),voice:`${base}/${voiceIndex}`,
    brand:input.brand?`${base}/${voiceIndex+1}`:undefined,ui:input.ui?`${base}/${voiceIndex+1+(input.brand?1:0)}`:undefined};
  const serveUrl=await bundle({entryPoint:fileURLToPath(new URL('./entry.tsx',import.meta.url)),onProgress:()=>{}});
  const composition=await selectComposition({serveUrl,id:'AlchifyReel',inputProps});
  await renderMedia({serveUrl,composition,inputProps,codec:'h264',audioCodec:'aac',pixelFormat:'yuv420p',outputLocation:input.output,concurrency:2});
  console.log(input.output);
} finally {server.close();server.closeAllConnections();}
