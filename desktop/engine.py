"""Independent YouTube archiver for StreamKeep YT."""
import hashlib
import json
import logging
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from urllib.parse import urlsplit
import psutil
from capture_gate import CaptureGate

VERSION = "0.1.0"
DATA = Path(os.getenv("LOCALAPPDATA", str(Path.home()))) / "StreamKeep-YT"
BASE = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
TOOLS = BASE / "tools"
LOG = logging.getLogger("streamkeep")
MEDIA = {".mp4", ".mkv", ".webm", ".ts", ".mov"}
VIDEO_SAVED_MARKER = "video.saved.jsonl"


def normalize_channel(value):
    value = value.strip()
    if value.startswith("@"):
        value = "https://www.youtube.com/" + value
    u = urlsplit(value)
    if u.scheme != "https" or u.netloc.lower() not in ("youtube.com","www.youtube.com","m.youtube.com"):
        raise ValueError("Ingresá una URL de canal de YouTube o @usuario.")
    parts = u.path.strip("/").split("/")
    if parts[-1] in ("live","streams","videos","featured"):
        parts.pop()
    if not ((len(parts)==1 and re.fullmatch(r"@[\w.-]+",parts[0])) or
            (len(parts)==2 and parts[0] in ("channel","c","user") and re.fullmatch(r"[\w.-]+",parts[1]))):
        raise ValueError("Se necesita un canal, no un video.")
    return "https://www.youtube.com/" + "/".join(parts)


def channel_folder(url):
    label = re.sub(r"[^A-Za-z0-9._@-]", "_",url.rsplit("/",1)[-1])[:48].strip(". ")
    return (label or "channel")+"-"+hashlib.sha256(url.lower().encode()).hexdigest()[:8]


def write_json(path,obj):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(path.suffix+".tmp")
    tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding="utf-8")
    os.replace(tmp,path)


def read_json(path,default):
    try:
        data=json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data,type(default)) else default
    except (OSError,ValueError):
        return default


def load_settings():
    cfg=dict(channels=[],output=str(Path.home()/"Videos"/"StreamKeep-YT"),
             interval=45,min_gb=10,quality="1080",chat=True,autostart=True,notifications=True)
    raw=read_json(DATA/"settings.json",{})
    cfg.update({k:v for k,v in raw.items() if k in cfg})
    channels=[]
    for item in cfg["channels"] if isinstance(cfg["channels"],list) else []:
        try:
            u=normalize_channel(item)
            if u.lower() not in [c.lower() for c in channels]:
                channels.append(u)
        except (ValueError,AttributeError):
            pass
    cfg["channels"]=channels
    for key,default,low,high in (("interval",45,20,600),("min_gb",10,1,10000)):
        try:
            cfg[key]=max(low,min(high,int(cfg[key])))
        except (TypeError,ValueError):
            cfg[key]=default
    if cfg["quality"] not in ("best","2160","1440","1080","720","480"):
        cfg["quality"]="1080"
    if not isinstance(cfg["output"],str) or not cfg["output"].strip():
        cfg["output"]=str(Path.home()/"Videos"/"StreamKeep-YT")
    for key in ("chat","autostart","notifications"):
        if not isinstance(cfg[key],bool):
            cfg[key]=True
    return cfg


def binary(name):
    filename=name+(".exe" if os.name=="nt" else "")
    bundled=TOOLS/filename
    return str(bundled) if bundled.is_file() else shutil.which(name)


def missing_tools():
    return [n for n in ("yt-dlp","ffmpeg","ffprobe","deno") if not binary(n)]


def base_args():
    return [binary("yt-dlp"),"--ignore-config","--no-playlist","--socket-timeout","20",
            "--ffmpeg-location",str(Path(binary("ffmpeg")).parent),"--js-runtimes","deno:"+binary("deno")]


def video_args(url,target,quality):
    limit="" if quality=="best" else "[height<="+quality+"]"
    fmt="bv*"+limit+"[ext=mp4]+ba[ext=m4a]/b"+limit+"[ext=mp4]/bv*"+limit+"+ba/b"+limit
    return base_args()+["--live-from-start","--continue","--part","--no-overwrites",
        "--retries","10","--fragment-retries","20","--retry-sleep","5",
        "--newline","--progress-delta","5","--windows-filenames","-f",fmt,
        "--merge-output-format","mp4/mkv","--write-info-json","--write-description",
        "--write-thumbnail","--no-simulate","--no-quiet",
        "--print-to-file","after_move:%(filepath)j",str(target/VIDEO_SAVED_MARKER).replace("%","%%"),
        "-o",str(target).replace("%","%%")+os.sep+"recording.%(ext)s",url]


def chat_args(url,target):
    return base_args()+["--live-from-start","--skip-download","--write-subs","--sub-langs","live_chat",
        "--continue","--part","--retries","5","--fragment-retries","10","--no-progress",
        "-o",str(target).replace("%","%%")+os.sep+"recording.%(ext)s",url]


