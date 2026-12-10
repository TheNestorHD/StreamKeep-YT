"""StreamKeep YT desktop UI."""
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import queue
import shutil
import sys
import tempfile
import traceback
import threading
import tkinter as tk
from tkinter import filedialog,messagebox
import webbrowser
import customtkinter as ctk
from PIL import Image,ImageDraw
import pystray
from engine import DATA,BASE,VERSION,Monitor,load_settings,write_json,read_json,normalize_channel,archive_status
from updates import check_latest, stage_installer, RELEASES
from update_session import WindowSnapshot, read_result, acknowledge_result, mark_restored

from design_tokens import BG, PANEL, CARD, INPUT, STROKE, CONTROL_STROKE, TEXT, MUTED, ACCENT, SUCCESS, WARNING, DANGER, PAGES
from fluent import Fluent, Navigation


class App(ctk.CTk):
    def __init__(self, smoke_dir=None, update_result=None):
        super().__init__()
        self.update_result=update_result
        self.notice_showing=False
        self.restore_snapshot=update_result.snapshot if update_result and not update_result.restored else None
        if self.restore_snapshot and self.restore_snapshot.mode in ("tray","minimized"):
            self.withdraw()
        ctk.set_appearance_mode("dark")
        self.title("StreamKeep YT")
        self.geometry("1060x720")
        self.minsize(740,600)
        self.configure(fg_color=BG)
        self.ui=Fluent(self)
        self.cfg=load_settings() if smoke_dir is None else dict(
            channels=["https://www.youtube.com/@StreamKeepSmokeTest"],
            output=str(smoke_dir),interval=45,min_gb=10,quality="1080",chat=True,autostart=False)
        self.events=queue.Queue()
        self.monitor=None
        self.rows={}
        self.closing=False
        self.tray=None
        self.update_pending=False
        self.available_release=None
        self.staged_version=None
        self.protocol("WM_DELETE_WINDOW",self.close_prompt)
        self.build()
        self.refresh_rows()
        self.refresh_archive()
        self.after(200,self.tick)
        if smoke_dir is None:
            self.after(500,self.init_tray)
            if self.restore_snapshot:
                self.restore_window(self.restore_snapshot)
            auto_monitor=self.restore_snapshot.monitoring if self.restore_snapshot else self.cfg["autostart"]
            if auto_monitor and self.cfg["channels"]:
                self.after(900,self.start)

    def build(self):
        ui=self.ui
        # Keep Windows' real title bar, resize, minimize and maximize controls.
        header=ctk.CTkFrame(self,fg_color="transparent",corner_radius=0)
        header.pack(fill="x",padx=20,pady=(14,8))
        brand=ctk.CTkFrame(header,fg_color="transparent")
        brand.pack(side="left")
        ui.label(brand,"StreamKeep YT",size=22,bold=True,display=True).pack(anchor="w")
        ui.label(brand,"Archivo de transmisiones",muted=True,size=12).pack(anchor="w")
        ui.button(header,"Bandeja",self.hide,width=88).pack(side="right",padx=(12,0))
        self.monitor_status=ui.label(header,"● DETENIDO",muted=True,bold=True,size=12)
        self.monitor_status.pack(side="right")

        footer=ctk.CTkFrame(self,fg_color="transparent",corner_radius=0)
        footer.pack(side="bottom",fill="x",padx=20,pady=(12,16))
        self.start_btn=ui.button(footer,"Iniciar monitorización",self.start,role="primary",width=190)
        self.start_btn.pack(side="left")
        self.stop_btn=ui.button(footer,"Detener",self.stop,role="danger",width=90,state="disabled")
        self.stop_btn.pack(side="left",padx=8)
        ui.button(footer,"Abrir carpeta",self.open_root,width=110).pack(side="right")
        ui.label(footer,"v"+VERSION,muted=True,size=12).pack(side="right",padx=12)

        tabs=Navigation(self,ui)
        self.main_tabs=tabs
        tabs.pack(fill="both",expand=True,padx=20,pady=(4,0))

        tab=tabs.tab("Canales")
        ui.heading(tab,"Canales","Monitorizá tus canales y archivá sus emisiones automáticamente.")
        stats=ctk.CTkFrame(tab,fg_color="transparent")
        stats.pack(fill="x",padx=16,pady=(0,12))
        self.cards=[]
        for index,label in enumerate(("Canales","Grabando","Disco libre")):
            stats.grid_columnconfigure(index,weight=1,uniform="stats")
            card=ui.card(stats)
            card.grid(row=0,column=index,sticky="nsew",padx=(0 if index==0 else 4,0 if index==2 else 4))
            ui.label(card,label,muted=True,size=12).pack(anchor="w",padx=12,pady=(10,0))
            value=ui.label(card,"—",size=22,bold=True,display=True)
            value.pack(anchor="w",padx=12,pady=(0,10))
            self.cards.append(value)
        bar=ctk.CTkFrame(tab,fg_color="transparent")
        bar.pack(side="bottom",fill="x",padx=16,pady=(8,12))
        ui.label(bar,"Canal de YouTube",muted=True,size=12).pack(anchor="w")
        inputs=ctk.CTkFrame(bar,fg_color="transparent")
        inputs.pack(fill="x")
        self.url=ui.entry(inputs,placeholder_text="@canal o URL de YouTube")
        self.url.pack(side="left",fill="x",expand=True)
        self.url.bind("<Return>",lambda _:self.add())
        self.add_btn=ui.button(inputs,"+ Añadir canal",self.add,role="primary",width=120)
        self.add_btn.pack(side="right",padx=(8,0))
        self.channel_list=ctk.CTkScrollableFrame(tab,fg_color="transparent",corner_radius=0,
            scrollbar_button_color=CONTROL_STROKE,scrollbar_button_hover_color=MUTED)
        self.channel_list.pack(fill="both",expand=True,padx=16,pady=0)

        tab=tabs.tab("Grabaciones")
        ui.heading(tab,"Grabaciones","Tu biblioteca local de videos y chats archivados.")
        bar=ctk.CTkFrame(tab,fg_color="transparent")
        bar.pack(side="bottom",fill="x",padx=16,pady=12)
        ui.button(bar,"Actualizar lista",self.refresh_archive).pack(side="left")
        ui.button(bar,"Visor de chat",lambda:webbrowser.open((BASE/"chat-viewer.html").resolve().as_uri())).pack(side="right")
        self.archive=ctk.CTkScrollableFrame(tab,fg_color="transparent",corner_radius=0,
            scrollbar_button_color=CONTROL_STROKE,scrollbar_button_hover_color=MUTED)
        self.archive.pack(fill="both",expand=True,padx=16,pady=0)

        tab=tabs.tab("Configuración")
        ui.heading(tab,"Configuración","Elegí dónde guardar las grabaciones y cómo monitorizar.")
        form=ctk.CTkScrollableFrame(tab,fg_color="transparent",corner_radius=0,
            scrollbar_button_color=CONTROL_STROKE,scrollbar_button_hover_color=MUTED)
        form.pack(fill="both",expand=True,padx=16,pady=(0,8))
        storage=ui.card(form)
        storage.pack(fill="x",pady=(0,8))
        ui.label(storage,"Grabaciones y almacenamiento",bold=True).pack(anchor="w",padx=14,pady=(10,4))
        self.fields={}
        for key,label in (("output","Carpeta de grabaciones"),("interval","Comprobar cada (segundos)"),("min_gb","Reserva de espacio (GiB)")):
            ui.label(storage,label,muted=True,size=12).pack(anchor="w",padx=14,pady=(6,0))
            row=ctk.CTkFrame(storage,fg_color="transparent")
            row.pack(fill="x",padx=14,pady=(0,5))
            e=ui.entry(row,width=100)
            e.insert(0,str(self.cfg[key]))
            e.pack(side="left",fill="x" if key=="output" else "none",expand=key=="output")
            self.fields[key]=e
            if key=="output":
                self.browse_btn=ui.button(row,"Elegir",self.browse,width=75)
                self.browse_btn.pack(side="right",padx=(8,0))
        ui.label(storage,"Calidad máxima",muted=True,size=12).pack(anchor="w",padx=14,pady=(6,0))
        self.quality=ctk.CTkOptionMenu(storage,values=["best","2160","1440","1080","720","480"],
            fg_color=INPUT,button_color=CARD,button_hover_color="#383838",text_color=TEXT,
            dropdown_fg_color=CARD,dropdown_hover_color="#383838",dropdown_text_color=TEXT,
            font=ui.font(),dropdown_font=ui.font(),corner_radius=4,height=34)
        self.quality.set(self.cfg["quality"])
        self.quality.pack(anchor="w",padx=14,pady=(0,12))

        preferences=ui.card(form)
        preferences.pack(fill="x",pady=(0,8))
        ui.label(preferences,"Preferencias",bold=True).pack(anchor="w",padx=14,pady=(10,4))
        self.chat=tk.BooleanVar(value=self.cfg["chat"])
        self.auto=tk.BooleanVar(value=self.cfg["autostart"])
        self.notifications_enabled=tk.BooleanVar(value=self.cfg.get("notifications",True))
        self.chat_check=ui.checkbox(preferences,"Archivar el chat",self.chat)
        self.auto_check=ui.checkbox(preferences,"Monitorizar automáticamente al abrir",self.auto)
        self.notifications_check=ui.checkbox(preferences,"Avisarme cuando un canal esté en directo",self.notifications_enabled)
        for widget in (self.chat_check,self.auto_check,self.notifications_check):
            widget.pack(anchor="w",padx=14,pady=6)
        ui.button(preferences,"Probar notificación",lambda:self.notify_windows("StreamKeep YT","Notificaciones de Windows activas")).pack(anchor="w",padx=14,pady=(6,12))
        ui.label(form,"Los archivos parciales se conservan; no hay borrado automático.",muted=True,justify="left",wraplength=460).pack(anchor="w",padx=4,pady=(2,6))
        self.save_btn=ui.button(tab,"Guardar configuración",self.save,role="primary",width=170)
        self.save_btn.pack(side="bottom",anchor="w",padx=16,pady=(0,12))

        tab=tabs.tab("Registro")
        ui.heading(tab,"Registro","Actividad de la aplicación y errores de monitorización.")
        self.logbox=ctk.CTkTextbox(tab,font=(ui.mono,12),fg_color=INPUT,text_color=TEXT,
            border_width=1,border_color=STROKE,corner_radius=8,wrap="word",
            scrollbar_button_color=CONTROL_STROKE,scrollbar_button_hover_color=MUTED)
        self.logbox.pack(fill="both",expand=True,padx=16,pady=(0,12))
        self.logbox.configure(state="disabled")

        tab=tabs.tab("Acerca de")
        ui.heading(tab,"Acerca de","Información del proyecto y actualizaciones.")
        about=ctk.CTkScrollableFrame(tab,fg_color="transparent",corner_radius=0,
            scrollbar_button_color=CONTROL_STROKE,scrollbar_button_hover_color=MUTED)
        about.pack(fill="both",expand=True,padx=16,pady=(0,12))
        credits=ui.card(about)
        credits.pack(fill="x",pady=(0,8))
        ui.label(credits,"StreamKeep YT",size=20,bold=True,display=True).pack(anchor="w",padx=14,pady=(10,0))
        ui.label(credits,"Versión "+VERSION+" · Licencia MIT",muted=True).pack(anchor="w",padx=14)
        ui.label(credits,"Proyecto original: StreamKeep, creado por Nirlicnick.",bold=True,wraplength=460,justify="left").pack(anchor="w",padx=14,pady=(12,4))
        ui.label(credits,"Gracias por desarrollar la primera versión funcional. Esta edición se construye sobre su trabajo.",muted=True,wraplength=460,justify="left").pack(anchor="w",padx=14,pady=(0,8))
        links=ctk.CTkFrame(credits,fg_color="transparent")
        links.pack(fill="x",padx=14,pady=(0,12))
        ui.button(links,"Repositorio original",lambda:webbrowser.open("https://github.com/nirlic/StreamKeep")).pack(side="left")
        ui.button(links,"Nuestro fork",lambda:webbrowser.open("https://github.com/TheNestorHD/StreamKeep-YT")).pack(side="left",padx=8)
        update=ui.card(about)
        update.pack(fill="x",pady=(0,8))
        ui.label(update,"Actualizaciones",size=16,bold=True).pack(anchor="w",padx=14,pady=(10,2))
        self.update_label=ui.label(update,"Comprobación manual de versiones estables.",muted=True,wraplength=460,justify="left")
        self.update_label.pack(anchor="w",padx=14,pady=(0,8))
        self.update_btn=ui.button(update,"Buscar actualizaciones",self.check_updates,role="primary")
        self.update_btn.pack(anchor="w",padx=14,pady=(0,6))
        self.stage_btn=ui.button(update,"Preparar actualización",self.stage_update,state="disabled")
        self.stage_btn.pack(anchor="w",padx=14,pady=(0,6))
        ui.button(update,"Ver versiones publicadas",lambda:webbrowser.open(RELEASES)).pack(anchor="w",padx=14,pady=(0,12))

    def notify_windows(self,title,message):
        try:
            if self.tray and self.tray.visible and self.tray.HAS_NOTIFICATION:
                self.tray.notify(message[:200],title[:60])
            else:
                self.log("Notificación no disponible: "+title+" · "+message)
        except Exception:
            logging.exception("Notification failed")
            self.log("No se pudo mostrar la notificación: "+title)

    def check_updates(self):
        if self.update_pending:
            return
        self.update_pending=True
        self.available_release=None
        self.stage_btn.configure(state="disabled")
        self.update_btn.configure(state="disabled")
        self.update_label.configure(text="Buscando versiones estables…")
        def worker():
            try:
                result=check_latest(VERSION)
                self.events.put(("update_result",result,None))
            except Exception as exc:
                logging.exception("Update check failed")
                self.events.put(("update_result",None,str(exc)))
        threading.Thread(target=worker,daemon=True).start()

    def stage_update(self):
        if self.update_pending or self.available_release is None:
            return
        release=self.available_release
        self.update_pending=True
        self.stage_btn.configure(state="disabled")
        self.update_btn.configure(state="disabled")
        self.update_label.configure(text="Descargando y verificando la actualización…")
        def worker():
            try:
                path=stage_installer(release,VERSION,DATA/"updates")
                self.events.put(("update_staged",release.version,str(path),None))
            except Exception as exc:
                logging.exception("Staging failed")
                self.events.put(("update_staged",release.version,None,str(exc)))
        threading.Thread(target=worker,daemon=True).start()

    def snapshot_for_update(self):
        # Capture immediately before a future safe shutdown, not at download time.
        mode={"withdrawn":"tray","iconic":"minimized","zoomed":"maximized"}.get(self.state(),"normal")
        return WindowSnapshot(mode, bool(self.monitor and self.monitor.running()),
                              self.geometry(), self.main_tabs.get())

    def restore_window(self,snapshot):
        if snapshot.geometry:
            self.geometry(snapshot.geometry)
        if snapshot.tab in ("Canales","Grabaciones","Configuración","Registro","Acerca de"):
            self.main_tabs.set(snapshot.tab)
        if snapshot.mode=="tray":
            self.withdraw()
            self.after(3500,self.restore_tray_fallback)
        elif snapshot.mode=="minimized":
            self.iconify()
        elif snapshot.mode=="maximized":
            self.state("zoomed")
        self.after(1500,self.complete_restore)

    def restore_tray_fallback(self):
        if self.state()=="withdrawn" and not (self.tray and self.tray.visible):
            self.iconify()

    def complete_restore(self):
        if self.update_result and self.restore_snapshot:
            try:
                mark_restored(DATA/"update-result.json",self.update_result)
            except OSError:
                logging.exception("Could not persist restored state")
            self.restore_snapshot=None

    def maybe_show_update_notice(self):
        result=self.update_result
        if not result or self.notice_showing or self.closing or self.restore_snapshot:
            return
        if self.state() not in ("normal","zoomed") or not self.winfo_viewable():
            return
        self.notice_showing=True
        try:
            messagebox.showinfo("StreamKeep YT actualizado",
                "StreamKeep YT se actualizó a la versión "+result.version+".\nTus ajustes y grabaciones se conservan.",
                parent=self)
            acknowledge_result(DATA/"update-result.json",result)
            self.update_result=None
        except OSError:
            logging.exception("Could not acknowledge update")
            self.update_result=None
        finally:
            self.notice_showing=False

    def refresh_rows(self):
        ui=self.ui
        for w in self.channel_list.winfo_children():
            w.destroy()
        self.rows.clear()
        if not self.cfg["channels"]:
            empty=ui.card(self.channel_list)
            empty.pack(fill="x",pady=4)
            ui.label(empty,"Todavía no hay canales",size=16,bold=True).pack(pady=(24,4))
            ui.label(empty,"Añadí el primero para empezar a archivar.",muted=True,wraplength=320).pack(pady=(0,24))
        for url in self.cfg["channels"]:
            card=ui.card(self.channel_list)
            card.pack(fill="x",pady=(0,8))
            card.grid_columnconfigure(0,weight=1)
            ui.label(card,url.rsplit("/",1)[-1],size=15,bold=True,wraplength=240,justify="left").grid(row=0,column=0,sticky="w",padx=12,pady=(10,0))
            detail=ui.label(card,url,muted=True,wraplength=320,justify="left")
            detail.grid(row=1,column=0,sticky="w",padx=12,pady=(0,10))
            state=ui.label(card,"DETENIDO",muted=True,size=11,bold=True)
            state.grid(row=0,column=1,sticky="e",padx=8,pady=(10,0))
            remove=ui.button(card,"Quitar",lambda u=url:self.remove(u),width=72,height=30)
            remove.grid(row=1,column=1,sticky="e",padx=8,pady=(4,8))
            self.rows[url]=(state,detail,remove)

    def add(self):
        if self.monitor:
            return
        try:
            url=normalize_channel(self.url.get())
            if url.lower() in [x.lower() for x in self.cfg["channels"]]:
                raise ValueError("El canal ya está agregado.")
            self.persist(dict(self.cfg,channels=self.cfg["channels"]+[url]))
            self.url.delete(0,"end")
            self.refresh_rows()
        except (OSError,ValueError) as e:
            messagebox.showerror("Canal",str(e))

    def remove(self,url):
        if self.monitor:
            return
        try:
            self.persist(dict(self.cfg,channels=[u for u in self.cfg["channels"] if u!=url]))
            self.refresh_rows()
        except OSError as e:
            messagebox.showerror("Canal",str(e))

    def persist(self,cfg):
        write_json(DATA/"settings.json",cfg)
        self.cfg=cfg

    def browse(self):
        path=filedialog.askdirectory(initialdir=self.fields["output"].get())
        if path:
            self.fields["output"].delete(0,"end")
            self.fields["output"].insert(0,path)

    def save(self,silent=False):
        if self.monitor:
            return False
        try:
            output=self.fields["output"].get().strip()
            interval=int(self.fields["interval"].get())
            reserve=int(self.fields["min_gb"].get())
            if not output or not 20<=interval<=600 or not 1<=reserve<=10000:
                raise ValueError("Intervalo: 20–600 s; reserva: 1–10000 GiB; elegí una carpeta.")
            output=Path(output).expanduser().resolve()
            output.mkdir(parents=True,exist_ok=True)
            self.persist(dict(self.cfg,output=str(output),interval=interval,min_gb=reserve,
                quality=self.quality.get(),chat=self.chat.get(),autostart=self.auto.get(),notifications=self.notifications_enabled.get()))
            if not silent:
                self.log("Configuración guardada.")
                self.refresh_archive()
            return True
        except (OSError,ValueError) as e:
            messagebox.showerror("Configuración",str(e))
            return False

    def lock(self,active):
        mode="disabled" if active else "normal"
        for widget in [self.url,self.add_btn,self.browse_btn,self.quality,self.chat_check,self.auto_check,self.notifications_check,self.save_btn,*self.fields.values()]:
            widget.configure(state=mode)
        for _,_,remove in self.rows.values():
            remove.configure(state=mode)
        self.start_btn.configure(state=mode)
        self.stop_btn.configure(state="normal" if active else "disabled")

    def start(self):
        if self.monitor or self.closing:
            return
        if not self.cfg["channels"]:
            messagebox.showinfo("Canales","Añadí al menos un canal.")
            return
        if not self.save(silent=True):
            return
        try:
            m=Monitor(self.cfg,self.events.put)
            m.start()
            self.monitor=m
            self.lock(True)
            self.monitor_status.configure(text="● MONITORIZANDO",text_color=SUCCESS)
            self.log("Monitorización iniciada.")
        except (OSError,RuntimeError) as e:
            messagebox.showerror("No se pudo iniciar",str(e))

    def stop(self):
        if self.monitor:
            self.monitor.stop()
            self.stop_btn.configure(state="disabled")
            self.monitor_status.configure(text="● DETENIENDO",text_color=WARNING)

    def log(self,text):
        self.logbox.configure(state="normal")
        self.logbox.insert("end",text+"\n")
        if int(self.logbox.index("end-1c").split(".")[0])>1000:
            self.logbox.delete("1.0","201.0")
        self.logbox.see("end")
        self.logbox.configure(state="disabled")

    def refresh_archive(self):
        for w in self.archive.winfo_children():
            w.destroy()
        root=Path(self.cfg["output"]).expanduser().resolve()
        activity=self.monitor.archive_activity() if self.monitor else {}
        entries=[]
        try:
            for path in list(root.glob("*/*/capture.json"))+list(root.glob("*/*/attempt-*/capture.json")):
                m=read_json(path,{})
                entries.append((str(m.get("started_utc","")),path,m))
            entries.sort(key=lambda x:x[0],reverse=True)
        except OSError:
            pass
        for date,path,m in entries[:250]:
            card=self.ui.card(self.archive)
            card.pack(fill="x",pady=(0,8))
            state,kind=archive_status(path.parent,m,activity.get(path.parent))
            status_color={"active":DANGER,"complete":SUCCESS,"unverified":WARNING,"warning":WARNING}[kind]
            self.ui.label(card,str(m.get("title",path.parent.name))[:150],wraplength=460,justify="left",size=15,bold=True).pack(anchor="w",padx=12,pady=(10,0))
            self.ui.label(card,date[:10]+" · "+state,text_color=status_color,wraplength=460,justify="left").pack(anchor="w",padx=12)
            self.ui.button(card,"Abrir carpeta",lambda p=path.parent:self.open_path(p),width=110).pack(anchor="e",padx=12,pady=(4,10))
        if not entries:
            empty=self.ui.card(self.archive)
            empty.pack(fill="x",pady=4)
            self.ui.label(empty,"Todavía no hay grabaciones",size=16,bold=True).pack(pady=(24,4))
            self.ui.label(empty,"Las emisiones archivadas aparecerán aquí.",muted=True,wraplength=320).pack(pady=(0,24))

    def open_path(self,p):
        try:
            os.startfile(str(p))
        except (AttributeError,OSError) as e:
            messagebox.showerror("Carpeta",str(e))

    def open_root(self):
        try:
            p=Path(self.cfg["output"])
            p.mkdir(parents=True,exist_ok=True)
            self.open_path(p)
        except OSError as e:
            messagebox.showerror("Carpeta",str(e))

    def init_tray(self):
        try:
            image=Image.new("RGB",(64,64),BG)
            draw=ImageDraw.Draw(image)
            draw.rounded_rectangle((8,14,56,50),radius=9,fill="#d44752")
            draw.polygon([(27,23),(27,41),(43,32)],fill="white")
            self.tray=pystray.Icon("StreamKeepYT",image,"StreamKeep YT",menu=pystray.Menu(
                pystray.MenuItem("Abrir",lambda icon,item:self.events.put(("show",)),default=True),
                pystray.MenuItem("Salir",lambda icon,item:self.events.put(("quit",)))))
            threading.Thread(target=self.tray.run,daemon=True).start()
        except Exception:
            logging.exception("Tray unavailable")

    def hide(self):
        if self.tray and self.tray.visible:
            self.withdraw()
        else:
            self.iconify()

    def close_prompt(self):
        if self.monitor and not self.closing:
            if messagebox.askyesno("StreamKeep YT","¿Minimizar y seguir grabando? Elegí No para detener y salir."):
                self.hide()
                return
        self.closing=True
        self.stop()
        if not self.monitor:
            self.finish()

    def finish(self):
        if self.tray:
            self.tray.stop()
        self.destroy()

    def tick(self):
        for _ in range(100):
            try:
                item=self.events.get_nowait()
            except queue.Empty:
                break
            if item[0]=="status" and item[1] in self.rows:
                state,detail,_=self.rows[item[1]]
                color=DANGER if item[2]=="GRABANDO" else WARNING if item[2] in ("ERROR","REINTENTANDO","DISCO BAJO","INCOMPLETO") else SUCCESS if item[2] in ("ARCHIVADO","FINALIZANDO") else MUTED
                state.configure(text=item[2],text_color=color)
                detail.configure(text=item[3] or item[1])
            elif item[0]=="archive_changed":
                self.refresh_archive()
            elif item[0]=="log":
                self.log(item[1].rsplit("/",1)[-1]+" · "+item[2])
            elif item[0]=="notify":
                self.notify_windows(item[1],item[2])
            elif item[0]=="update_result":
                self.update_pending=False
                self.update_btn.configure(state="normal")
                result,error=item[1],item[2]
                if error:
                    self.update_label.configure(text="No se pudo consultar GitHub. Intentá nuevamente.")
                    self.log("Actualizaciones: "+error)
                elif result is None:
                    self.update_label.configure(text="Todavía no hay una versión estable publicada.")
                elif result.available:
                    self.available_release=result
                    if result.digest and result.asset_name and result.size:
                        self.stage_btn.configure(state="normal")
                        self.update_label.configure(text="Versión "+result.version+" disponible. Podés descargarla y verificarla sin interrumpir la grabación.")
                    else:
                        self.update_label.configure(text="Versión "+result.version+" disponible sin instalador verificable. Preparación desactivada.")
                else:
                    self.update_label.configure(text="Tenés la última versión estable o una más reciente.")
            elif item[0]=="update_staged":
                self.update_pending=False
                self.update_btn.configure(state="normal")
                if item[3]:
                    self.update_label.configure(text="No se pudo preparar la actualización.")
                    self.log("Actualizaciones: "+item[3])
                    self.stage_btn.configure(state="normal")
                else:
                    self.staged_version=item[1]
                    self.update_label.configure(text="Versión "+item[1]+" descargada y verificada. No se instalará automáticamente en esta versión de desarrollo.")
                    self.log("Instalador verificado: "+item[2])
            elif item[0]=="show":
                self.deiconify()
                self.lift()
            elif item[0]=="quit":
                self.deiconify()
                self.close_prompt()
                if self.closing and not self.monitor:
                    return
        if self.monitor and not self.monitor.running():
            self.monitor=None
            self.lock(False)
            self.monitor_status.configure(text="● DETENIDO",text_color=MUTED)
            self.refresh_archive()
        if self.closing and not self.monitor:
            self.finish()
            return
        self.cards[0].configure(text=str(len(self.cfg["channels"])))
        self.cards[1].configure(text=str(sum(r[0].cget("text")=="GRABANDO" for r in self.rows.values())))
        try:
            self.cards[2].configure(text=f"{shutil.disk_usage(self.cfg['output']).free/1024**3:.1f} GiB")
        except OSError:
            self.cards[2].configure(text="—")
        self.maybe_show_update_notice()
        self.after(500,self.tick)


