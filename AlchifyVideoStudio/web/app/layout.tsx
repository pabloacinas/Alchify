import type {Metadata} from 'next';
import './style.css';
export const metadata: Metadata = {title:'Alchify · Video Studio',description:'Producción interna de campañas por planos'};
export default function Layout({children}:{children:React.ReactNode}) {return <html lang="es"><body>{children}</body></html>;}
