"""Geometry helpers; use available work area and a fixed action footer."""
import os, tkinter as tk
from tkinter import ttk

def work_area(win):
    if os.name=='nt':
        try:
            import ctypes
            from ctypes import wintypes
            # Monitor containing the main window; work area excludes the taskbar.
            class MonitorInfo(ctypes.Structure):
                _fields_=[('cbSize',wintypes.DWORD),('rcMonitor',wintypes.RECT),('rcWork',wintypes.RECT),('dwFlags',wintypes.DWORD)]
            u=ctypes.windll.user32
            u.MonitorFromWindow.argtypes=[wintypes.HWND,wintypes.DWORD]
            u.MonitorFromWindow.restype=wintypes.HANDLE
            u.GetMonitorInfoW.argtypes=[wintypes.HANDLE,ctypes.POINTER(MonitorInfo)]
            u.GetMonitorInfoW.restype=wintypes.BOOL
            mi=MonitorInfo();mi.cbSize=ctypes.sizeof(mi)
            h=u.MonitorFromWindow(win.winfo_id(),2)
            if u.GetMonitorInfoW(h,ctypes.byref(mi)):
                a=mi.rcWork;return a.left,a.top,a.right,a.bottom
        except Exception:pass
    return 0,0,win.winfo_screenwidth(),win.winfo_screenheight()-48

def fit_geometry(area,preferred=(850,560)):
    l,t,r,b=area
    w=max(240,min(preferred[0],r-l-40))
    h=max(180,min(preferred[1],b-t-80))
    return w,h,l+(r-l-w)//2,t+(b-t-h)//2

def place(win,parent,preferred):
    parent.update_idletasks()
    w,h,x,y=fit_geometry(work_area(parent),preferred)
    win.geometry(f'{w}x{h}{x:+d}{y:+d}')
    win.minsize(min(480,w),min(300,h))

def scroll_text(parent,initial='',readonly=False):
    frame=ttk.Frame(parent);frame.pack(fill='both',expand=True,padx=10,pady=6)
    bar=ttk.Scrollbar(frame,orient='vertical');bar.pack(side='right',fill='y')
    txt=tk.Text(frame,wrap='word',font=('Segoe UI',11),height=4,width=20,yscrollcommand=bar.set)
    txt.pack(side='left',fill='both',expand=True);bar.configure(command=txt.yview)
    txt.insert('1.0',initial)
    if readonly:txt.configure(state='disabled')
    return txt

def literal_replace(rows,find,replacement):
    if not find:raise ValueError('Find text cannot be empty.')
    count=sum(r['text'].count(find) for r in rows)
    return [dict(r,text=r['text'].replace(find,replacement)) for r in rows],count


# Clam renders mapped notebook colors on Windows; native vista ignores many
# ttk background maps. Keep the same widget layout, actions and keyboard focus.
TAB_SELECTED='#174A78'
TAB_NORMAL='#E1E8F0'
TAB_HOVER='#C4D9EE'
TAB_TEXT='#203C57'

def configure_navigation(style):
    style.theme_use('clam')
    style.configure('TNotebook',background='#D1DAE5',bordercolor='#A6B7C8',tabmargins=(2,4,2,0))
    style.configure('TNotebook.Tab',padding=(14,8),font=('Segoe UI',10,'bold'),
                    background=TAB_NORMAL,foreground=TAB_TEXT,bordercolor='#A6B7C8')
    style.map('TNotebook.Tab',
              background=[('selected',TAB_SELECTED),('active',TAB_HOVER),('!selected',TAB_NORMAL)],
              foreground=[('selected','#FFFFFF'),('!selected',TAB_TEXT)],
              lightcolor=[('selected',TAB_SELECTED),('!selected',TAB_NORMAL)],
              darkcolor=[('selected',TAB_SELECTED),('!selected',TAB_NORMAL)])
    style.configure('Section.TLabel',font=('Segoe UI',10,'bold'),foreground=TAB_SELECTED)
