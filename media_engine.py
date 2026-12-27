"""Composição local, sem rede. Medidas de estilo em unidades de uma tela de 1080 px."""
import io
import json
import math
import os
import re
import subprocess as sp
import tempfile
from fractions import Fraction
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageOps, ImageFont

INPUT = ["-protocol_whitelist", "file", "-format_whitelist", "mov,matroska,webm,avi"]
FF = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y", "-threads", "2",
      "-filter_threads", "2", "-filter_complex_threads", "2"]


def run(cmd, timeout=120):
    try:
        return sp.run(cmd, stdout=sp.PIPE, stderr=sp.PIPE, timeout=timeout, check=True).stdout
    except FileNotFoundError as exc:
        raise RuntimeError("Instale FFmpeg e FFprobe no PATH.") from exc
    except (sp.TimeoutExpired, sp.CalledProcessError) as exc:
        raise ValueError("Não foi possível ler a mídia. Confira a integridade e os codecs.") from exc


def probe(path):
    info = json.loads(run(["ffprobe", "-v", "error", *INPUT, "-show_streams", "-show_format",
                           "-of", "json", str(Path(path).resolve())]))
    streams = info["streams"]
    vid = next((s for s in streams if s["codec_type"] == "video" and
                not s.get("disposition", {}).get("attached_pic")), None)
    if not vid:
        raise ValueError("O arquivo não possui uma faixa de vídeo.")
    audio = next((s for s in streams if s["codec_type"] == "audio"), {})
    fmt = info["format"]
    duration = float(vid.get("duration") or fmt.get("duration") or 0)
    width, height = vid["width"], vid["height"]
    if not (0 < duration <= 86400 and min(width, height) > 0 and width*height <= 36000000):
        raise ValueError("Confira as dimensões e a duração (até 24 horas).")
    rotation = int(next((s["rotation"] for s in vid.get("side_data_list", []) if "rotation" in s),
                        vid.get("tags", {}).get("rotate", 0))) % 360
    if rotation in (90, 270):
        width, height = height, width
    try:
        fps = float(Fraction(vid["avg_frame_rate"]))
    except (KeyError, ZeroDivisionError, ValueError):
        fps = 0
    return dict(width=width, height=height, duration=duration, audio=bool(audio),
                audio_codec=audio.get("codec_name"), codec=vid.get("codec_name"),
                audio_duration=float(audio.get("duration") or 0), fps=round(fps, 4),
                bitrate=int(fmt.get("bit_rate") or 0), size=int(fmt["size"]), rotation=rotation,
                orientation="Quadrado" if width == height else "Vertical" if width < height else "Horizontal",
                aspect=f"{Fraction(width, height).numerator}:{Fraction(width, height).denominator}")


def thumbnail(path, out):
    run([*FF, *INPUT, "-i", str(Path(path).resolve()), "-map", "0:V:0", "-frames:v", "1",
         "-vf", "scale=560:560:force_original_aspect_ratio=decrease,setsar=1",
         "-q:v", "3", str(out)])
    if not Path(out).is_file() or not Path(out).stat().st_size:
        raise ValueError("Não foi possível obter a miniatura.")


def stamp(seconds):
    m, ms = divmod(round(seconds * 1000), 60000)
    return f"{m//60:02}:{m%60:02}:{ms//1000:02},{ms%1000:03}"


def transcribe(path, language="pt"):
    weights = os.environ.get("ZFLOW_WHISPER_MODEL")
    if not weights or not Path(weights).is_dir():
        raise ValueError("Configure ZFLOW_WHISPER_MODEL com uma pasta local de modelo faster-whisper ou importe SRT/VTT.")
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise ValueError("Instale faster-whisper ou importe SRT/VTT.") from exc
    if not probe(path)["audio"]:
        raise ValueError("O vídeo não tem áudio.")
    model = WhisperModel(weights, device="cpu", compute_type="int8", cpu_threads=2, local_files_only=True)
    segments, _ = model.transcribe(str(path), language=None if language == "auto" else "pt")
    return "\n\n".join(f"{i}\n{stamp(s.start)} --> {stamp(s.end)}\n{s.text.strip()}"
                       for i, s in enumerate(segments, 1))


