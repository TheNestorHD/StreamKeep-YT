"""Reusable dark desktop controls, no external assets or new dependencies."""
import tkinter as tk
from tkinter import font as tkfont

import customtkinter as ctk
from design_tokens import (
    BG, PANEL, CARD, INPUT, STROKE, CONTROL_STROKE, TEXT, MUTED,
    ACCENT, ON_ACCENT, ACCENT_HOVER, HOVER, PRESSED, DANGER, DISABLED,
    RADIUS_SMALL, RADIUS_MEDIUM, RADIUS_LARGE, PAGES, navigation_layout,
)


class Fluent:
    def __init__(self, root):
        families=set(tkfont.families(root))
        self.body=next((f for f in ("Segoe UI Variable","Segoe UI","Arial") if f in families),"TkDefaultFont")
        self.display=next((f for f in ("Segoe UI Variable Display","Segoe UI","Arial") if f in families),self.body)
        self.mono=next((f for f in ("Cascadia Code","Consolas") if f in families),"TkFixedFont")

    def font(self,size=13,bold=False,display=False):
        return (self.display if display else self.body,size,"bold" if bold else "normal")

    def label(self,parent,text="",muted=False,size=13,bold=False,display=False,**kw):
        kw.setdefault("text_color",MUTED if muted else TEXT)
        kw.setdefault("font",self.font(size,bold,display))
        return ctk.CTkLabel(parent,text=text,**kw)

    def card(self,parent,**kw):
        kw.setdefault("fg_color",CARD)
        kw.setdefault("border_width",1)
        kw.setdefault("border_color",STROKE)
        kw.setdefault("corner_radius",RADIUS_MEDIUM)
        return ctk.CTkFrame(parent,**kw)

    def button(self,parent,text,command,role="secondary",**kw):
        primary=role=="primary"
        kw.setdefault("fg_color",ACCENT if primary else CARD)
        kw.setdefault("hover_color",ACCENT_HOVER if primary else HOVER)
        kw.setdefault("text_color",ON_ACCENT if primary else DANGER if role=="danger" else TEXT)
        kw.setdefault("text_color_disabled",DISABLED)
        kw.setdefault("border_color",ACCENT if primary else CONTROL_STROKE)
        kw.setdefault("border_width",1)
        kw.setdefault("corner_radius",RADIUS_SMALL)
        kw.setdefault("height",34)
        kw.setdefault("font",self.font(13,primary))
        return KeyboardButton(parent,text=text,command=command,**kw)

    def entry(self,parent,**kw):
        kw.setdefault("height",34)
        kw.setdefault("fg_color",INPUT)
        kw.setdefault("text_color",TEXT)
        kw.setdefault("placeholder_text_color",MUTED)
        kw.setdefault("border_color",CONTROL_STROKE)
        kw.setdefault("border_width",1)
        kw.setdefault("corner_radius",RADIUS_SMALL)
        kw.setdefault("font",self.font())
        widget=ctk.CTkEntry(parent,**kw)
        widget.bind("<FocusIn>",lambda event:widget.configure(border_color=ACCENT),add="+")
        widget.bind("<FocusOut>",lambda event:widget.configure(border_color=CONTROL_STROKE),add="+")
        return widget

    def checkbox(self,parent,text,variable):
        return ctk.CTkCheckBox(parent,text=text,variable=variable,font=self.font(),
            text_color=TEXT,fg_color=ACCENT,hover_color=ACCENT_HOVER,
            checkmark_color=ON_ACCENT,border_color=CONTROL_STROKE,
            corner_radius=RADIUS_SMALL,border_width=1)

    def heading(self,parent,title,description):
        self.label(parent,title,size=26,bold=True,display=True).pack(anchor="w",padx=16,pady=(14,0))
        self.label(parent,description,muted=True,justify="left",wraplength=520).pack(anchor="w",padx=16,pady=(0,12))


class KeyboardButton(ctk.CTkButton):
    """Use Tk's focus traversal and keep the normal CTk click implementation."""
    def __init__(self,master,**kw):
        self._normal_border=kw.get("border_color",CONTROL_STROKE)
        super().__init__(master,**kw)
        self.tk.call(self._w,"configure","-takefocus",1)
        tk.Misc.bind(self,"<FocusIn>",self._focus_in,add="+")
        tk.Misc.bind(self,"<FocusOut>",self._focus_out,add="+")
        tk.Misc.bind(self,"<Return>",self._activate,add="+")
        tk.Misc.bind(self,"<space>",self._activate,add="+")

    def _focus_in(self,_event):
        self.configure(border_color=TEXT,border_width=2)

    def _focus_out(self,_event):
        self.configure(border_color=self._normal_border,border_width=1)

    def _activate(self,_event):
        if self.cget("state")!="disabled":
            self.invoke()
        return "break"


