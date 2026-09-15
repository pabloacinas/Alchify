'use client';
import {useCallback,useEffect,useMemo,useState} from 'react';
import type {AssetReference} from '../../contracts/project';

type Asset={id:string;version:number;sha256:string;kind:string;mime:string;approved:boolean};
type Model={id:string;provider:string;durations:number[];resolutions:string[];ratios:string[];operations:string[];controls:{first_frame?:boolean;last_frame?:boolean};native_audio?:boolean;microusd_per_second:number};
type Clip={id:string;status:'submitting'|'generating'|'completed'|'failed';model:string;estimated_microusd:number;created_at:number;error:string|null;output:AssetReference|null;request:{provider:string;prompt:string;instructions:string;duration_seconds:number;resolution:string;aspect_ratio:string;native_audio:boolean}};
const media=(r:AssetReference)=>`/api/studio/media/${r.asset_id}/${r.version}/${r.sha256}`;
const kindLabel:Record<string,string>={avatar:'Personajes',location:'Escenarios',brand:'Marca',ui:'Interfaz',product:'Producto'};
async function api<T>(path:string,body?:unknown):Promise<T>{
  const response=await fetch(`/api/studio/${path}`,body===undefined?{cache:'no-store'}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  if(!response.ok){const data=await response.json().catch(()=>({detail:'No se pudo completar la petición.'}));throw new Error(typeof data.detail==='string'?data.detail:JSON.stringify(data.detail));}
  return response.json();
}
const dollars=(n:number)=>new Intl.NumberFormat('es-ES',{style:'currency',currency:'USD'}).format(n/1e6);
const ref=(asset:Asset,role:'first_frame'|'last_frame')=>({asset_id:asset.id,version:asset.version,sha256:asset.sha256,role});

export default function SimpleClips(){
  const [models,setModels]=useState<Model[]>([]),[assets,setAssets]=useState<Asset[]>([]),[clips,setClips]=useState<Clip[]>([]);
  const [model,setModel]=useState('fixture-video'),[prompt,setPrompt]=useState(''),[instructions,setInstructions]=useState('');
  const [duration,setDuration]=useState(4),[resolution,setResolution]=useState('720p'),[ratio,setRatio]=useState('9:16'),[limit,setLimit]=useState(1);
  const [first,setFirst]=useState(''),[last,setLast]=useState(''),[busy,setBusy]=useState(false),[error,setError]=useState('');
  const load=useCallback(async()=>{
    const [m,a,c]=await Promise.allSettled([api<Model[]>('models'),api<Asset[]>('assets'),api<Clip[]>('clips')]);
    if(m.status==='fulfilled')setModels(m.value);
    if(a.status==='fulfilled')setAssets(a.value);
    if(c.status==='fulfilled')setClips(c.value);
    const failed=[m,a,c].find(result=>result.status==='rejected');
    if(failed?.status==='rejected')throw failed.reason;
  },[]);
  useEffect(()=>{load().catch(e=>setError(e.message));},[load]);
  useEffect(()=>{if(!clips.some(c=>c.status==='generating'))return;const timer=setInterval(async()=>{try{const pending=clips.filter(c=>c.status==='generating');const refreshed=await Promise.all(pending.map(c=>api<Clip>(`clips/${c.id}`)));setClips(current=>current.map(c=>refreshed.find(r=>r.id===c.id)||c));}catch(e){setError(e instanceof Error?`No se pudo actualizar el clip: ${e.message}`:'No se pudo actualizar el clip.');}},5000);return()=>clearInterval(timer);},[clips]);
  const selected=models.find(m=>m.id===model);
  const canUseFirst=selected?.controls.first_frame!==false;
  const canUseLast=Boolean(selected?.controls.last_frame);
  const images=useMemo(()=>assets.filter(a=>a.approved&&a.mime.startsWith('image/')),[assets]);
  const imageGroups=useMemo(()=>Object.entries(images.reduce<Record<string,Asset[]>>((groups,asset)=>{const group=kindLabel[asset.kind]||'Otros elementos';(groups[group]||=[]).push(asset);return groups;},{})),[images]);
  const predicted=(selected?.microusd_per_second||0)*duration;
  const submit=async(e:React.FormEvent)=>{e.preventDefault();setBusy(true);setError('');try{
    const firstAsset=images.find(a=>`${a.id}@${a.version}`===first),lastAsset=images.find(a=>`${a.id}@${a.version}`===last);
    const clip=await api<Clip>('clips',{provider:selected?.provider,model,prompt,instructions,duration_seconds:duration,resolution,aspect_ratio:ratio,first_frame:firstAsset?ref(firstAsset,'first_frame'):null,last_frame:lastAsset?ref(lastAsset,'last_frame'):null,native_audio:selected?.provider==='vertex',max_microusd:Math.round(limit*1e6)});
    setClips(current=>[clip,...current.filter(c=>c.id!==clip.id)]);setPrompt('');setInstructions('');
  }catch(e){setError(e instanceof Error?e.message:'Error inesperado');}finally{setBusy(false);}};
  return <section className="simple-clips">
    <div className="section-heading"><div><h2>Generar una toma</h2><p>Un prompt entra. Un clip con audio nativo sale. Sin guion ni montaje.</p></div><span>{clips.length} clips</span></div>
    {error&&<div className="error" role="alert">{error}<button onClick={()=>{setError('');load().catch(e=>setError(e.message));}}>Reintentar</button></div>}
    <div className="clip-workbench">
      <form className="clip-form" onSubmit={submit}>
        <label>Modelo<select value={model} onChange={e=>{setModel(e.target.value);setFirst('');setLast('');}}>{models.length===0&&<option>Cargando modelos…</option>}{models.map(m=><option key={m.id} value={m.id}>{m.id} · {m.provider}</option>)}</select></label>
        <label>Prompt<textarea required minLength={3} maxLength={4000} rows={6} value={prompt} onChange={e=>setPrompt(e.target.value)} placeholder="Una camarera sonríe al ver que el teléfono deja de interrumpir el servicio…"/></label>
        <label>Instrucciones de realización y audio<textarea maxLength={2000} rows={3} value={instructions} onChange={e=>setInstructions(e.target.value)} placeholder="Plano medio, luz cálida y cámara en mano. La camarera habla en español de España: «Ahora puedo atender las mesas». Se oyen sala y vajilla suaves."/></label>
        <div className="clip-options">
          <label>Duración<select value={duration} onChange={e=>setDuration(Number(e.target.value))}>{(selected?.durations||[4,6,8]).map(v=><option key={v} value={v}>{v} segundos</option>)}</select></label>
          <label>Resolución<select value={resolution} onChange={e=>setResolution(e.target.value)}>{(selected?.resolutions||['720p']).map(v=><option key={v}>{v}</option>)}</select></label>
          <label>Formato<select value={ratio} onChange={e=>setRatio(e.target.value)}>{(selected?.ratios||['9:16']).map(v=><option key={v}>{v}</option>)}</select></label>
        </div>
        <fieldset className="clip-references"><legend>Referencias visuales de la biblioteca</legend><p>Usa una imagen aprobada de personaje, escenario, marca o interfaz como primer fotograma real de Veo.</p><div className="clip-options">
          <label>Primer fotograma<select disabled={!canUseFirst} value={first} onChange={e=>{setFirst(e.target.value);if(!e.target.value)setLast('');}}><option value="">{selected?.operations.includes('text_to_video')?'Solo texto':'Selecciona una imagen'}</option>{imageGroups.map(([group,groupAssets])=><optgroup key={group} label={group}>{groupAssets.map(a=><option key={`first-${a.id}-${a.version}`} value={`${a.id}@${a.version}`}>{a.id} · v{a.version}</option>)}</optgroup>)}</select></label>
          <label>Último fotograma<select disabled={!first||!canUseLast} value={last} onChange={e=>setLast(e.target.value)}><option value="">{canUseLast?'Sin último fotograma':'Este modelo no lo admite'}</option>{imageGroups.map(([group,groupAssets])=><optgroup key={group} label={group}>{groupAssets.map(a=><option key={`last-${a.id}-${a.version}`} value={`${a.id}@${a.version}`}>{a.id} · v{a.version}</option>)}</optgroup>)}</select></label>
        </div>
        </fieldset>
        {selected?.provider==='vertex'&&<label>Límite autorizado para este clip (USD)<input type="number" min={0} step=".01" value={limit} onChange={e=>setLimit(Number(e.target.value))}/></label>}
        <div className="clip-submit"><div><strong>{selected?.provider==='fixture'?'Prueba local sin coste':`Estimación: ${dollars(predicted)}`}</strong><span>{selected?.provider==='vertex'&&selected.native_audio?'Audio nativo de Veo activado. Describe diálogo, idioma y sonido ambiente arriba.':selected?.provider==='vertex'?'Este modelo no tiene audio nativo verificado.':'Genera un vídeo sintético para comprobar el flujo.'}</span></div><button className="primary" disabled={busy||!selected}>{busy?'Enviando…':'Generar clip'}</button></div>
      </form>
      <div className="clip-history">
        <h3>Clips recientes</h3>
        {clips.length===0?<div className="empty"><p>Tus tomas simples aparecerán aquí, listas para revisar y descargar.</p></div>:clips.map(clip=><article className="clip-result" key={clip.id}>
          <div className="clip-stage">{clip.output?<video controls preload="metadata" src={media(clip.output)} aria-label={`Clip generado: ${clip.request.prompt}`}/>:<div className="clip-pending"><span>{clip.status==='failed'?'Falló la generación':'Generando vídeo…'}</span></div>}</div>
          <div><strong>{clip.request.prompt}</strong><p>{clip.model} · {clip.request.duration_seconds} s · {clip.request.resolution} · {clip.request.aspect_ratio} · {clip.request.native_audio?'audio nativo':'sin audio nativo'}</p>{clip.error&&<p className="clip-error">{clip.error}</p>}{clip.output&&<a className="button" href={media(clip.output)} download={`alchify-${clip.id}.mp4`}>Descargar MP4</a>}</div>
        </article>)}
      </div>
    </div>
  </section>;
}
