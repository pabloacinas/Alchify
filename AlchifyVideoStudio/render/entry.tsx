import React from 'react';
import {Composition, registerRoot} from 'remotion';
import {Reel, type ReelProps} from './composition';

const defaults: ReelProps = {timeline:{width:360,height:640,fps:24,duration_frames:96,cta:'Descubre Alchify',clips:[]},clips:[],voice:''};
const Root = () => <Composition id="AlchifyReel" component={Reel} defaultProps={defaults} width={360} height={640} fps={24} durationInFrames={96}
  calculateMetadata={({props})=>({width:props.timeline.width,height:props.timeline.height,fps:props.timeline.fps,durationInFrames:props.timeline.duration_frames})} />;
registerRoot(Root);