def number(c, key, default, lo, hi):
    try:
        value = float(c.get(key, default))
    except (TypeError, ValueError):
        raise ValueError("Revise os campos numéricos.") from None
    if not math.isfinite(value):
        raise ValueError("Número inválido.")
    return min(hi, max(lo, value))


def color(c, key, default):
    v = str(c.get(key))
    return v if re.fullmatch("#[a-fA-F0-9]{6}", v) else default


def font(c, size, bold=False):
    face = {"serif": ("DejaVuSerif", "times"), "mono": ("DejaVuSansMono", "cour")}.get(
        c.get("font"), ("DejaVuSans", "arial"))
    for name in [face[0] + ("-Bold" if bold else ""), face[1] + ("bd" if bold else "")]:
        try:
            return ImageFont.truetype(name + ".ttf", size=max(8, size))
        except OSError:
            continue
    return ImageFont.load_default(size=max(8, size))


def salient_center(path, start, rotate):
    """Centro ponderado por contraste de uma amostra; não detecta rostos."""
    frame = run([*FF, *INPUT, "-ss", str(start), "-i", str(path), "-map", "0:V:0",
                 "-frames:v", "1", "-vf", "scale=128:128" + rotate,
                 "-c:v", "png", "-f", "image2pipe", "pipe:1"])
    details = Image.open(io.BytesIO(frame)).convert("L").filter(ImageFilter.FIND_EDGES)
    total, x, y = 0, 0, 0
    for j in range(3,125):
        for i in range(3,125):
            weight = max(details.getpixel((i,j))-28,0)
            total += weight
            x += weight*i
            y += weight*j
    return (x/total/127, y/total/127) if total else (0.5,0.5)


