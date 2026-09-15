import {NextRequest,NextResponse} from 'next/server';
import {timingSafeEqual} from 'node:crypto';
export function proxy(request:NextRequest){
  const password=process.env.STUDIO_UI_PASSWORD;
  if(!password)return new NextResponse('Configura STUDIO_UI_PASSWORD para abrir el Studio.',{status:503});
  const raw=request.headers.get('authorization')||'';
  const value=Buffer.from(raw.startsWith('Basic ')?Buffer.from(raw.slice(6),'base64').toString():'');
  const expected=Buffer.from(`studio:${password}`);
  if(value.length!==expected.length||!timingSafeEqual(value,expected))return new NextResponse('Acceso interno',{status:401,headers:{'WWW-Authenticate':'Basic realm="Alchify Studio", charset="UTF-8"'}});
  return NextResponse.next();
}
export const config={matcher:['/((?!_next/static|_next/image|favicon.ico).*)']};