def spawn(args,**kwargs):
    return subprocess.Popen(args,stdin=subprocess.DEVNULL,
        creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0),**kwargs)


def stop_owned(proc):
    if proc is None or proc.poll() is not None:
        return
    try:
        parent=psutil.Process(proc.pid)
        children=parent.children(recursive=True)
        for p in [parent]+children:
            try:
                p.terminate()
            except psutil.Error:
                pass
        _,alive=psutil.wait_procs([parent]+children,timeout=3)
        for p in alive:
            try:
                p.kill()
            except psutil.Error:
                pass
    except psutil.Error:
        if proc.poll() is None:
            proc.kill()
    try:
        proc.wait(timeout=3)
    except subprocess.TimeoutExpired:
        pass


def probe(url,stop):
    p=spawn(base_args()+["--skip-download","--dump-single-json","--no-warnings",
             "--retries","1","--extractor-retries","1",url],stdout=subprocess.PIPE,
             stderr=subprocess.PIPE,text=True,encoding="utf-8",errors="replace")
    end=time.monotonic()+60
    try:
        while not stop.is_set() and time.monotonic()<end:
            try:
                out,err=p.communicate(timeout=1)
                break
            except subprocess.TimeoutExpired:
                continue
        else:
            return "error","Consulta cancelada o agotada"
        if p.returncode:
            lines=err.strip().splitlines()
            reason=lines[-1][:350] if lines else "Error de yt-dlp"
            if any(s in reason.lower() for s in ("not currently live","not live","no live streams",
                    "is offline","will begin","premieres in","not started")):
                return "offline",None
            return "error",reason
        data=json.loads(out)
        if data.get("is_live") is True or data.get("live_status")=="is_live":
            if re.fullmatch(r"[A-Za-z0-9_-]{11}",data.get("id","")):
                return "live",data
            return "error","ID inesperado"
        return "offline",None
    except (ValueError,OSError) as e:
        return "error",str(e)
    finally:
        stop_owned(p)


def nonempty_file(path):
    try:
        return path.is_file() and path.stat().st_size > 0
    except OSError:
        return False


def final_media(target):
    return next((p for p in target.glob("recording.*") if p.stem=="recording"
        and p.suffix.lower() in MEDIA and nonempty_file(p)),None)


def reported_video(target):
    """Read yt-dlp's after_move event, only accepting this attempt's final media."""
    try:
        with (target/VIDEO_SAVED_MARKER).open("r",encoding="utf-8") as stream:
            raw=stream.read(65537)
        if len(raw)>65536:
            return None
        for line in reversed(raw.splitlines()):
            try:
                value=json.loads(line)
                if not isinstance(value,str):
                    continue
                path=Path(value)
                if (path.is_absolute() and path.parent.resolve()==target.resolve()
                        and path.stem=="recording" and path.suffix.lower() in MEDIA
                        and nonempty_file(path)):
                    return path
            except (ValueError,OSError,RuntimeError):
                continue
    except (OSError,UnicodeError):
        pass
    return None


def chat_file(target):
    return next((p for p in target.glob("recording.live_chat.*") if p.suffix.lower()
        in (".json",".json3") and nonempty_file(p)),None)


def video_partial_exists(target):
    """Exclude temporary chat, metadata and thumbnail files from media state."""
    extensions=MEDIA | {".m4a",".opus",".aac",".ogg"}
    for path in target.glob("recording.*"):
        name=path.name.lower()
        if "live_chat" in name or not nonempty_file(path):
            continue
        if any(name.endswith(ext+".part") or ext+".part-frag" in name for ext in extensions):
            return True
        if path.stem.startswith("recording.f") and path.suffix.lower() in extensions:
            return True
    return False


def archive_status(target, metadata, phase=None):
    """Distinguish saved files from successful captures without changing metadata."""
    if phase=="recording":
        label,kind="Grabando","active"
    elif phase=="video_saved":
        label,kind="Video guardado · finalizando","active"
    elif phase=="finalizing_chat":
        label,kind="Video guardado · finalizando chat","active"
    elif phase=="finalizing":
        label,kind="Finalizando","active"
    elif final_media(target):
        if metadata.get("video_complete") is True:
            label,kind="Finalizada · Video guardado","complete"
        else:
            label,kind="Video guardado · captura sin confirmar","unverified"
    elif metadata.get("video_complete") is True:
        label,kind="Video no encontrado","warning"
    elif video_partial_exists(target):
        label,kind="Interrumpida · archivos parciales","warning"
    else:
        label,kind="Sin video guardado","warning"
    if chat_file(target):
        label+=" · Chat guardado" if metadata.get("chat_complete") is True else " · Chat disponible"
    elif metadata.get("chat_complete") is True:
        label+=" · Chat no encontrado"
    return label,kind