def plate(c, width, height, source_width, source_height, folder):
    ratio = min(width, height)/1080
    def px(key, default, limit):
        return round(ratio * number(c, key, default, 0, limit))
    margin = px("margin", 0, 300)
    title = str(c.get("headline") or "").strip()[:180]
    footer = str(c.get("footer") or "").strip()[:100]
    name = str(c.get("name") or "").strip()[:70]
    handle = str(c.get("handle") or "").strip().lstrip("@")[:60]
    logo = c.get("logo_path")
    profile = bool(name or handle or isinstance(logo, Path)) and c.get("profile", True)
    bg, fg = color(c, "bg", "#10151f"), color(c, "fg", "#ffffff")
    blur = c.get("mode") == "blur"
    image = Image.new("RGBA", (width, height), bg if not blur else (0, 0, 0, 0))
    if c.get("mode") == "gradient":
        image = ImageOps.colorize(Image.linear_gradient("L"), bg, color(c,"accent","#7657ff")).resize(
            image.size).convert("RGBA")
    if c.get("mode") == "image":
        if not isinstance(c.get("background_path"), Path):
            raise ValueError("Envie uma imagem para personalizar o fundo.")
        with Image.open(c["background_path"]) as base:
            image.alpha_composite(ImageOps.fit(base.convert("RGBA"), image.size))
    text_layer = Image.new("RGBA",image.size)
    d = ImageDraw.Draw(text_layer)
    cursor = margin
    gap = px("gap", 20, 100)
    def label(t, x, y, f, ink, lines=1):
        rest = t.replace("\n", " ").strip()
        for i in range(lines):
            n = len(rest)
            while n and d.textlength(rest[:n] + ("..." if n < len(rest) and i == lines-1 else ""), font=f) > width-margin-x:
                n -= 1
            if n < len(rest) and i != lines-1:
                n = max(rest.rfind(" ", 0, n), 0) or n
            piece = rest[:n] + ("..." if n < len(rest) and i == lines-1 else "")
            d.text((x, y), piece, font=f, fill=ink, anchor="lt", stroke_width=int(blur), stroke_fill="black")
            rest = rest[n:].strip()
            y += round(f.size*1.25)
            if not rest:
                break
        return y
    if profile:
        size = max(8, px("avatar", 88, 240))
        mask = Image.new("L",(size,size))
        ImageDraw.Draw(mask).ellipse((0,0,size-1,size-1), fill=255)
        if isinstance(logo, Path):
            with Image.open(logo) as original:
                avatar = ImageOps.fit(original.convert("RGBA"), mask.size)
            layer = Image.new("RGBA", mask.size)
            layer.paste(avatar, mask=mask)
            text_layer.alpha_composite(layer, (margin,cursor))
        else:
            d.ellipse((margin,cursor,margin+size,cursor+size),fill=color(c,"accent","#7657ff"))
            d.text((margin+size/2,cursor+size/2), (name or handle or "Z")[0].upper(),
                   anchor="mm", font=font(c, size//2, True), fill="white")
        x = margin+size+gap
        y = label(name, x, cursor, font(c, px("nameSize",38,90),True), fg) if name else cursor
        if handle:
            y = label("@"+handle, x, y, font(c, px("userSize",29,70)), color(c,"muted","#94a3b8"))
        cursor = max(cursor+size,y)+gap
    if title:
        cursor = label(title, margin, cursor, font(c, px("titleSize",40,96),True),fg,3)+gap
    bottom = height-margin
    if footer:
        bottom -= px("footerSize",34,72)+gap
        label(footer, margin,bottom,font(c,px("footerSize",34,72)),fg)
        bottom -= gap
    cursor = max(cursor,px("header",0,900))
    if bottom-cursor < height*.1:
        raise ValueError("Reduza margens, cabeçalho ou textos para caber no formato escolhido.")
    frame_w,frame_h = width-2*margin,bottom-cursor
    fill = c.get("mode") in ("fill", "smart")
    scale = (max if fill else min)(frame_w/source_width,frame_h/source_height)*number(c,"zoom",1,0.25,4)
    sw, sh = [max(2,round(v*scale/2)*2) for v in (source_width,source_height)]
    w,h = [max(2,min(a,b)//2*2) for a,b in ((frame_w,sw),(frame_h,sh))]
    fx,fy = [number(c,k,50,0,100)/100 for k in ("x","y")]
    if c.get("mode") == "smart":
        fx,fy = [max(0,min(1,(focus*dim-area/2)/(dim-area))) if dim>area else 0.5
                 for focus,dim,area in zip(c["_focus"],(sw,sh),(w,h))]
    left,top = margin+round((frame_w-w)*fx),cursor+round((frame_h-h)*fy)
    # Mantenha nome e créditos junto ao vídeo mesmo com originais horizontais.
    if profile or title:
        offset = 0 if c.get("pinText") else top-cursor
        image.alpha_composite(text_layer.crop((0,0,width,cursor)),(0,offset))
    if footer:
        offset = bottom if c.get("pinText") else top+h
        image.alpha_composite(text_layer.crop((0,bottom,width,height)),(0,offset))
    d = ImageDraw.Draw(image)
    cx,cy = [min(src-1,max(0,round((src-v/scale)*p))) for src,v,p in
             ((source_width,w,fx),(source_height,h,fy))]
    cw,ch = min(source_width-cx,max(1,round(w/scale))),min(source_height-cy,max(1,round(h/scale)))
    box = (left,top,left+w-1,top+h-1)
    radius,border,shadow = px("radius",0,200),px("border",0,40),px("shadow",0,70)
    if shadow:
        shade = Image.new("RGBA",image.size)
        ImageDraw.Draw(shade).rounded_rectangle(box,radius,fill=(0,0,0,170))
        image.alpha_composite(shade.filter(ImageFilter.GaussianBlur(shadow)))
    if border:
        d.rounded_rectangle((left-border,top-border,left+w-1+border,top+h-1+border),
                            radius+border,fill=color(c,"accent","#7657ff"))
    d.rounded_rectangle(box,radius,fill=(0,0,0,0))
    if blur and radius:
        matte = Image.new("L",(w,h))
        ImageDraw.Draw(matte).rounded_rectangle((0,0,w-1,h-1),radius,fill=255)
        matte.save(folder/"mask.png")
    image.save(folder/"overlay.png")
    return f"crop={cw}:{ch}:{cx}:{cy}:exact=1,scale={w}:{h},setsar=1",left,top


def ass_time(seconds):
    m,cs = divmod(round(seconds*100),6000)
    return f"{m//60}:{m%60:02}:{cs//100:02}.{cs%100:02}"


def captions(c, w, h, start, speed, folder):
    raw = str(c.get("srt") or "").strip().replace("\r","")
    if not raw:
        return ""
    if len(raw)>500000:
        raise ValueError("Use uma legenda de até 500 mil caracteres.")
    def ink(key, default):
        v = color(c,key,default)
        return "&H00"+v[5:]+v[3:5]+v[1:3]
    def sec(s):
        parts = s.replace(",",".").split(":")
        return sum(float(n)*60**i for i,n in enumerate(reversed(parts)))
    face = {"serif":"Times New Roman","mono":"Courier New"}.get(c.get("font"),"Arial")
    size = round(min(w,h)*number(c,"subSize",60,12,160)/1080)
    offset = round(h*number(c,"subOffset",16,0,90)/100)
    edge = round(number(c,"outline",3,0,12)*w/1080)
    shade = round(number(c,"subShadow",1,0,10)*w/1080)
    style = 3 if c.get("box") else 1
    text = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
ScaledBorderAndShadow: yes
[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: Default,{face},{size},{ink('subColor','#ffffff')},{ink('accent','#7657ff')},&H00000000,&H55000000,-1,0,0,0,100,100,0,0,{style},{edge},{shade},2,{w//16},{w//16},{offset},1
[Events]
Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text
"""
    entries = []
    for block in re.split(r"\n\s*\n",raw):
        timestamp = r"((?:\d{1,3}:)?\d{2}:\d{2}[.,]\d{1,3})"
        match = re.search(r"^"+timestamp+r"[ \t]*-->[ \t]*"+timestamp+r"[^\n]*\n(.+)",block,re.S|re.M)
        if not match:
            continue
        a,b = [(sec(m.strip())-start)/speed for m in match.groups()[:2]]
        if b <= max(a,0):
            continue
        words = re.sub(r"[\\{}]","",match[3]).split()
        if not words:
            continue
        if sum(map(len,words))>1800:
            raise ValueError("Divida falas muito longas em blocos menores.")
        count = int(number(c,"words",6,1,30))
        if c.get("karaoke"):
            words=[r"{\k%d}"%max(1,round((b-a)*100/len(words)))+word for word in words]
        line = r"\N".join(" ".join(words[i:i+count]) for i in range(0,len(words),count))
        if c.get("fade"):
            line = r"{\fad(90,90)}"+line
        entries.append(f"Dialogue: 0,{ass_time(max(0,a))},{ass_time(b)},Default,,0,0,0,,{line}\n")
    if not entries:
        raise ValueError("Revise os horários e o texto da legenda SRT ou VTT.")
    (folder/"captions.ass").write_text(text+"".join(entries),encoding="utf-8")
    return ",ass=captions.ass"


def render(path, out, config, progress=lambda percent: None):
    """Produz MP4 e só retorna após sondagem e decodificação integral.

    Configuração da composição (os campos são opcionais).
    - width, height em pixels pares. start e end em segundos do original,
      end=0 usa até o fim. speed 0,5 a 2, volume em %, rotation 0/90/180/270.
    - mode fit, fill, smart, gradient, image ou blur. zoom é multiplicador;
      x e y são a posição em % da folga ou da área recortada.
    - bg, fg, muted, accent e subColor usam #RRGGBB. margin, border, radius,
      shadow, header, avatar, gap e tamanhos de fonte são proporcionais a 1080.
    - profile, name, handle, headline e footer compõem o perfil e os créditos.
      logo_path e background_path só aceitam Path confiável atribuído no servidor.
    - srt aceita SRT/WebVTT no tempo original. subOffset é a distância em %
      da base. karaoke divide o tempo da fala por palavra (aproximação).
    - _preview limita a seis segundos de saída sem alterar a composição.
    """
    c = dict(config or {})
    if c.get("font", "sans") not in ("sans", "serif", "mono"):
        raise ValueError("Fonte inválida.")
    path, out = Path(path).resolve(), Path(out).resolve()
    if path == out:
        raise ValueError("O original deve ser preservado.")
    meta = probe(path)
    width = int(number(c,"width",1080,128,3840))//2*2
    height = int(number(c,"height",1920,128,3840))//2*2
    if width*height>8294400:
        raise ValueError("Resolução acima do limite de 4K.")
    start = number(c,"start",0,0,meta["duration"])
    end = number(c,"end",0,0,meta["duration"]) or meta["duration"]
    speed = number(c,"speed",1,0.5,2)
    if end<=start:
        raise ValueError("O fim deve ser posterior ao início.")
    duration = min(end-start,6*speed if c.get("_preview") else end-start)
    rotation = int(number(c,"rotation",0,0,270))
    rotate = {90:",transpose=1",180:",hflip,vflip",270:",transpose=2"}.get(rotation,"")
    iw,ih = meta["width"],meta["height"]
    if rotation in (90,270):
        iw,ih=ih,iw
    with tempfile.TemporaryDirectory() as tmp:
        folder=Path(tmp)
        if c.get("mode") == "smart":
            c["_focus"]=salient_center(path,start,rotate)
        crop,left,top = plate(c,width,height,iw,ih,folder)
        sub = captions(c,width,height,start,speed,folder)
        graph = f"[0:V:0]setpts=(PTS-STARTPTS)/{speed}{rotate}"
        if speed != 1 or meta["fps"]>60:
            graph += f",fps={min(60,max(1,meta['fps'] or 30))}"
        mask = (folder/"mask.png").exists()
        if c.get("mode") == "blur":
            if mask:
                crop += "[sharp0];[sharp0][2:v]alphamerge"
            sigma = number(c,"blur",24,1,100)
            graph += (f",split=2[base][active];[base]crop=w='max(2,min(iw,ih*{width}/{height}))':"
                      f"h='max(2,min(ih,iw*{height}/{width}))',scale={width}:{height},setsar=1,gblur=sigma={sigma}[bg];"
                      f"[active]{crop}[sharp];[bg][sharp]overlay={left}:{top}:shortest=1")
        else:
            graph += f",{crop},pad={width}:{height}:{left}:{top}"
        graph += f"[video];[video][1:v]overlay=0:0{sub},format=yuv420p[v]"
        args = [*FF, "-xerror", *INPUT, "-ss", str(start), "-t", str(duration), "-i", str(path),
                "-i","overlay.png",*(["-i","mask.png"] if mask else []),"-filter_complex",graph,"-map","[v]"]
        if meta["audio"]:
            volume=number(c,"volume",100,0,300)/100
            args.extend(["-map","0:a:0","-af",f"asetpts=PTS-STARTPTS,atempo={speed},volume={volume},apad",
                         "-c:a","aac","-b:a","160k","-ac","2"])
        args.extend(["-t",str(duration/speed),"-fps_mode","cfr","-r",str(min(60,max(1,meta["fps"] or 30))),"-c:v","libx264","-preset","veryfast","-crf","20",
                     "-threads","2","-movflags","+faststart","-progress","pipe:1","-f","mp4",str(out)])
        with (folder/"ffmpeg.log").open("w+b") as log:
            with sp.Popen(args,cwd=folder,stdout=sp.PIPE,stderr=log,text=True) as proc:
                try:
                    last=-1
                    for line in proc.stdout:
                        if line.startswith("out_time_us=") and line[12:].strip().isdigit():
                            p=min(98,int(int(line[12:])*speed/10000/duration))
                            if p>last:
                                progress(p)
                                last=p
                    if proc.wait():
                        raise ValueError("Falha na renderização. Confira a mídia e a instalação do FFmpeg com x264 e libass.")
                finally:
                    if proc.poll() is None:
                        proc.kill()
        result = probe(out)
        if ((result["width"],result["height"],result["codec"]) != (width,height,"h264")
                or result["audio"] != meta["audio"] or result["audio"] and result["audio_codec"]!="aac"
                or result["audio"] and abs(result["audio_duration"]-result["duration"])>max(0.2,2/max(1,result["fps"]))
                or abs(result["duration"]-duration/speed)>max(0.5,2/max(1,result["fps"]))):
            raise ValueError("A exportação não passou na validação de formato ou duração.")
        run([*FF,"-xerror","-i",str(out),"-f","null","-"],max(120,duration*3))
        progress(100)
        return result