def main():
    DATA.mkdir(parents=True,exist_ok=True)
    logging.basicConfig(level=logging.INFO,handlers=[RotatingFileHandler(DATA/"app.log",
        maxBytes=2_000_000,backupCount=3,encoding="utf-8")],format="%(asctime)s %(levelname)s %(message)s")
    handle=None
    if os.name=="nt":
        import ctypes
        from ctypes import wintypes
        k=ctypes.WinDLL("kernel32",use_last_error=True)
        k.CreateMutexW.argtypes=(wintypes.LPVOID,wintypes.BOOL,wintypes.LPCWSTR)
        k.CreateMutexW.restype=wintypes.HANDLE
        k.CloseHandle.argtypes=(wintypes.HANDLE,)
        handle=k.CreateMutexW(None,False,"Local\\StreamKeepYT")
        if not handle:
            raise OSError("No se pudo crear el mutex")
        if ctypes.get_last_error()==183:
            k.CloseHandle(handle)
            root=tk.Tk();root.withdraw()
            messagebox.showinfo("StreamKeep YT","Ya está abierto. Revisá la bandeja.")
            root.destroy()
            return
    try:
        result=read_result(DATA/"update-result.json",VERSION)
        App(update_result=result).mainloop()
    except Exception:
        logging.exception("GUI failed")
        raise
    finally:
        if handle:
            k.CloseHandle(handle)


