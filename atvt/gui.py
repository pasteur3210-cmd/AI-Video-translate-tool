"""Tkinter English UI. Runtime operations are delegated to one background worker."""
from __future__ import annotations
import os,sys,threading,queue,subprocess,traceback,json
from pathlib import Path
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
from . import APP_NAME,VERSION
from .core import *
from .media import *
from .voice import *
from .translation import approved_api
from .dependencies import Dependencies, environment_check, choose_voice
from .ui_layout import place, scroll_text, literal_replace, configure_navigation
from .export_options import DEFAULT_STYLE, LEGACY_STYLE, QUALITIES, style_options, latest_export_options

CONFIG=Path(os.environ.get('LOCALAPPDATA',str(Path.home()))) / 'AITrainingVideoTool' / 'settings.json'
def open_local(path):
    path=str(Path(path).resolve())
    if os.name=='nt':os.startfile(path)
    elif sys.platform=='darwin':subprocess.Popen(['open',path])
    else:subprocess.Popen(['xdg-open',path])
class App:
    def __init__(self):
        self.root=tk.Tk();self.root.title(f'{APP_NAME} {VERSION}');place(self.root,self.root,(1250,785))
        self.root.protocol('WM_DELETE_WINDOW',self.close)
        self.project=None;self.lock=None;self.running=False;self.runner=None;self.events=queue.Queue();self.controls=[]
        try:self.config=read_json(CONFIG) if CONFIG.is_file() else {}
        except (OSError,ValueError):self.config={}
        self.vars={};self.subtitle_style=dict(DEFAULT_STYLE);self.deploy=Dependencies();self.voice_info={}
        self.status=tk.StringVar(value='Checking deployed tools...')
        self.environment_status=tk.StringVar(value='Environment: CHECKING')
        self.header=tk.StringVar(value='No project loaded')
        self.quick=tk.StringVar(value='Quick')
        self.style=ttk.Style(); configure_navigation(self.style)
        self.style.configure('TButton',padding=(8,5));self.style.configure('Treeview',rowheight=30)
        self.style.configure('Header.TLabel',font=('Segoe UI',17,'bold'))
        header=ttk.Frame(self.root,padding=(14,10));header.pack(fill='x')
        ttk.Label(header,textvariable=self.header,style='Header.TLabel').pack(side='left')
        self.btn(header,'Open Project',self.open_project,side='right');self.btn(header,'Open Folder',self.open_folder,side='right')
        bar=ttk.Frame(self.root,padding=(14,0));bar.pack(fill='x')
        ttk.Label(bar,text='Mode').pack(side='left');ttk.Combobox(bar,textvariable=self.quick,values=['Quick','Advanced'],state='readonly',width=12).pack(side='left',padx=8)
        self.btn(bar,'Run Next Stage',self.run_next);self.btn(bar,'Save Project',self.save)
        ttk.Label(bar,textvariable=self.environment_status,foreground='#176b46').pack(side='right')
        bottom=ttk.Frame(self.root,padding=(12,5));bottom.pack(fill='x',side='bottom')
        self.cancel_btn=ttk.Button(bottom,text='Cancel Job',command=self.cancel,state='disabled');self.cancel_btn.pack(side='right')
        self.progress=ttk.Progressbar(bottom,mode='indeterminate',length=150);self.progress.pack(side='right',padx=8)
        ttk.Label(bottom,textvariable=self.status,wraplength=820).pack(side='left',fill='x',expand=True)
        self.tabs=ttk.Notebook(self.root);self.tabs.pack(fill='both',expand=True,padx=12,pady=10)
        self.pages={}
        for name in ['Project','Transcribe','Review','Translation','Narration','Timeline','Export & QA','Settings & Logs']:
            outer=ttk.Frame(self.tabs);self.tabs.add(outer,text=name)
            if name=='Export & QA':
                self.export_actions=ttk.Frame(outer,padding=(12,4));self.export_actions.pack(side='top',fill='x')
            if name in ('Project','Narration','Export & QA','Settings & Logs'):
                canvas=tk.Canvas(outer,highlightthickness=0);vert=ttk.Scrollbar(outer,orient='vertical',command=canvas.yview);canvas.configure(yscrollcommand=vert.set);vert.pack(side='right',fill='y');canvas.pack(fill='both',expand=True)
                f=ttk.Frame(canvas,padding=12);wid=canvas.create_window((0,0),window=f,anchor='nw');f.bind('<Configure>',lambda e,c=canvas:c.configure(scrollregion=c.bbox('all')));canvas.bind('<Configure>',lambda e,c=canvas,w=wid:c.itemconfigure(w,width=e.width))
            else:f=ttk.Frame(outer,padding=12);f.pack(fill='both',expand=True)
            self.pages[name]=f
            self.page_outer=getattr(self,'page_outer',{});self.page_outer[name]=outer
        self.trees={};self.build_project();self.build_transcribe();self.build_review();self.build_translation();self.build_voice();self.build_timeline();self.build_export();self.build_settings()
        self.root.after(100,self.poll)
        self.root.after(250,self.initial_check)
    def run(self):self.root.mainloop()
    def v(self,k,default=''):
        if k not in self.vars:self.vars[k]=tk.StringVar(value=str(self.config.get(k,default)))
        return self.vars[k]
    def btn(self,parent,text,cmd,side='left'):
        b=ttk.Button(parent,text=text,command=lambda:self.safe(cmd));b.pack(side=side,padx=3,pady=3);self.controls.append(b);return b
    def line(self,parent,label,key,default='',browse=None,choices=None):
        row=ttk.Frame(parent);row.pack(fill='x',pady=4);ttk.Label(row,text=label,width=28).pack(side='left')
        if choices:w=ttk.Combobox(row,textvariable=self.v(key,default),values=choices,state='readonly')
        else:w=ttk.Entry(row,textvariable=self.v(key,default))
        w.pack(side='left',fill='x',expand=True,padx=5)
        if browse:self.btn(row,'Browse',lambda:self.browse(key,browse))
        return w
    def strip(self,parent):
        f=ttk.Frame(parent);f.pack(fill='x',pady=4);return f
    def note(self,parent,s):
        ttk.Label(parent,text=s,wraplength=1060,justify='left').pack(anchor='w',pady=(4,10))
    def browse(self,key,kind):
        if kind=='dir':p=filedialog.askdirectory()
        else:p=filedialog.askopenfilename(filetypes=[('Video','*.mp4 *.mov *.mkv')] if kind=='video' else [('All files','*.*')])
        if p:self.v(key).set(p)
    def safe(self,cmd):
        if self.running:return
        try:cmd()
        except Exception as e:self.status.set(str(e));messagebox.showerror(APP_NAME,str(e))
    def require(self):
        if not self.project:raise ToolError('Create or open a project first.')
        return self.project
    def settings(self):
        return {k:self.v(k).get().strip() for k in ['ffmpeg','ffprobe','whisper','model_path','threads','endpoint','api_model']}
    def tools(self,asr=False):
        return self.deploy.media(self.settings(),asr)
    def start(self,label,fn,done=None):
        if self.running:raise ToolError('A job is already running.')
        self.running=True;self.status.set(label);self.progress.start(12);self.cancel_btn.configure(state='normal')
        for b in self.controls:b.configure(state='disabled')
        log=self.project.root/'logs'/'debug.log' if self.project else CONFIG.parent/'logs'/'startup_debug.log'
        self.runner=Runner(log,lambda m:self.events.put(('progress',m)))
        project=self.project
        def worker():
            try:
                if project:project.event(label,'RUNNING')
                result=fn(self.runner)
                if project:project.event(label,'DONE')
                self.events.put(('done',(label,done,result)))
            except Exception as e:
                if project:
                    try:project.event(label,'CANCELLED' if self.runner.cancel.is_set() else 'FAIL',str(e))
                    except Exception:pass
                self.events.put(('error',str(e)))
        threading.Thread(target=worker,daemon=True).start()
    def poll(self):
        try:
            while True:
                kind,payload=self.events.get_nowait()
                if kind=='progress':self.status.set(payload);continue
                self.running=False;self.progress.stop();self.progress.configure(value=0);self.cancel_btn.configure(state='disabled')
                for b in self.controls:b.configure(state='normal')
                if kind=='error':
                    if self.environment_status.get()=='Environment: CHECKING':self.environment_status.set('Environment: CHECK FAILED')
                    self.refresh();self.status.set(payload);messagebox.showerror(APP_NAME,payload)
                else:
                    label,done,result=payload
                    try:
                        if done:done(result)
                        self.refresh();self.status.set(label+' completed. Review before approval.')
                    except Exception as e:messagebox.showerror(APP_NAME,str(e))
        except queue.Empty:pass
        self.root.after(100,self.poll)
    def cancel(self):
        if self.runner:self.runner.cancel.set();self.status.set('Cancellation requested. Waiting for current operation to stop.')
    def acquire(self,p):
        selected_style=style_options(p.data.get('subtitle_style',DEFAULT_STYLE))
        lock=p.root/'.project.lock'
        if self.lock==lock:return
        try:
            fd=os.open(lock,os.O_CREAT|os.O_EXCL|os.O_WRONLY)
            with os.fdopen(fd,'w') as f:f.write(str(os.getpid()))
        except FileExistsError:
            raise ToolError(f'Project is locked:\n{lock}\nClose ALL copies of the tool first. Only if the lock remains after every copy has closed, remove this .project.lock and reopen. Never remove a live lock.')
        self.release_lock();self.lock=lock;self.project=p
        self.subtitle_style=selected_style;self.update_style_label()
        self.estimate_label.set('')
        for k,val in [('source',p.data['source']),('new_model',p.data['model']),('workflow',p.data['workflow']),('title',p.data['title']),('export_destination','')]:self.v(k).set(val)
    def release_lock(self):
        if self.lock:self.lock.unlink(missing_ok=True);self.lock=None
    def close(self):
        if self.running:
            messagebox.showinfo(APP_NAME,'Cancel the current job and wait before closing.');return
        self.release_lock();self.root.destroy()
    def save(self):self.require().save();self.status.set('Project saved.')
    def save_as(self):
        p=self.require();parent=filedialog.askdirectory(title='Choose parent folder for independent project copy')
        if not parent:return
        if not messagebox.askyesno(APP_NAME,'Copy working tracks, approvals, voice and logs to a NEW project? Previous exported movies and final approvals remain in the original folder. The source video is not duplicated.'):return
        self.start('Copy project',lambda r:p.copy_as(parent,r.check),self.acquire)
    def open_folder(self):open_local(self.require().root)
    def open_project(self):
        p=filedialog.askopenfilename(filetypes=[('Project JSON','project.json')])
        if p:
            obj=Project.open(p);self.acquire(obj);self.refresh()
    def build_project(self):
        f=self.pages['Project'];self.note(f,'Create a reusable project for a completed Chinese narrated video. The original MP4 remains read-only.')
        self.line(f,'Model','new_model','OPH-4941');self.line(f,'Workflow','workflow','FQC');self.line(f,'Project Title','title','Training')
        self.line(f,'Source video (original)','source',browse='video');self.line(f,'New project parent folder','parent',str(Path.home()/'AITrainingVideoProjects'),browse='dir')
        self.line(f,'Current project folder','current_project').configure(state='readonly')
        self.note(f,'New project parent is used only by Create Project. Current project folder is the active working copy. Save Project As does not copy the original video.')
        r=self.strip(f);self.btn(r,'Create Project',self.new_project);self.btn(r,'Open Existing',self.open_project);self.btn(r,'Preview Source',lambda:open_local(self.require().data['source']));self.btn(r,'Export Profile',self.export_profile);self.btn(r,'Import Profile',self.import_profile)
        r=self.strip(f);self.btn(r,'Relink Source',self.relink_source);self.btn(r,'Save Project As',self.save_as)
        self.media_label=tk.StringVar(value='');ttk.Label(f,textvariable=self.media_label,wraplength=1050,justify='left').pack(anchor='w',pady=14)
    def relink_source(self):
        p=self.require();name=filedialog.askopenfilename(filetypes=[('Video','*.mp4 *.mov *.mkv')])
        if name:self.start('Verify replacement source',lambda r:p.relink_source(name),lambda _:self.v('source').set(p.data['source']))
    def new_project(self):
        src=self.v('source').get();model=self.v('new_model').get();wf=self.v('workflow').get();title=self.v('title').get();parent=self.v('parent').get()
        if not Path(src).is_file():raise ToolError('Choose a valid video.')
        if not parent.strip():raise ToolError('Choose a projects folder.')
        _,fp=self.tools()
        def job(r):return Project.create(parent,model,wf,title,src,probe(src,fp,r))
        self.start('Create Project',job,lambda p:self.acquire(p))
    def export_profile(self):
        p=self.require();name=filedialog.asksaveasfilename(defaultextension='.json')
        if name:write_json(name,{'schema':1,'model':p.data['model'],'workflow':p.data['workflow'],'glossary':p.data['glossary']})
    def import_profile(self):
        p=self.require();name=filedialog.askopenfilename(filetypes=[('Profile JSON','*.json')])
        if not name:return
        obj=read_json(name)
        if obj.get('schema')!=1 or obj.get('model')!=p.data['model']:raise ToolError('Profile must match project model.')
        self.set_glossary(obj['glossary'])
    def build_transcribe(self):
        f=self.pages['Transcribe'];self.note(f,'Local Whisper Chinese recognition. Use an existing SRT or TSV instead if transcription is already available.')
        self.line(f,'Audio track index (0-based)','audio_index','0')
        r=self.strip(f);self.btn(r,'Extract Chinese WAV',self.extract_only);self.btn(r,'Start Local Whisper',self.asr);self.btn(r,'Import Chinese SRT / TSV',self.import_chinese)
        self.note(f,'Bundled Whisper, multilingual model and FFmpeg are detected automatically. See Settings & Logs for diagnostics.')
        self.tree(f,'raw')
    def extract_only(self):
        p=self.require();ff,_=self.tools();a=int(self.v('audio_index').get());self.start('Extract WAV',lambda r:extract(p,ff,r,a))
    def asr(self):
        p=self.require();ff,_,wh,model,threads=self.tools(True);a=int(self.v('audio_index').get())
        if p.data['zh'] and not messagebox.askyesno(APP_NAME,'Replace Chinese draft and invalidate downstream approvals?'):return
        self.start('Chinese transcription',lambda r:transcribe(p,ff,wh,model,threads,r,a),lambda _:self.select('Review'))
    def import_chinese(self):
        p=self.require();name=filedialog.askopenfilename(filetypes=[('Timed transcript','*.srt *.tsv')])
        if name:
            rows=validate(read_timed(name,'C'),p.duration)
            if p.data['zh'] and not messagebox.askyesno(APP_NAME,'Replace original AND corrected Chinese? For corrected-only import, use Review instead.'):return
            p.set_track('raw',rows);p.set_track('zh',[dict(c) for c in rows]);self.refresh()
    def import_corrected(self):
        p=self.require()
        name=filedialog.askopenfilename(filetypes=[('Corrected transcript','*.srt *.tsv')])
        if not name:return
        rows=validate(read_timed(name,'C'),p.duration)
        if p.data['zh'] and not messagebox.askyesno(APP_NAME,'Replace corrected Chinese only? Raw transcript is preserved; downstream approvals are invalidated.'):return
        p.set_track('zh',rows);self.refresh()
    def build_review(self):
        f=self.pages['Review'];self.note(f,'Review corrected Chinese against the original recording and technical specification. Original transcript remains separate.')
        r=self.strip(f);self.btn(r,'Edit Selected',lambda:self.edit('zh'));self.btn(r,'Split Selected',lambda:self.split('zh'));self.btn(r,'Merge Next',lambda:self.merge('zh'));self.btn(r,'Approve Chinese',lambda:self.approve('zh'));r=self.strip(f);self.btn(r,'Edit Glossary',self.glossary);self.btn(r,'Term Suggestions',self.terms)
        r=self.strip(f);self.btn(r,'Import Corrected SRT / TSV',self.import_corrected);self.btn(r,'Find / Replace',lambda:self.find_replace('zh'));r=self.strip(f);self.btn(r,'Previous',lambda:self.move_row('zh',-1));self.btn(r,'Next',lambda:self.move_row('zh',1));self.btn(r,'Play Selected Segment',lambda:self.preview('zh'))
        self.tree(f,'zh')
    def tree(self,parent,key):
        frm=ttk.Frame(parent);frm.pack(fill='both',expand=True,pady=5)
        cols=('id','start','end','text','status')
        t=ttk.Treeview(frm,columns=cols,show='headings',selectmode='browse')
        for c,n,w in zip(cols,['ID','Start','End','Text','Approval'],[70,120,120,590,100]):t.heading(c,text=n);t.column(c,width=w,stretch=c=='text')
        vs=ttk.Scrollbar(frm,orient='vertical',command=t.yview);hs=ttk.Scrollbar(frm,orient='horizontal',command=t.xview)
        t.configure(yscrollcommand=vs.set,xscrollcommand=hs.set);vs.pack(side='right',fill='y');hs.pack(side='bottom',fill='x');t.pack(fill='both',expand=True)
        self.trees[key]=t
        if key!='raw':t.bind('<Double-1>',lambda e:self.safe(lambda:self.edit(key)))
    def selected(self,key):
        p=self.require();sel=self.trees[key].selection()
        if not sel:raise ToolError('Select one row.')
        idx=next(i for i,c in enumerate(p.data[key]) if c['id']==sel[0])
        return p,idx
    def dialog(self,title):
        win=tk.Toplevel(self.root);win.title(title);win.transient(self.root);place(win,self.root,(850,560))
        win.grab_set();win.bind('<Escape>',lambda e:win.destroy())
        return win
    def text_dialog(self,title,initial,extra='',readonly=False):
        win=self.dialog(title);result=[]
        footer=ttk.Frame(win,padding=8);footer.pack(side='bottom',fill='x')
        def ok():result.append(txt.get('1.0','end-1c'));win.destroy()
        ttk.Button(footer,text='Approve / Continue' if readonly else 'Apply',command=ok).pack(side='right')
        ttk.Button(footer,text='Cancel',command=win.destroy).pack(side='right',padx=4)
        if extra:
            lbl=ttk.Label(win,text=extra,wraplength=650,justify='left');lbl.pack(fill='x',padx=10,pady=8)
            win.bind('<Configure>',lambda e:lbl.configure(wraplength=max(160,win.winfo_width()-24)) if e.widget==win else None)
        txt=scroll_text(win,initial,readonly)
        win.bind('<Control-Return>',lambda e:ok())
        txt.focus_set();win.wait_window();return result[0] if result else None
    def edit(self,key):
        p,i=self.selected(key);c=p.data[key][i]
        win=self.dialog('Edit '+c['id'])
        footer=ttk.Frame(win,padding=8);footer.pack(side='bottom',fill='x')
        start=tk.StringVar(value=tc(c['start_ms']));end=tk.StringVar(value=tc(c['end_ms']))
        def save_edit():
            try:
                row=dict(c,start_ms=ms(start.get()),end_ms=ms(end.get()),text=txt.get('1.0','end-1c'))
                if key=='en_sub':row['parent']=parent.get()
                rows=[dict(x) for x in p.data[key]];rows[i]=row;rows.sort(key=lambda x:x['start_ms'])
                p.set_track(key,rows);self.refresh();win.destroy()
            except Exception as exc:messagebox.showerror(APP_NAME,str(exc),parent=win)
        ttk.Button(footer,text='Save Changes',command=save_edit).pack(side='right')
        ttk.Button(footer,text='Cancel',command=win.destroy).pack(side='right',padx=4)
        fields=ttk.Frame(win,padding=8);fields.pack(fill='x')
        for label,var in [('Start Time',start),('End Time',end)]:
            row=ttk.Frame(fields);row.pack(fill='x',pady=2);ttk.Label(row,text=label,width=12).pack(side='left',padx=4);ttk.Entry(row,textvariable=var,width=18).pack(side='left',padx=4)
        if key=='en_sub':
            parent=tk.StringVar(value=c.get('parent',''));row=ttk.Frame(win,padding=8);row.pack(fill='x')
            ttk.Label(row,text='Narration ID').pack(side='left');ttk.Entry(row,textvariable=parent).pack(side='left',padx=6)
        ttk.Label(win,text='Subtitle / Narration Text (Ctrl+Enter to save)').pack(anchor='w',padx=10)
        txt=scroll_text(win,c['text']);txt.focus_set()
        win.bind('<Control-Return>',lambda e:save_edit());win.wait_window()
    def move_row(self,key,delta):
        t=self.trees[key];ids=t.get_children()
        if not ids:return
        selected=t.selection();i=ids.index(selected[0]) if selected else (-1 if delta>0 else len(ids))
        n=ids[max(0,min(len(ids)-1,i+delta))];t.selection_set(n);t.focus(n);t.see(n)
    def find_replace(self,key):
        p=self.require();win=self.dialog('Find / Replace')
        footer=ttk.Frame(win,padding=8);footer.pack(side='bottom',fill='x')
        find=tk.StringVar();replace=tk.StringVar();label=tk.StringVar(value='Literal, case-sensitive text search.')
        for title,var in [('Find',find),('Replace with',replace)]:
            row=ttk.Frame(win,padding=8);row.pack(fill='x');ttk.Label(row,text=title,width=16).pack(side='left');ttk.Entry(row,textvariable=var).pack(side='left',fill='x',expand=True)
        ttk.Label(win,textvariable=label,wraplength=400).pack(anchor='w',padx=8,pady=4)
        def matches():
            q=find.get()
            if not q:label.set('Enter text to find.');return []
            return [r['id'] for r in p.data[key] if q in r['text']]
        def next_match():
            ids=matches()
            if not ids:label.set('No matches (or empty search).');return
            t=self.trees[key];sel=t.selection();i=ids.index(sel[0])+1 if sel and sel[0] in ids else 0
            target=ids[i%len(ids)];t.selection_set(target);t.see(target);label.set(f'{len(ids)} matching segments; selected {target}.')
        def replace_all():
            try:
                rows,count=literal_replace(p.data[key],find.get(),replace.get())
                if not count:label.set('No matches.');return
                if rows==p.data[key]:label.set('No changes.');return
                validate(rows,p.duration)
                if messagebox.askyesno(APP_NAME,f'Replace {count} occurrence(s)? This invalidates downstream approvals.',parent=win):
                    p.set_track(key,rows);self.refresh();label.set(f'Replaced {count} occurrence(s).')
            except Exception as exc:messagebox.showerror(APP_NAME,str(exc),parent=win)
        ttk.Button(footer,text='Close',command=win.destroy).pack(side='right')
        ttk.Button(footer,text='Replace All',command=replace_all).pack(side='right',padx=4)
        ttk.Button(footer,text='Find Next',command=next_match).pack(side='right',padx=4)
        win.wait_window()
    def split(self,key):
        p,i=self.selected(key);c=p.data[key][i];words=c['text'].split()
        a=c['text'][:len(c['text'])//2];b=c['text'][len(c['text'])//2:]
        init=json.dumps({'split':tc((c['start_ms']+c['end_ms'])//2),'first':a,'second':b},ensure_ascii=False,indent=2)
        res=self.text_dialog('Split cue',init,'Edit both texts and split timestamp. Preserve all technical meaning.')
        if res is None:return
        j=json.loads(res);t=ms(j['split']);rows=[dict(x) for x in p.data[key]]
        rows[i:i+1]=[dict(c,end_ms=t,text=j['first']),dict(c,id=c['id']+'-'+uuid.uuid4().hex[:5],start_ms=t,text=j['second'])]
        if not c['start_ms']<t<c['end_ms']:raise ToolError('Split point must lie inside selected item.')
        p.set_track(key,rows);self.refresh()
    def merge(self,key):
        p,i=self.selected(key);rows=[dict(x) for x in p.data[key]]
        if i+1>=len(rows):raise ToolError('There is no following cue.')
        a,b=rows[i:i+2]
        if key=='en_sub' and a.get('parent')!=b.get('parent'):raise ToolError('Merge only subtitles in same narration block.')
        if not messagebox.askyesno(APP_NAME,'Merge selected with next, including the gap?'):return
        new=dict(a,end_ms=b['end_ms'],text=a['text']+' '+b['text'])
        if key=='blocks':new['source_ids']=list(dict.fromkeys(a.get('source_ids',[])+b.get('source_ids',[])))
        rows[i:i+2]=[new];p.set_track(key,rows);self.refresh()
    def approve(self,key):
        p=self.require();validate(p.data[key],p.duration)
        warnings=subtitle_warnings(p.data[key]) if key in ('en_sub','bi_sub','zh') else []
        if key=='en_sub' and p.data['blocks']:
            warnings+=mapping_issues(p.data[key],p.data['blocks'])
        if key=='blocks' and p.data['zh'] and not p.approved('zh'):raise ToolError('Approve corrected Chinese first.')
        msg='Confirm ALL selected track content, technical terms, numbers, steps, timing and meaning against the actual video.\n'
        if warnings:msg+='\nWarnings (full report saved):\n'+'\n'.join(warnings[:12])+'\n'
        atomic(p.root/'verification'/f'{key}_review_warnings.txt','\n'.join(warnings))
        if messagebox.askyesno(APP_NAME,msg+'\nApprove this revision?'):p.approve(key);self.refresh()
    def set_glossary(self,terms):
        p=self.require()
        if not isinstance(terms,list) or any(not isinstance(x,dict) or not all(isinstance(x.get(k),str) for k in ('zh','en','spoken')) or not x['en'] for x in terms):raise ToolError('Glossary requires zh/en/spoken strings.')
        p.data['glossary']=terms;p.data['voice']=None
        for k in ['blocks','en_sub','bi_sub']:p.data['approved'].pop(k,None)
        p.save();self.refresh()
    def glossary(self):
        p=self.require();v=self.text_dialog('Model Technical Glossary',json.dumps(p.data['glossary'],ensure_ascii=False,indent=2),'Changes invalidate English approval and voice. zh is recognition hint; spoken affects TTS only.')
        if v is not None:self.set_glossary(json.loads(v))
    def terms(self):
        p=self.require();rows=review_terms(p.data['zh'],p.data['glossary']);self.text_dialog('Term Suggestions',json.dumps(rows,ensure_ascii=False,indent=2),'Suggestions only; compare source, do not blindly replace.',True)
    def build_translation(self):
        f=self.pages['Translation'];self.note(f,'Offline: edit/import English. External text exchange or authorized API sends only text you explicitly approve. No media upload.')
        r=self.strip(f);self.btn(r,'Create English Draft',self.create_draft);self.btn(r,'Import English SRT / TSV',self.import_blocks);self.btn(r,'Export AI Request',self.export_request);self.btn(r,'Import AI JSON',self.import_response);self.btn(r,'Approved API',self.api)
        r=self.strip(f);self.btn(r,'Edit Selected',lambda:self.edit('blocks'));self.btn(r,'Split Selected',lambda:self.split('blocks'));self.btn(r,'Merge Next',lambda:self.merge('blocks'));self.btn(r,'Approve Narration',lambda:self.approve('blocks'));r=self.strip(f);self.btn(r,'Preview Range',lambda:self.preview('blocks'))
        self.btn(self.strip(f),'Find / Replace',lambda:self.find_replace('blocks'))
        self.tree(f,'blocks')
    def create_draft(self):
        p=self.require()
        if not p.approved('zh'):raise ToolError('Approve Chinese first.')
        if p.data['blocks'] and not messagebox.askyesno(APP_NAME,'Replace existing English draft?'):return
        p.set_track('blocks',[dict(id=f'B{i:03}',start_ms=c['start_ms'],end_ms=c['end_ms'],text='[TRANSLATE] '+c['text'],source_ids=[c['id']]) for i,c in enumerate(p.data['zh'],1)]);self.refresh()
    def import_blocks(self):
        p=self.require();name=filedialog.askopenfilename(filetypes=[('Timed English','*.srt *.tsv')])
        if name:
            rows=read_timed(name,'B')
            for c in rows:c['source_ids']=[z['id'] for z in p.data['zh'] if z['start_ms']<c['end_ms'] and z['end_ms']>c['start_ms']]
            p.set_track('blocks',rows);self.refresh()
    def get_request(self):
        p=self.require()
        if not p.approved('zh'):raise ToolError('Approve Chinese first.')
        req=translation_request(p.data['zh'],p.data['glossary'])
        val=self.text_dialog('Review/redact AI request',json.dumps(req,ensure_ascii=False,indent=2),'Remove confidential information (SN, MAC, credentials, customer names). Text export does not itself contact an AI, but pasting/sending is external transfer.')
        if val is None:return None
        change=json.loads(val)
        if not isinstance(change,dict) or set(change)!={'schema','instructions','terms','segments'} or not isinstance(change['segments'],list) or [c.get('id') for c in change['segments']]!=[c['id'] for c in req['segments']]:raise ToolError('Keep schema and segment IDs unchanged.')
        return change
    def export_request(self):
        req=self.get_request()
        if req is None:return
        name=filedialog.asksaveasfilename(defaultextension='.json',initialfile='translation_request.json')
        if name:write_json(name,req)
    def apply_response(self,obj):
        p=self.require();rows,w=import_translation(obj,p.data['zh']);p.set_track('blocks',rows)
        atomic(p.root/'verification'/'translation_warnings.txt','\n'.join(w))
        if w:messagebox.showwarning(APP_NAME,'Review numeric/condition changes:\n'+'\n'.join(w[:12]))
        self.refresh()
    def import_response(self):
        name=filedialog.askopenfilename(filetypes=[('AI JSON','*.json')])
        if name:self.apply_response(read_json(name))
    def api(self):
        p=self.require();req=self.get_request()
        if req is None:return
        s=self.settings();endpoint=s['endpoint'];model=s['api_model']
        if not messagebox.askyesno(APP_NAME,f'Send the reviewed text to:\n{endpoint}\nModel: {model}\nNo media. Confirm company authorization and data policy.'):return
        p.event('API_CONSENT','APPROVED',digest(req))
        def job(r):
            # No automatic retries; cancellation prevents applying a late response.
            r.check();result=approved_api(req,endpoint,model,True);r.check();return result
        self.start('Authorized AI translation',job,self.apply_response)
    def build_voice(self):
        f=self.pages['Narration'];self.note(f,'Narration blocks are independent of short subtitle cues. Use actual installed US English voice. Higher speed needs listening review.')
        self.voice_combo=self.line(f,'Voice','voice','',choices=['Microsoft Zira Desktop'])
        self.line(f,'Maximum SAPI rate','maxrate','4',choices=['0','1','2','3','4','5','6','7','8','9','10']);self.line(f,'Maximum tempo multiplier','maxtempo','1.15',choices=['1.00','1.05','1.10','1.15'])
        r=self.strip(f);self.btn(r,'Check Installed Voices',self.check_voices);self.btn(r,'Generate / Fit All',self.generate);self.btn(r,'Import Existing English WAV',self.import_audio);r=self.strip(f);self.btn(r,'Listen Master',lambda:open_local(verify_master(self.require(),False)));self.btn(r,'Approve Voice',self.approve_voice)
        self.btn(self.strip(f),'Test Voice',self.test_voice)
        self.voice_label=tk.StringVar();ttk.Label(f,textvariable=self.voice_label,wraplength=1000).pack(anchor='w',pady=10)
        self.note(f,'All blocks are checked. Failed timing is listed in voice_timing.csv; edit the narration and retry. Unchanged segments are reused from cache. No clipped speech.')
        self.btn(self.strip(f),'Open Timing Report',lambda:open_local(self.require().root/'05_voice'/'voice_timing.csv'))
    def apply_voices(self,voices):
        self.voice_info={x['name']:x for x in voices if x.get('culture')=='en-US'}
        self.voice_combo.configure(values=list(self.voice_info))
        current=self.v('voice').get()
        choice=choose_voice(voices,current)
        # Never silently select a male voice. Explicit alternatives remain selectable.
        self.v('voice').set(choice)
        return choice
    def check_voices(self):
        self.apply_voices([])
        def done(v):
            if not self.apply_voices(v):
                messagebox.showwarning(APP_NAME,'No enabled en-US female Windows SAPI voice. Install an approved English speech pack or explicitly choose another available voice.')
        self.start('Enumerate Windows voices',sapi_list,done)
    def test_voice(self):
        voice=self.v('voice').get()
        if voice not in self.voice_info:raise ToolError('Check Installed Voices and select an English voice first.')
        folder=CONFIG.parent/'voice_test';folder.mkdir(parents=True,exist_ok=True)
        dest=folder/'voice_test.wav'
        def job(r):
            render_sapi('This is the English voice test for the AI Training Video Tool.',voice,0,dest,r)
            return dest
        self.start('Test Windows voice',job,open_local)
    def generate(self):
        p=self.require();ff,_=self.tools();voice=self.v('voice').get();r=int(self.v('maxrate').get());tempo=float(self.v('maxtempo').get())
        if any('[TRANSLATE]' in b['text'] for b in p.data['blocks']):raise ToolError('Finish English translation first.')
        if not voice:raise ToolError('No voice selected. Check Installed Voices and select an available English voice.')
        if voice not in self.voice_info:raise ToolError('Check Installed Voices before generating narration.')
        gender=self.voice_info[voice].get('gender','').lower()
        if gender!='female' and not messagebox.askyesno(APP_NAME,'Selected voice is not female. Explicitly use this voice instead?'):return
        if r>4 and not messagebox.askyesno(APP_NAME,'Fast speech may reduce clarity. Explicitly allow rates >4 and review every affected segment?'):return
        self.start('Voice generation',lambda run:build_master(p,voice,ff,run,maxrate=r,maxtempo=tempo))
    def import_audio(self):
        p=self.require();name=filedialog.askopenfilename(filetypes=[('Existing English audio','*.wav *.mp3')])
        if name:
            ff,_=self.tools();self.start('Import English audio',lambda r:import_master(p,name,ff,r))
    def approve_voice(self):
        p=self.require();verify_master(p,False)
        if messagebox.askyesno(APP_NAME,'Have you listened to all speech, checked sync and pronunciation, and confirmed no words are cut?'):
            p.data['voice']['reviewed']=True;p.save();self.refresh()
    def build_timeline(self):
        f=self.pages['Timeline'];self.note(f,'Edit English display cues separately from narration. Auto timing is approximate; preview and approve. Chinese and bilingual tracks can be exported separately.')
        r=self.strip(f);self.btn(r,'Import English Subtitle SRT',self.import_sub);self.btn(r,'Auto Split / Align',self.auto_sub);self.btn(r,'Edit Selected',lambda:self.edit('en_sub'));self.btn(r,'Split Selected',lambda:self.split('en_sub'));self.btn(r,'Merge Next',lambda:self.merge('en_sub'));r=self.strip(f);self.btn(r,'Approve English Subtitles',lambda:self.approve('en_sub'));self.btn(r,'Preview Range',lambda:self.preview('en_sub'))
        self.timeline_label=tk.StringVar(value='No subtitles loaded')
        ttk.Label(f,textvariable=self.timeline_label).pack(anchor='w',pady=3)
        self.timeline_tabs=ttk.Notebook(f);self.timeline_tabs.pack(fill='both',expand=True)
        a=ttk.Frame(self.timeline_tabs,padding=4);b=ttk.Frame(self.timeline_tabs,padding=4)
        self.timeline_tabs.add(a,text='English display timeline');self.timeline_tabs.add(b,text='Bilingual display timeline')
        self.tree(a,'en_sub')
        r=self.strip(b);self.btn(r,'Create Bilingual Draft',self.create_bilingual);self.btn(r,'Edit Bilingual',lambda:self.edit('bi_sub'));self.btn(r,'Approve Bilingual',lambda:self.approve('bi_sub'))
        self.tree(b,'bi_sub')
    def preview(self,key):
        p,i=self.selected(key);c=p.data[key][i];ff,_=self.tools()
        english=key!='zh' and bool(p.data.get('voice'))
        self.start('Render range preview',lambda r:preview_range(p,ff,r,c['start_ms'],c['end_ms'],english,key if key in ('zh','en_sub','bi_sub') else None),open_local)
    def import_sub(self):
        p=self.require();name=filedialog.askopenfilename(filetypes=[('SubRip','*.srt')])
        if name:p.set_track('en_sub',associate(parse_srt(name),p.data['blocks']));self.refresh();self.timeline_tabs.select(0)
    def auto_sub(self):
        p=self.require()
        if not p.approved('blocks'):raise ToolError('Approve narration first.')
        ends=(p.data.get('voice') or {}).get('actual_ends',{})
        if p.data['en_sub'] and not messagebox.askyesno(APP_NAME,'Replace the existing English subtitle timeline? Approval will be reset.'):return
        p.set_track('en_sub',make_subtitles(p.data['blocks'],ends));self.refresh();self.timeline_tabs.select(0)
        msg=f"Created {len(p.data['en_sub'])} English subtitle cues. Preview and approve before export."
        self.status.set(msg);messagebox.showinfo(APP_NAME,msg)
    def create_bilingual(self):
        p=self.require()
        if not p.approved('en_sub') or not p.approved('zh'):raise ToolError('Approve English and Chinese subtitles first.')
        p.set_track('bi_sub',bilingual(p.data['en_sub'],p.data['zh']));self.refresh();self.timeline_tabs.select(1)
    def build_export(self):
        f=self.pages['Export & QA'];self.note(f,'Audio, subtitle language, subtitle mode and compression are separate. Source picture stays unchanged in Preserve + switchable mode when compatible.')
        r=self.strip(self.export_actions);self.btn(r,'Render & Verify MP4',self.export);self.btn(r,'Play Latest Export',self.play_export);self.btn(r,'Approve Latest Final',self.approve_final)
        r=self.strip(self.export_actions);self.btn(r,'Open Project Folder',self.open_folder);self.btn(r,'Open Export Folder',lambda:open_local(Path(self.latest()[1]['path']).parent))
        ttk.Label(f,text='NEXT EXPORT SETTINGS',style='Section.TLabel').pack(anchor='w',pady=(4,5))
        self.line(f,'Audio','audio_mode','English',choices=['English','Original Chinese']);self.line(f,'Subtitle Language','sub_lang','English',choices=['English','Chinese','Bilingual','None']);self.line(f,'Subtitle Mode','sub_mode','Switchable',choices=['Switchable','Burn-in','Sidecar only']);self.line(f,'Video Quality','quality','Preserve',choices=QUALITIES)
        self.crf_box=self.line(f,'Custom CRF (16–30)','custom_crf','21',choices=[str(n) for n in range(16,31)])
        self.v('quality').trace_add('write',self.update_crf_state);self.update_crf_state()
        self.line(f,'Export destination (optional)','export_destination','',browse='dir')
        self.note(f,'Blank destination = project/07_export. Each run creates a new folder. Custom CRF applies only to Custom quality; lower values mean higher quality / usually larger files.')
        r=self.strip(f);self.btn(r,'Subtitle Style',self.edit_style);self.btn(r,'Preview Subtitle Style',self.style_preview);self.btn(r,'Use Project Destination',lambda:self.v('export_destination').set(''))
        self.estimate_label=tk.StringVar();ttk.Label(f,textvariable=self.estimate_label,wraplength=1050).pack(anchor='w',pady=2)
        for k in ('sub_lang','sub_mode','quality','custom_crf','audio_mode'):self.v(k).trace_add('write',lambda *_:self.estimate_label.set(''))
        self.style_label=tk.StringVar();ttk.Label(f,textvariable=self.style_label,wraplength=1050).pack(anchor='w',pady=3);self.update_style_label()
        ttk.Separator(f).pack(fill='x',pady=8)
        ttk.Label(f,text='LATEST COMPLETED EXPORT (not the settings above)',style='Section.TLabel').pack(anchor='w')
        self.export_label=tk.StringVar(value='No completed export.');ttk.Label(f,textvariable=self.export_label,wraplength=1050,justify='left').pack(anchor='w',pady=8)
    def update_crf_state(self,*_):
        self.crf_box.configure(state='readonly' if self.v('quality').get()=='Custom' else 'disabled')
    def active_crf(self):
        return int(self.v('custom_crf').get()) if self.v('quality').get()=='Custom' else 21
    def update_style_label(self):
        s=self.subtitle_style
        self.style_label.set(f"Burn-in only: {s['font']} / {s['color']} / size {s['size']} / outline {s['outline']} / {s['position']} / background opacity {s['background']}%")
    def edit_style(self):
        win=self.dialog('Burn-in Subtitle Style');values={}
        footer=ttk.Frame(win,padding=8);footer.pack(side='bottom',fill='x')
        def preset(data):
            for k,v in data.items():values[k].set(str(v))
        def apply():
            try:
                self.subtitle_style=style_options({k:int(v.get()) if k in ('size','outline','shadow','margin','background') else v.get() for k,v in values.items()})
                if self.project:self.project.data['subtitle_style']=dict(self.subtitle_style);self.project.save()
                self.estimate_label.set('');self.update_style_label();win.destroy()
            except Exception as e:messagebox.showerror(APP_NAME,str(e),parent=win)
        ttk.Button(footer,text='Apply',command=apply).pack(side='right')
        ttk.Button(footer,text='Cancel',command=win.destroy).pack(side='right',padx=4)
        ttk.Button(footer,text='RC6 Style',command=lambda:preset(LEGACY_STYLE)).pack(side='left')
        ttk.Button(footer,text='RC8 Default',command=lambda:preset(DEFAULT_STYLE)).pack(side='left',padx=4)
        body=ttk.Frame(win,padding=8);body.pack(fill='both',expand=True)
        canvas=tk.Canvas(body,highlightthickness=0);bar=ttk.Scrollbar(body,orient='vertical',command=canvas.yview)
        canvas.configure(yscrollcommand=bar.set);bar.pack(side='right',fill='y');canvas.pack(side='left',fill='both',expand=True)
        f=ttk.Frame(canvas);wid=canvas.create_window((0,0),window=f,anchor='nw')
        f.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all')));canvas.bind('<Configure>',lambda e:canvas.itemconfigure(wid,width=e.width))
        for k,label,choices in [('font','Font',['Auto','Arial','Segoe UI','Microsoft JhengHei']),('color','Text color',['White','Yellow']),('size','Font size',range(10,27)),('outline','Outline',range(4)),('shadow','Shadow',range(3)),('margin','Vertical margin',range(4,61)),('position','Position',['Bottom','Top']),('background','Background opacity %',range(0,81,10))]:
            row=ttk.Frame(f);row.pack(fill='x',pady=3);ttk.Label(row,text=label,width=22).pack(side='left')
            val=tk.StringVar(value=str(self.subtitle_style[k]));values[k]=val
            ttk.Combobox(row,textvariable=val,values=[str(x) for x in choices],state='readonly').pack(side='left',fill='x',expand=True)
        ttk.Label(f,text='0% background = outline only. Nonzero opacity = subtitle box. Preview on actual video.',wraplength=450).pack(anchor='w',pady=6)
        win.bind('<Control-Return>',lambda e:apply());win.wait_window()
    def style_preview(self):
        from tkinter import simpledialog
        p=self.require()
        if self.v('sub_mode').get()!='Burn-in':raise ToolError('Select Burn-in first. Other modes use player subtitle styling.')
        ff,_=self.tools()
        start=simpledialog.askfloat('Preview Subtitle Style','Start time in seconds (renders up to 10 seconds, silent video):',initialvalue=0,minvalue=0,maxvalue=p.duration/1000,parent=self.root)
        if start is None:return
        lang=self.v('sub_lang').get();quality=self.v('quality').get();style=dict(self.subtitle_style);crf=self.active_crf()
        def done(out):
            length=min(10,p.duration/1000-start)
            estimate=(out.stat().st_size/length+(96000 if quality=='Compact' else 128000)/8)*p.duration/1000
            self.estimate_label.set(f'Sample-based estimate: ~{estimate/1e6:.1f} MB (10-second or shorter silent preview + nominal audio; not a target or guarantee).')
            open_local(out)
        self.start('Render subtitle style preview',lambda r:preview_subtitle_style(p,ff,r,lang,quality,start,style,crf),done)
    def export(self):
        p=self.require();ff,fp=self.tools()
        opts=[self.v(k).get() for k in ('audio_mode','sub_lang','sub_mode','quality')]
        dest=self.v('export_destination').get().strip() or None
        style=dict(self.subtitle_style);crf=self.active_crf()
        self.start('Export / technical verification',lambda r:export_video(p,ff,fp,r,*opts,destination=dest,style=style,custom_crf=crf),
                   lambda out:messagebox.showinfo(APP_NAME,'Technical verification PASS. Play Latest Export and review before approval.\n'+str(out)))
    def latest(self):
        p=self.require()
        if not p.data['exports']:raise ToolError('No exported film.')
        e=p.data['exports'][-1]
        if not Path(e['path']).is_file():raise ToolError('Export moved or deleted.')
        return p,e
    def play_export(self):open_local(self.latest()[1]['path'])
    def approve_final(self):
        p,e=self.latest()
        if sha(e['path'])!=e['hash']:raise ToolError('Export was modified.')
        if messagebox.askyesno(APP_NAME,'Confirm full playback, exact technical meaning, voice sync, subtitle visibility/selection, and picture legibility. Mark this exported file as manually approved?'):
            e['status']='MANUAL APPROVED';e['approved_at']=now();p.save();write_json(Path(e['path']).parent/'manual_approval.json',e);self.refresh()
    def build_settings(self):
        f=self.pages['Settings & Logs'];self.note(f,'Blank paths = bundled tools and model (recommended). No runtime downloads or PATH fallback. Keep the entire Windows artifact together. Optional explicit overrides are for approved tools only.')
        self.line(f,'FFmpeg override','ffmpeg',browse='file');self.line(f,'FFprobe override','ffprobe',browse='file');self.line(f,'Whisper CLI override','whisper',browse='file');self.line(f,'Model override (.bin)','model_path',browse='file');self.line(f,'CPU threads','threads','6')
        self.line(f,'Approved API endpoint','endpoint');self.line(f,'API model','api_model')
        self.note(f,'API key must be set as ATVT_API_KEY environment variable before launch. No key is saved.')
        r=self.strip(f);self.btn(r,'Use Bundled Defaults',self.restore_bundle);self.btn(r,'Save Settings',self.save_settings);self.btn(r,'Check Dependencies',self.deps)
        r=self.strip(f);self.btn(r,'Open Environment Logs',lambda:open_local(CONFIG.parent/'logs'));self.btn(r,'Open Execution Log',lambda:open_local(self.require().root/'logs'/'execution.jsonl'));self.btn(r,'Open Debug Log',lambda:open_local(self.require().root/'logs'/'debug.log'))
        self.dep_label=tk.StringVar(value='Waiting for environment check...');ttk.Label(f,textvariable=self.dep_label,wraplength=1000,justify='left').pack(anchor='w',pady=8)
    def save_settings(self):
        write_json(CONFIG,self.settings());self.status.set('Settings saved (no API credentials).')
    def restore_bundle(self):
        for k in ('ffmpeg','ffprobe','whisper','model_path'):self.v(k).set('')
        self.save_settings();self.deps()
    def initial_check(self):
        if self.running:self.root.after(250,self.initial_check);return
        self.deps(initial=True)
    def deps(self,initial=False):
        s=self.settings();folder=self.v('parent').get()
        self.environment_status.set('Environment: CHECKING')
        def job(r):
            rows,voices=environment_check(self.deploy,s,folder,r,sapi_list)
            write_json(CONFIG.parent/'logs'/'environment_check.json',{'version':VERSION,'time':now(),'results':rows})
            return rows,voices
        def done(result):
            rows,voices=result
            self.apply_voices(voices)
            blocked=[x for x in rows if x['status']!='READY']
            self.dep_label.set('\n'.join(f"{x['item']}: {x['status']} | {x['detail']}" for x in rows))
            self.environment_status.set(f'Environment: {len(blocked)} BLOCKED' if blocked else 'Environment: READY')
            if initial and blocked:self.select('Settings & Logs')
            if not initial:
                msg=f'{len(rows)-len(blocked)}/{len(rows)} READY. '+('Blocked: '+', '.join(x['item'] for x in blocked) if blocked else 'All dependencies ready.')
                (messagebox.showwarning if blocked else messagebox.showinfo)(APP_NAME,msg+'\nSee Settings & Logs for full details.')
        self.start('Dependency check',job,done)
    def select(self,name):self.tabs.select(self.page_outer[name])
    def run_next(self):
        p=self.require();d=p.data
        if self.quick.get()=='Advanced':raise ToolError('Advanced Mode: choose individual stage tabs.')
        if self.v('audio_mode').get()=='Original Chinese' and self.v('sub_lang').get()=='None':self.select('Export & QA');self.export();return
        if not d['zh']:self.select('Transcribe');self.asr()
        elif not p.approved('zh'):self.select('Review');self.status.set('Review and approve Chinese, then Run Next Stage.')
        elif self.v('audio_mode').get()=='Original Chinese' and self.v('sub_lang').get()=='Chinese':self.select('Export & QA');self.export()
        elif not p.approved('blocks'):self.select('Translation');self.status.set('Translate / review English and approve before voice.')
        elif self.v('audio_mode').get()=='English' and not d.get('voice'):self.select('Narration');self.generate()
        elif self.v('audio_mode').get()=='English' and not d['voice'].get('reviewed'):self.select('Narration');self.status.set('Listen to the master and approve voice.')
        elif self.v('sub_lang').get() in ('English','Bilingual') and not p.approved('en_sub'):
            self.select('Timeline')
            if not d['en_sub']:self.auto_sub()
            self.status.set('Review and approve English subtitles.')
        elif self.v('sub_lang').get()=='Bilingual' and not p.approved('bi_sub'):
            self.select('Timeline')
            if not d['bi_sub']:self.create_bilingual()
            self.status.set('Review and approve bilingual subtitles.')
        else:self.select('Export & QA');self.export()
    def refresh(self):
        if not self.project:return
        p=self.project;d=p.data
        self.header.set(d['model']+' / '+d['title']+'    —    '+VERSION)
        m=d['media'];self.v('current_project').set(str(p.root));self.media_label.set(f"Project: {p.root}\nSource: {d['source']}\nDuration: {tc(p.duration)} | {m['width']} × {m['height']} | {m['codec']} | audio streams: {len(m['audio'])}\nProfile: {d['workflow']}")
        for k,t in self.trees.items():
            sel=t.selection();t.delete(*t.get_children())
            for x in d[k]:
                status='APPROVED' if p.approved(k) else 'DRAFT'
                t.insert('','end',iid=x['id'],values=(x['id'],tc(x['start_ms']),tc(x['end_ms']),plain(x['text']),status))
            if sel and t.exists(sel[0]):t.selection_set(sel[0])
        v=d.get('voice');self.voice_label.set('No current English voice' if not v else f"{v['name']} | {'APPROVED' if v['reviewed'] else 'LISTEN & REVIEW'} | {v['master']}")
        self.timeline_label.set(f"English: {len(d['en_sub'])} cues | Bilingual: {len(d['bi_sub'])} cues")
        src=Path(d['source'])
        try:source_bytes=src.stat().st_size;source_size=f'{source_bytes/1e6:.2f} MB'
        except OSError:source_bytes=0;source_size='Missing or inaccessible'
        out=f"Source size: {source_size}"
        if d['exports']:
            e=d['exports'][-1];out+='\n'+e['status']+'\n'+latest_export_options(e)+'\n'+e['path']
            target=Path(e['path'])
            try:
                m=target.stat().st_size
                out+=f'\nOutput: {m/1e6:.2f} MB'
                if source_bytes:out+=f' | Size change: {100*(1-m/source_bytes):.2f}% reduction'
            except OSError:out+='\nExport file is missing or inaccessible.'
        if not d['exports']:out+='\nNo completed export for this project.'
        self.export_label.set(out)
