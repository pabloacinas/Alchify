import json
import os
from pathlib import Path
import shutil
import subprocess
import wave

from .domain import QAEvaluation


def ffmpeg():
    configured = os.getenv("STUDIO_FFMPEG_PATH") or shutil.which("ffmpeg")
    if configured:
        return configured
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def probe(path):
    executable=os.getenv("STUDIO_FFPROBE_PATH") or shutil.which("ffprobe")
    if not executable:
        candidates=list((Path(__file__).parents[1]/"node_modules/@remotion").glob("compositor-*/ffprobe*"))
        executable=str(candidates[0]) if candidates else None
    if not executable:
        return None
    return json.loads(run([executable,"-v","error","-show_streams","-show_format","-of","json",path]))


def run(args, timeout=300):
    result = subprocess.run([str(a) for a in args], capture_output=True, timeout=timeout)
    if result.returncode:
        raise ValueError(result.stderr.decode(errors="replace")[-3000:])
    return result.stdout


def validate_media(path):
    run([ffmpeg(), "-v", "error", "-xerror", "-i", path, "-f", "null", "-"], timeout=120)


def wav_info(path):
    with wave.open(str(path), "rb") as w:
        return w.getframerate(), w.getnframes()


def join_wavs(paths, output):
    cursor, ends = 0, []
    with wave.open(str(output), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(48000)
        for path in paths:
            with wave.open(str(path), "rb") as src:
                if (src.getnchannels(), src.getsampwidth(), src.getframerate()) != (1, 2, 48000):
                    raise ValueError("Audio de voz incompatible; se requiere PCM mono 48 kHz")
                out.writeframes(src.readframes(src.getnframes()))
                cursor += src.getnframes()
                ends.append(cursor)
    return ends


def fixture_still(path, label, index):
    from PIL import Image, ImageDraw, ImageFont
    colors = ["#a85229", "#2f6a4f", "#292622", "#70685f"]
    im = Image.new("RGB", (360, 640), colors[index % 4])
    draw = ImageDraw.Draw(im)
    draw.rectangle((24, 24, 336, 616), outline="#f6f0e4", width=2)
    font = ImageFont.load_default(size=22)
    draw.text((42, 240), "ALCHIFY\nFIXTURE / TEST", font=font, fill="white", spacing=14)
    draw.text((42, 350), label[:22], font=font, fill="white")
    im.save(path)


def fixture_video(still, output, seconds):
    run([ffmpeg(), "-y", "-v", "error", "-loop", "1", "-i", still,
         "-t", seconds, "-r", "24", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", output])


def timestamp(seconds):
    millis = round(seconds*1000)
    return f"{millis//3600000:02}:{millis//60000%60:02}:{millis//1000%60:02},{millis%1000:03}"


def mix_audio(voice,music,output,duration):
    args=[ffmpeg(),"-y","-v","error","-i",voice]
    if music:
        args += ["-stream_loop","-1","-i",music,"-filter_complex",
            "[0:a]asplit=2[main][side];[1:a]volume=0.12[music];[music][side]sidechaincompress=threshold=0.02:ratio=8:attack=20:release=400[duck];[main][duck]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-16:TP=-1:LRA=11[a]","-map","[a]"]
    else:
        args += ["-af","loudnorm=I=-16:TP=-1:LRA=11"]
    args += ["-t",duration,"-ar","48000","-ac","1","-c:a","pcm_s16le",output]
    run(args)


def overlay_image(timeline,caption,output,brand=None,ui=None,end_card=False):
    from PIL import Image,ImageDraw,ImageFont
    width,height=timeline.width,timeline.height
    im=Image.new("RGBA",(width,height),(23,21,19,255) if end_card else (0,0,0,0))
    draw=ImageDraw.Draw(im)
    scale=width/1080
    font=ImageFont.load_default(size=max(14,round((64 if end_card else 52)*scale)))
    left,right=round(width*.10),round(width*.88)
    if brand:
        logo=Image.open(brand).convert("RGBA");logo.thumbnail((round(width*.4),round(height*.1)))
        im.alpha_composite(logo,(left,round(height*.09)))
    else:
        draw.text((left,round(height*.09)),"alchify",font=font,fill="white")
    if ui and not end_card:
        screen=Image.open(ui).convert("RGBA");screen.thumbnail((round(width*.72),round(height*.38)))
        im.alpha_composite(screen,((width-screen.width)//2,round(height*.22)))
    words=caption.split(); lines=[];line=""
    for word in words:
        candidate=(line+" "+word).strip()
        if draw.textlength(candidate,font=font)>right-left and line:
            lines.append(line);line=word
        else:line=candidate
    if line:lines.append(line)
    line_height=round(font.size*1.35)
    y=round(height*.45) if end_card else round(height*.77)-line_height*len(lines)
    if not end_card:
        draw.rounded_rectangle((left-10,y-10,right+10,y+line_height*len(lines)+10),radius=round(12*scale),fill=(23,21,19,245))
    for line in lines:
        draw.text((left,y),line,font=font,fill="white");y+=line_height
    im.save(output)


def render(project, library, output_dir, engine="ffmpeg"):
    timeline = project.timeline
    output_dir.mkdir(parents=True, exist_ok=True)
    captions = "\n\n".join(f"{i+1}\n{timestamp(c.start_frame/timeline.fps)} --> {timestamp((c.start_frame+c.duration_frames)/timeline.fps)}\n{c.caption}" for i, c in enumerate(timeline.clips)) + "\n"
    (output_dir / "captions.srt").write_text(captions, encoding="utf-8")
    # Resolve and verify every file before rendering; no network in renderer.
    paths = [library.resolve(c.ref) for c in timeline.clips]
    original_voice = library.resolve(timeline.voice)
    music=library.resolve(timeline.music) if timeline.music else None
    brand=library.resolve(timeline.brand) if timeline.brand else None
    ui=library.resolve(timeline.ui) if timeline.ui else None
    voice=output_dir / "mix.wav"
    mix_audio(original_voice,music,voice,timeline.duration_frames/timeline.fps)
    output = output_dir / "final.mp4"
    if engine == "remotion":
        props = {"timeline": timeline.model_dump(mode="json"), "clips": [str(p) for p in paths], "voice": str(voice), "output": str(output),"brand":str(brand) if brand else None,"ui":str(ui) if ui else None}
        props_path = output_dir / "render-input.json"
        props_path.write_text(json.dumps(props), encoding="utf-8")
        entry = Path(__file__).resolve().parents[1] / "render" / "render.mjs"
        run(["node", entry, props_path], timeout=900)
    else:
        # Baseline deterministic renderer; Remotion supplies branded UI/CTA composition.
        args = [ffmpeg(), "-y", "-v", "error"]
        for path in paths:
            args += ["-i", path]
        args += ["-i", voice]
        overlay_paths=[]
        for i,c in enumerate(timeline.clips):
            path=output_dir / f"caption-{i}.png"
            overlay_image(timeline,c.caption,path,brand,ui if i==len(paths)-2 else None)
            overlay_paths.append(path)
        end_card=output_dir / "end-card.png"
        overlay_image(timeline,timeline.cta,end_card,brand,end_card=True)
        overlay_paths.append(end_card)
        for path in overlay_paths:
            args += ["-loop","1","-i",path]
        filters = []
        for i, c in enumerate(timeline.clips):
            filters.append(f"[{i}:v]trim=start={c.trim_start_frame/timeline.fps}:duration={c.duration_frames/timeline.fps},setpts=PTS-STARTPTS,scale={timeline.width}:{timeline.height}:force_original_aspect_ratio=decrease,pad={timeline.width}:{timeline.height}:(ow-iw)/2:(oh-ih)/2,fps={timeline.fps},setsar=1[v{i}]")
        filters.append("".join(f"[v{i}]" for i in range(len(paths))) + f"concat=n={len(paths)}:v=1:a=0[base0]")
        for i,c in enumerate(timeline.clips):
            filters.append(f"[base{i}][{len(paths)+1+i}:v]overlay=enable='between(t,{c.start_frame/timeline.fps},{(c.start_frame+c.duration_frames)/timeline.fps})'[base{i+1}]")
        filters.append(f"[base{len(paths)}][{2*len(paths)+1}:v]overlay=enable='gte(t,{max(0,timeline.duration_frames/timeline.fps-2)})'[v]")
        args += ["-filter_complex_threads", "1", "-filter_complex", ";".join(filters), "-map", "[v]", "-map", f"{len(paths)}:a", "-t", timeline.duration_frames/timeline.fps, "-c:v", "libx264", "-threads", "1", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p", "-c:a", "aac", "-ar", "48000", "-movflags", "+faststart", output]
        run(args, timeout=900)
    validate_media(output)
    metadata=probe(output)
    failures=[]
    if metadata:
        video=next((s for s in metadata["streams"] if s["codec_type"]=="video"),None)
        audio=next((s for s in metadata["streams"] if s["codec_type"]=="audio"),None)
        if not video or (video["width"],video["height"])!=(timeline.width,timeline.height):failures.append("Resolución incorrecta")
        if not audio:failures.append("Pista de audio ausente")
        if abs(float(metadata["format"]["duration"])-timeline.duration_frames/timeline.fps)>2/timeline.fps:failures.append("Duración incorrecta")
        (output_dir/"probe.json").write_text(json.dumps(metadata,indent=2),encoding="utf-8")
    if failures:raise ValueError("; ".join(failures))
    return output, QAEvaluation(evaluator="media-technical-v1", scores={"decodable": 1}, confidence=1,
        evidence=["Decodificación completa sin errores", "Duración, resolución y audio verificados con ffprobe" if metadata else "ffprobe no instalado: dimensiones y duración pendientes", "Revisión visual y de loudness independiente requerida"])