def smoke_test(result_path):
    """Exercise the real Windows GUI mainloop without recording or touching user settings."""
    app=None
    result={"ok":False}
    try:
        with tempfile.TemporaryDirectory(prefix="streamkeep-smoke-") as folder:
            app=App(smoke_dir=Path(folder))
            errors=[]
            completed=[]
            def callback_error(exc,value,tb):
                errors.append("".join(traceback.format_exception(exc,value,tb)))
                app.quit()
            app.report_callback_exception=callback_error
            def verify():
                if not callable(app.state):
                    raise RuntimeError("Tk window state() was overwritten")
                app.state("normal")
                app.lock(True)
                app.lock(False)
                app.monitor_status.configure(text="PRUEBA")
                if not app.notifications_enabled.get():
                    raise RuntimeError("Notification default not enabled")
                app.notifications_check.deselect()
                app.notifications_check.select()
                if not callable(app.state):
                    raise RuntimeError("Window state must remain callable")
                snapshot=app.snapshot_for_update()
                if snapshot.mode!="normal" or snapshot.monitoring:
                    raise RuntimeError("Unexpected smoke-test window snapshot")
                app.log("Smoke test")
                app.refresh_archive()
                for page in PAGES:
                    app.main_tabs.set(page)
                    app.update_idletasks()
                    if app.main_tabs.get()!=page or not app.main_tabs.tab(page).winfo_ismapped():
                        raise RuntimeError("Navigation failed: "+page)
                app.main_tabs._apply_layout("compact")
                app.main_tabs.set("Configuración")
                app.update_idletasks()
                app.main_tabs._apply_layout("sidebar")
                app.main_tabs.set("Canales")
                if app.cards[0].cget("text")!="1":
                    raise RuntimeError("GUI tick did not run")
                completed.append(True)
                app.quit()
            app.after(1200,verify)
            app.mainloop()
            if errors:
                raise RuntimeError("\n".join(errors))
            if not completed:
                raise RuntimeError("GUI exited before verification")
            result={"ok":True,"checks":["mainloop","window state","GUI tick","control states","archive","log","all pages","navigation layouts"]}
    except Exception:
        result={"ok":False,"error":traceback.format_exc()}
    finally:
        if app is not None:
            try:
                app.destroy()
            except tk.TclError:
                pass
        write_json(Path(result_path),result)
    return 0 if result["ok"] else 1


if __name__=="__main__":
    if len(sys.argv)==3 and sys.argv[1]=="--smoke-test":
        sys.exit(smoke_test(sys.argv[2]))
    main()
