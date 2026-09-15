import React from 'react';
import {AbsoluteFill, Audio, Img, OffthreadVideo, Sequence, useCurrentFrame} from 'remotion';

export type ReelProps = {
  timeline: {width: number; height: number; fps: number; duration_frames: number; cta: string;
    clips: {start_frame: number; duration_frames: number; trim_start_frame: number; caption: string}[]};
  clips: string[]; voice: string; brand?: string; ui?: string;
};

export const Reel: React.FC<ReelProps> = ({timeline, clips, voice, brand, ui}) => {
  const frame = useCurrentFrame();
  const scale = timeline.width / 1080;
  const endCard = frame >= timeline.duration_frames - timeline.fps * 2;
  return <AbsoluteFill style={{backgroundColor:'#171513', color:'#fffdf8',fontFamily:'Arial, sans-serif'}}>
    {timeline.clips.map((clip, i) => <Sequence key={i} from={clip.start_frame} durationInFrames={clip.duration_frames}>
      <OffthreadVideo src={clips[i]} muted trimBefore={clip.trim_start_frame} style={{width:'100%',height:'100%',objectFit:'cover'}} />
      {ui && i===timeline.clips.length-2 && !endCard && <Img src={ui} style={{position:'absolute',left:'14%',top:'22%',width:'72%',height:'38%',objectFit:'contain'}}/>}
      {!endCard && <div style={{position:'absolute',left:'10%',right:'12%',bottom:'23%',textAlign:'center',fontSize:54*scale,fontWeight:700,lineHeight:1.2,background:'#171513',padding:22*scale,borderRadius:12*scale}}>{clip.caption}</div>}
    </Sequence>)}
    <Audio src={voice} />
    {brand?<Img src={brand} style={{position:'absolute',top:'9%',left:'10%',width:'40%',height:'10%',objectFit:'contain'}}/>:<div style={{position:'absolute',top:'9%',left:'10%',fontSize:40*scale,fontWeight:700}}>alchify</div>}
    {endCard && <AbsoluteFill style={{backgroundColor:'#171513',justifyContent:'center',padding:'12%'}}>
      {brand?<Img src={brand} style={{width:'70%',height:200*scale,objectFit:'contain',marginBottom:60*scale}}/>:<div style={{fontSize:110*scale,fontWeight:700,marginBottom:60*scale}}>alchify</div>}
      <div style={{fontSize:64*scale,lineHeight:1.2}}>{timeline.cta}</div>
    </AbsoluteFill>}
  </AbsoluteFill>;
};
