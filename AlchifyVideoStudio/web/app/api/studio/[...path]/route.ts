import {NextRequest} from 'next/server';

// Same-origin, authenticated proxy. The API credential never enters browser storage or URLs.
async function proxy(request:NextRequest, context:{params:Promise<{path:string[]}>}) {
  const expected=process.env.STUDIO_UI_PASSWORD;
  const header=request.headers.get('authorization') || '';
  if(!expected) return Response.json({detail:'Configura STUDIO_UI_PASSWORD en el servidor'},{status:503});
  const auth=header.startsWith('Basic ')?Buffer.from(header.slice(6),'base64').toString():'';
  const {timingSafeEqual}=await import('node:crypto');
  const candidate=Buffer.from(auth), target=Buffer.from(`studio:${expected}`);
  if(candidate.length!==target.length || !timingSafeEqual(candidate,target)) return new Response('Acceso interno',{status:401,headers:{'WWW-Authenticate':'Basic realm="Alchify Studio", charset="UTF-8"'}});
  if(request.method!=='GET') {
    const origin=request.headers.get('origin');
    const host=request.headers.get('host');
    let sameOrigin=false;
    try {sameOrigin=Boolean(origin&&new URL(origin).host===host&&['http:','https:'].includes(new URL(origin).protocol));} catch {}
    if(!sameOrigin || request.headers.get('sec-fetch-site')==='cross-site') return Response.json({detail:'Origen no permitido'},{status:403});
  }
  const {path}=await context.params;
  if(!path.every(p=>/^[a-zA-Z0-9_.-]+$/.test(p)) || path.some(p=>p==='..')) return new Response(null,{status:400});
  const base=process.env.STUDIO_API_URL || 'http://127.0.0.1:8015';
  if(!process.env.STUDIO_API_TOKEN) return Response.json({detail:'API no configurada'},{status:503});
  const headers:Record<string,string>={'Authorization':`Bearer ${process.env.STUDIO_API_TOKEN}`};
  if(request.headers.get('content-type')) headers['Content-Type']=request.headers.get('content-type')!;
  if(request.headers.get('range')) headers['Range']=request.headers.get('range')!;
  try {
    const upstream=await fetch(`${base}/${path.map(encodeURIComponent).join('/')}`,{method:request.method,headers,
      body:request.method==='GET'?undefined:await request.arrayBuffer(),cache:'no-store',signal:AbortSignal.timeout(30000)});
    const responseHeaders=new Headers({'Cache-Control':'no-store'});
    for(const key of ['content-type','content-length','content-range','accept-ranges','content-disposition']) if(upstream.headers.has(key)) responseHeaders.set(key,upstream.headers.get(key)!);
    return new Response(upstream.body,{status:upstream.status,headers:responseHeaders});
  } catch {return Response.json({detail:'La API no está disponible. Comprueba que está arrancada.'},{status:502});}
}
export const GET=proxy;
export const POST=proxy;
