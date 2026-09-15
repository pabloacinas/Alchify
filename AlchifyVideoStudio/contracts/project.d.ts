/* Generated from Pydantic. Run python -m studio.cli schemas then node scripts/contracts.mjs. */

export type SchemaVersion = 1;
export type Id = string;
export type Revision = number;
export type Mode = "fixture" | "vertex";
export type Status = string;
export type Title = string;
export type Objective = string;
export type Audience = string;
/**
 * @maxItems 10
 */
export type ProductClaims =
  | []
  | [string]
  | [string, string]
  | [string, string, string]
  | [string, string, string, string]
  | [string, string, string, string, string]
  | [string, string, string, string, string, string]
  | [string, string, string, string, string, string, string]
  | [string, string, string, string, string, string, string, string]
  | [string, string, string, string, string, string, string, string, string]
  | [string, string, string, string, string, string, string, string, string, string];
export type Cta = string;
export type Language = string;
export type DurationSeconds = number;
export type SpeechMode = "voiceover" | "native_dialogue" | "lipsync";
export type AssetId = string;
export type Version = number;
export type Sha256 = string;
export type Role =
  | "character"
  | "location"
  | "ui"
  | "brand"
  | "voice"
  | "music"
  | "sfx"
  | "first_frame"
  | "last_frame"
  | "clip"
  | "render";
export type AssetRefs = AssetReference[];
export type ProjectMicrousd = number;
export type SceneMicrousd = number;
export type MaxRetries = number;
/**
 * @minItems 2
 * @maxItems 12
 */
export type Blocks =
  | [ScriptBlock, ScriptBlock]
  | [ScriptBlock, ScriptBlock, ScriptBlock]
  | [ScriptBlock, ScriptBlock, ScriptBlock, ScriptBlock]
  | [ScriptBlock, ScriptBlock, ScriptBlock, ScriptBlock, ScriptBlock]
  | [ScriptBlock, ScriptBlock, ScriptBlock, ScriptBlock, ScriptBlock, ScriptBlock]
  | [ScriptBlock, ScriptBlock, ScriptBlock, ScriptBlock, ScriptBlock, ScriptBlock, ScriptBlock]
  | [ScriptBlock, ScriptBlock, ScriptBlock, ScriptBlock, ScriptBlock, ScriptBlock, ScriptBlock, ScriptBlock]
  | [
      ScriptBlock,
      ScriptBlock,
      ScriptBlock,
      ScriptBlock,
      ScriptBlock,
      ScriptBlock,
      ScriptBlock,
      ScriptBlock,
      ScriptBlock
    ]
  | [
      ScriptBlock,
      ScriptBlock,
      ScriptBlock,
      ScriptBlock,
      ScriptBlock,
      ScriptBlock,
      ScriptBlock,
      ScriptBlock,
      ScriptBlock,
      ScriptBlock
    ]
  | [
      ScriptBlock,
      ScriptBlock,
      ScriptBlock,
      ScriptBlock,
      ScriptBlock,
      ScriptBlock,
      ScriptBlock,
      ScriptBlock,
      ScriptBlock,
      ScriptBlock,
      ScriptBlock
    ]
  | [
      ScriptBlock,
      ScriptBlock,
      ScriptBlock,
      ScriptBlock,
      ScriptBlock,
      ScriptBlock,
      ScriptBlock,
      ScriptBlock,
      ScriptBlock,
      ScriptBlock,
      ScriptBlock,
      ScriptBlock
    ];
export type Id1 = string;
export type Purpose = "hook" | "problem" | "solution" | "proof" | "demonstration" | "benefit" | "cta";
export type Text = string;
export type Action = string;
export type SampleRate = number;
export type SampleCount = number;
export type Provider = string;
export type VoiceId = string;
export type Id2 = string;
export type Text1 = string;
export type StartSample = number;
export type EndSample = number;
export type Segments = VoiceSegment[];
export type Id3 = string;
export type Purpose1 = string;
export type VoiceSegmentId = string;
export type ActorId = string | null;
export type Location = string;
export type Action1 = string;
export type ShotType = string;
export type CameraMotion = string;
export type Lighting = string;
export type Style = string;
export type Operation = "text_to_video" | "image_to_video";
export type IdentityCritical = boolean;
export type ReferenceCount = number;
export type FirstLastFrame = boolean;
export type NativeAudio = boolean;
export type DurationSeconds1 = number;
export type Resolution = "720p" | "1080p";
export type AspectRatio = "9:16" | "16:9";
export type QualityTier = "draft" | "standard" | "final";
export type Refs = AssetReference[];
export type Evaluator = string;
export type Confidence = number;
export type HardFailures = string[];
export type Evidence = string[];
export type Id4 = string;
export type Provider1 = string;
export type Model = string;
export type OperationId = string;
export type Prompt = string;
export type Inputs = AssetReference[];
export type EstimatedMicrousd = number;
export type ActualMicrousd = number | null;
export type LatencySeconds = number;
export type Takes = GenerationTake[];
export type SelectedTakeId = string | null;
export type ModelOverride = string | null;
export type Scenes = Scene[];
export type Fps = number;
export type Fps1 = number;
export type Width = number;
export type Height = number;
export type DurationFrames = number;
export type SceneId = string;
export type StartFrame = number;
export type DurationFrames1 = number;
export type TrimStartFrame = number;
export type Caption = string;
export type Clips = TimelineClip[];
export type Cta1 = string;
export type ManifestSha256 = string;
export type Engine = string;