class Navigation(ctk.CTkFrame):
    """Sidebar on wide windows; compact horizontal navigation below 768 px.

    The tab/get/set interface intentionally matches the previous tabview,
    so the update snapshot and restore contract does not change.
    """
    def __init__(self,parent,style):
        super().__init__(parent,fg_color="transparent",corner_radius=0)
        self.style=style
        self._selected=None
        self._layout=None
        self._pages={}
        self._nav_buttons={}
        self._navigation=tk.Frame(self,bg=BG,bd=0)
        self._content=ctk.CTkFrame(self,fg_color=PANEL,corner_radius=RADIUS_LARGE,
            border_width=1,border_color=STROKE)
        self._content.grid_rowconfigure(0,weight=1)
        self._content.grid_columnconfigure(0,weight=1)
        for name in PAGES:
            page=ctk.CTkFrame(self._content,fg_color="transparent",corner_radius=0)
            self._pages[name]=page
            button=tk.Button(self._navigation,text=name,font=style.font(13),
                bg=BG,fg=TEXT,activebackground=HOVER,activeforeground=TEXT,
                relief="flat",bd=0,highlightthickness=1,highlightcolor=ACCENT,
                highlightbackground=BG,takefocus=1,cursor="hand2",
                padx=12,pady=9,anchor="w",command=lambda p=name:self.set(p))
            button.bind("<Return>",lambda event,p=name:(self.set(p),"break")[-1])
            self._nav_buttons[name]=button
        self._apply_layout("sidebar")
        self.set(PAGES[0])
        # Bind on the Tk frame itself; CTkFrame.bind also binds its canvas.
        tk.Misc.bind(self,"<Configure>",self._on_resize,add="+")

    def tab(self,name):
        return self._pages[name]

    def get(self):
        return self._selected

    def set(self,name):
        if name not in self._pages:
            raise ValueError("Unknown page: "+name)
        if self._selected is not None:
            self._pages[self._selected].grid_remove()
        self._selected=name
        self._pages[name].grid(row=0,column=0,sticky="nsew",padx=8,pady=8)
        for key,button in self._nav_buttons.items():
            selected=key==name
            button.configure(bg=CARD if selected else BG,fg=ACCENT if selected else TEXT,
                font=self.style.font(13,selected),highlightbackground=BG)

    def _on_resize(self,event):
        if event.widget is self and event.width > 1:
            self._apply_layout(navigation_layout(event.width))

    def _apply_layout(self,mode):
        if mode==self._layout:
            return
        self._layout=mode
        self._navigation.grid_forget()
        self._content.grid_forget()
        for button in self._nav_buttons.values():
            button.grid_forget()
        for i in range(len(PAGES)):
            self._navigation.grid_columnconfigure(i,weight=0,minsize=0,uniform="")
            self._navigation.grid_rowconfigure(i,weight=0,minsize=0)
        self.grid_columnconfigure(0,weight=0,minsize=0)
        self.grid_columnconfigure(1,weight=0,minsize=0)
        self.grid_rowconfigure(0,weight=0)
        self.grid_rowconfigure(1,weight=0)
        if mode=="compact":
            self.grid_columnconfigure(0,weight=1)
            self.grid_rowconfigure(1,weight=1)
            self._navigation.grid(row=0,column=0,sticky="ew",pady=(0,8))
            self._content.grid(row=1,column=0,sticky="nsew")
            for i,button in enumerate(self._nav_buttons.values()):
                self._navigation.grid_columnconfigure(i,weight=1,uniform="compact")
                button.configure(anchor="center",padx=4)
                button.grid(row=0,column=i,sticky="ew",padx=1)
        else:
            self.grid_columnconfigure(1,weight=1)
            self.grid_rowconfigure(0,weight=1)
            self._navigation.grid(row=0,column=0,sticky="nsw",padx=(0,12))
            self._content.grid(row=0,column=1,sticky="nsew")
            self._navigation.grid_columnconfigure(0,minsize=176,weight=1)
            for i,button in enumerate(self._nav_buttons.values()):
                button.configure(anchor="w",padx=12)
                button.grid(row=i,column=0,sticky="ew",pady=(0,4))