class LiveNotices:
    """One live alert per channel/video within a monitoring session."""
    def __init__(self):
        self.last = {}
        self.lock = threading.Lock()

    def first(self, channel, video_id):
        with self.lock:
            if self.last.get(channel) == video_id:
                return False
            self.last[channel] = video_id
            return True


class Monitor:
    def __init__(self,cfg,emit):
        self.cfg=dict(cfg,channels=list(cfg["channels"]))
        self.emit=emit
        self.stop_event=threading.Event()
        self.capture_gate=CaptureGate(self.cfg['channels'],self.stop_event)
        self.threads=[]
        self.notices=LiveNotices()
        self._archive_lock=threading.Lock()
        self._archive_activity={}
        self.root=Path(cfg["output"]).expanduser().resolve()

    def start(self):
        missing=missing_tools()
        if missing:
            raise RuntimeError("Faltan dependencias: "+", ".join(missing))
        self.root.mkdir(parents=True,exist_ok=True)
        for url in self.cfg["channels"]:
            t=threading.Thread(target=self.worker,args=(url,),daemon=True)
            self.threads.append(t)
            t.start()

    def running(self):
        return any(t.is_alive() for t in self.threads)

    def stop(self):
        self.stop_event.set()

    def status(self,url,state,detail=""):
        self.emit(("status",url,state,detail))

    def note(self,url,message):
        LOG.info("%s | %s",url,message)
        self.emit(("log",url,message))

    def archive_activity(self):
        with self._archive_lock:
            return {target:phase for target,phase in self._archive_activity.values()}

    def set_archive_activity(self,channel,target,phase):
        with self._archive_lock:
            self._archive_activity[channel]=(target,phase)
        self.emit(("archive_changed",))

    def clear_archive_activity(self,channel):
        with self._archive_lock:
            changed=self._archive_activity.pop(channel,None) is not None
        if changed:
            self.emit(("archive_changed",))

    def space_ok(self):
        return shutil.disk_usage(self.root).free>=self.cfg["min_gb"]*1024**3

    def worker(self,url):
        stop=self.stop_event
        while not stop.is_set():
            try:
                if not self.capture_gate.begin_probe(url):
                    break
                self.status(url,"COMPROBANDO")
                state,data=probe(url+"/live",stop)
                self.capture_gate.end_probe(url,state)
                if stop.is_set():
                    break
                if state=="live":
                    if self.notices.first(url,data["id"]):
                        title=data.get("title") or data["id"]
                        name=data.get("channel") or data.get("uploader") or url.rsplit("/",1)[-1]
                        self.note(url,"Directo detectado: "+title)
                        if self.cfg.get("notifications",True):
                            self.emit(("notify",str(name)+" está en directo",str(title)))
                    if not self.space_ok():
                        self.status(url,"DISCO BAJO","Directo detectado, pero falta espacio.")
                        stop.wait(30)
                        continue
                    if not self.capture_gate.begin_capture(url):
                        break
                    try:
                        self.record(url,data)
                    finally:
                        self.clear_archive_activity(url)
                        self.capture_gate.end_capture(url)
                elif state=="offline":
                    self.status(url,"EN ESPERA","Sin directo activo")
                else:
                    self.status(url,"REINTENTANDO",data)
                    self.note(url,data)
            except Exception as e:
                self.capture_gate.end_probe(url,"error")
                LOG.exception("Worker error")
                self.status(url,"ERROR",str(e))
                self.note(url,str(e))
            stop.wait(self.cfg["interval"])
        self.status(url,"DETENIDO")

    def record(self,channel,info):
        stop=self.stop_event
        ident=info["id"]
        url="https://www.youtube.com/watch?v="+ident
        title=info.get("title") or ident
        root=self.root/channel_folder(channel)/ident
        root.mkdir(parents=True,exist_ok=True)
        # A finalized file is never overwritten. Resume the last partial attempt.
        targets=[root]+sorted((p for p in root.glob("attempt-*") if p.is_dir()),
                             key=lambda p:int(p.name.split("-")[-1]) if p.name.split("-")[-1].isdigit() else 0)
        for target in targets:
            meta=read_json(target/"capture.json",{})
            if meta.get("video_complete") and final_media(target):
                self.status(channel,"ARCHIVADO",title)
                return
        target=targets[-1]
        if final_media(target):
            i=2
            while (root/("attempt-"+str(i))).exists():
                i+=1
            target=root/("attempt-"+str(i))
            target.mkdir()
        statefile=target/"capture.json"
        previous=read_json(statefile,{})
        metadata=dict(video_id=ident,channel=channel,title=title,url=url,
            started_utc=previous.get("started_utc") or datetime.now(timezone.utc).isoformat(),
            broadcast_timestamp=info.get("release_timestamp") or info.get("timestamp"),
            video_complete=False,chat_complete=False,state="recording")
        self.set_archive_activity(channel,target,"recording")
        write_json(statefile,metadata)
        self.emit(("archive_changed",))
        self.status(channel,"GRABANDO",title)
        self.note(channel,"Grabando: "+title)
        v=c=None
        chat_code=None
        reason="finished"
        reported=False

        def report_saved():
            nonlocal reported
            if reported:
                return
            path=reported_video(target)
            if path is None:
                return
            reported=True
            metadata["video_saved_reported"]=True
            metadata["video_saved_utc"]=datetime.now(timezone.utc).isoformat()
            metadata["video_saved_file"]=path.name
            try:
                write_json(statefile,metadata)
            except OSError:
                LOG.exception("Could not persist saved-video event")
            self.set_archive_activity(channel,target,"video_saved")
            self.status(channel,"FINALIZANDO",title+" (video guardado)")
            self.note(channel,"yt-dlp confirmó el archivo definitivo: "+path.name)

        try:
            # Do not reuse a stale event from a previous partial attempt.
            (target/VIDEO_SAVED_MARKER).unlink(missing_ok=True)
            with (target/"video.log").open("ab") as vlog,(target/"chat.log").open("ab") as clog:
                v=spawn(video_args(url,target,self.cfg["quality"]),stdout=vlog,stderr=subprocess.STDOUT)
                if self.cfg["chat"] and not chat_file(target):
                    c=spawn(chat_args(url,target),stdout=clog,stderr=subprocess.STDOUT)
                elif self.cfg["chat"]:
                    chat_code=0
                retry_chat=0
                while v.poll() is None:
                    report_saved()
                    if stop.wait(2):
                        reason="stopped"
                        break
                    if not self.space_ok():
                        reason="low_disk"
                        self.note(channel,"Disco bajo; se preservan los parciales.")
                        break
                    if c is not None and c.poll() is not None:
                        chat_code=c.returncode
                        c=None
                        if chat_code:
                            retry_chat=time.monotonic()+30
                            self.note(channel,"El chat falló; reintento en 30 segundos.")
                    if retry_chat and time.monotonic()>=retry_chat:
                        c=spawn(chat_args(url,target),stdout=clog,stderr=subprocess.STDOUT)
                        retry_chat=0
                # The process may have finished between polls; consume its event too.
                report_saved()
                if reason=="finished" and v.poll()==0 and c is not None:
                    saved=bool(final_media(target))
                    self.set_archive_activity(channel,target,"finalizing_chat" if saved else "finalizing")
                    self.status(channel,"FINALIZANDO",title+" (video guardado; finalizando chat)" if saved else title)
                    end=time.monotonic()+90
                    while c.poll() is None and time.monotonic()<end and not stop.wait(1):
                        if not self.space_ok():
                            break
                if c is not None:
                    chat_code=c.poll()
        except Exception as e:
            reason="error"
            metadata["error"]=str(e)
            raise
        finally:
            # Observe natural exits before terminating anything. Stopping the
            # chat must not invalidate an independently completed video.
            video_exit_before_stop=v.poll() if v is not None else None
            if c is not None:
                chat_code=c.poll()
            stop_owned(v)
            stop_owned(c)
            if v is not None and not reported:
                # Capture a last event written just before exit/stop.
                path=reported_video(target)
                if path is not None:
                    metadata["video_saved_reported"]=True
                    metadata["video_saved_utc"]=datetime.now(timezone.utc).isoformat()
                    metadata["video_saved_file"]=path.name
            metadata["video_complete"]=bool(video_exit_before_stop==0 and final_media(target))
            metadata["chat_complete"]=bool(self.cfg["chat"] and chat_code==0 and chat_file(target))
            metadata["video_exit_code"]=v.returncode if v else None
            metadata["video_natural_exit_code"]=video_exit_before_stop
            metadata["stop_reason"]=reason
            metadata["chat_exit_code"]=chat_code
            metadata["state"]="complete" if metadata["video_complete"] else reason if reason!="finished" else "incomplete"
            metadata["finished_utc"]=datetime.now(timezone.utc).isoformat()
            write_json(statefile,metadata)
            if metadata["video_complete"]:
                warning=" (chat incompleto)" if self.cfg["chat"] and not metadata["chat_complete"] else ""
                self.note(channel,"Video guardado"+warning+": "+str(target))
                self.status(channel,"ARCHIVADO",title+warning)
            elif final_media(target):
                self.note(channel,"Video guardado; captura sin confirmar: "+str(target))
                self.status(channel,"INCOMPLETO",title+" (video guardado)")
            else:
                self.note(channel,"Interrumpido; parciales conservados: "+str(target))
                self.status(channel,"INCOMPLETO",title)