export interface VideoProject {
  schema_version: SchemaVersion;
  id: Id;
  revision: Revision;
  mode: Mode;
  status: Status;
  brief: CreativeBrief;
  script: Script | null;
  voice: VoiceTrack | null;
  plan: ShotPlan | null;
  timeline: Timeline | null;
  render: RenderOutput | null;
}
export interface CreativeBrief {
  title: Title;
  objective: Objective;
  audience: Audience;
  product_claims: ProductClaims;
  cta: Cta;
  language: Language;
  duration_seconds: DurationSeconds;
  speech_mode: SpeechMode;
  asset_refs: AssetRefs;
  budget: BudgetPolicy;
}
export interface AssetReference {
  asset_id: AssetId;
  version: Version;
  sha256: Sha256;
  role: Role;
}
export interface BudgetPolicy {
  project_microusd: ProjectMicrousd;
  scene_microusd: SceneMicrousd;
  max_retries: MaxRetries;
}
export interface Script {
  blocks: Blocks;
}
export interface ScriptBlock {
  id: Id1;
  purpose: Purpose;
  text: Text;
  action: Action;
}
export interface VoiceTrack {
  ref: AssetReference;
  sample_rate: SampleRate;
  sample_count: SampleCount;
  provider: Provider;
  voice_id: VoiceId;
  segments: Segments;
}
export interface VoiceSegment {
  id: Id2;
  text: Text1;
  start_sample: StartSample;
  end_sample: EndSample;
}
export interface ShotPlan {
  scenes: Scenes;
  fps: Fps;
}
export interface Scene {
  id: Id3;
  purpose: Purpose1;
  voice_segment_id: VoiceSegmentId;
  actor_id: ActorId;
  location: Location;
  action: Action1;
  shot_type: ShotType;
  camera_motion: CameraMotion;
  lighting: Lighting;
  style: Style;
  requirements: ModelRequirements;
  refs: Refs;
  storyboard: AssetReference | null;
  storyboard_qa: QAEvaluation | null;
  takes: Takes;
  selected_take_id: SelectedTakeId;
  model_override: ModelOverride;
}
export interface ModelRequirements {
  operation: Operation;
  identity_critical: IdentityCritical;
  reference_count: ReferenceCount;
  first_last_frame: FirstLastFrame;
  native_audio: NativeAudio;
  duration_seconds: DurationSeconds1;
  resolution: Resolution;
  aspect_ratio: AspectRatio;
  quality_tier: QualityTier;
}
export interface QAEvaluation {
  evaluator: Evaluator;
  scores: Scores;
  confidence: Confidence;
  hard_failures: HardFailures;
  evidence: Evidence;
}
export interface Scores {
  [k: string]: number;
}
export interface GenerationTake {
  id: Id4;
  provider: Provider1;
  model: Model;
  operation_id: OperationId;
  prompt: Prompt;
  inputs: Inputs;
  output: AssetReference;
  estimated_microusd: EstimatedMicrousd;
  actual_microusd: ActualMicrousd;
  latency_seconds: LatencySeconds;
  qa: QAEvaluation;
}
export interface Timeline {
  fps: Fps1;
  width: Width;
  height: Height;
  duration_frames: DurationFrames;
  clips: Clips;
  voice: AssetReference;
  cta: Cta1;
  music: AssetReference | null;
  brand: AssetReference | null;
  ui: AssetReference | null;
}
export interface TimelineClip {
  scene_id: SceneId;
  ref: AssetReference;
  start_frame: StartFrame;
  duration_frames: DurationFrames1;
  trim_start_frame: TrimStartFrame;
  caption: Caption;
}
export interface RenderOutput {
  ref: AssetReference;
  manifest_sha256: ManifestSha256;
  engine: Engine;
  qa: QAEvaluation;
}
