#!/usr/bin/env python3
"""Desktop Pet - cross-platform (Windows / macOS / Linux).
Anime character image with idle breathing, walking, particles,
dialogue, right-click menu, drag-to-move.

Usage:
    pip install Pillow
    python3 aemeath_pet.pyw

Uses reference.png with smooth animations.
"""
import os, sys, math, random, time, json

import tkinter as tk
import tkinter.font as tkfont

# ── Platform detection ──
IS_WIN = sys.platform == 'win32'
IS_MAC = sys.platform == 'darwin'
IS_LINUX = not IS_WIN and not IS_MAC

if IS_WIN:
    import ctypes

try:
    from PIL import Image, ImageTk
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

# ── Fonts per platform ──
FONT_UI = 'Microsoft YaHei' if IS_WIN else 'PingFang SC' if IS_MAC else 'Noto Sans CJK SC'
FONT_EMOJI = 'Segoe UI Emoji' if IS_WIN else 'Apple Color Emoji' if IS_MAC else 'Noto Color Emoji'

# ── Config ──
CANVAS_W, CANVAS_H = 300, 350
PET_CX, PET_BASE_Y = CANVAS_W // 2, 300
TRANS_COLOR = '#010101'
GROUND_RATIO = 0.82
GRAVITY = 0.5
WALK_SPEED = 2.2
IDLE_MIN, IDLE_MAX = 2000, 6000
WALK_MIN, WALK_MAX = 3000, 8000
SIT_MIN, SIT_MAX = 4000, 10000
GLITCH_CHANCE = 0.002

# Where the image file lives — same folder as this script/exe
if getattr(sys, 'frozen', False):
    SCRIPT_DIR = os.path.dirname(sys.executable)
else:
    SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REF_IMAGE = os.path.join(SCRIPT_DIR, 'reference.png')
PET_SCALE = 0.22  # scale factor for display

# ── Particle ──
class Particle:
    __slots__ = ('x','y','vx','vy','life','max_life','color','size','kind','rot')
    def __init__(self, x, y, vx, vy, life, color, size, kind='circle'):
        self.x=x; self.y=y; self.vx=vx; self.vy=vy
        self.life=life; self.max_life=life; self.color=color
        self.size=size; self.kind=kind
        self.rot=random.random()*math.pi*2
    @property
    def alpha(self): return max(0, self.life/self.max_life)
    @property
    def alive(self): return self.life>0
    def update(self, dt):
        self.life-=dt; self.x+=self.vx*dt*0.05
        self.y+=self.vy*dt*0.05; self.vy-=0.015*dt*0.05

# ═══════════════════════════════════════════════════
class HumanPet:
    """A cross-platform desktop pet drawn from an image."""
    def __init__(self):
        self.root=tk.Tk(); self.root.withdraw()
        sw=self.root.winfo_screenwidth(); sh=self.root.winfo_screenheight()
        self.screen_w=sw; self.screen_h=sh
        self.ground_y=int(sh*GROUND_RATIO)

        self.pet_x=random.randint(200,sw-200)
        self.pet_y=self.ground_y; self.pet_vy=0.0
        self.target_x=self.pet_x; self.target_y=self.pet_y
        self.facing=1; self.state='idle'
        self.state_timer=random.randint(500,2000)
        self.anim_frame=0; self.heart_phase=0.0
        self.blink_timer=random.randint(3000,7000); self.blinking=False
        self.blink_end=0; self.blink_count=0
        self.glitch_timer=0

        self.follow_mouse=False; self.click_count=0
        self.speech_timer=0; self.speech_text=''
        self.chatter_timer=random.randint(10000,25000)
        self.dialogue_mode=False
        self.mood='happy'; self.mood_timer=random.randint(15000,30000)
        self.particles=[]
        self._dragging=False

        self._load_image()
        self._create_window()
        self._bind_events()
        self.root.deiconify()
        self._update_window_pos()
        self.draw_x=self.pet_x; self.draw_y=self.pet_y
        self.last_time=time.perf_counter()
        self._loop()

    # ── Image loading ──
    def _load_image(self):
        """Load reference.png, scale to PET_SCALE, pre-render with alpha."""
        self.photo = None
        self.img_w = self.img_h = 0
        if not HAS_PIL: return
        try:
            img = Image.open(REF_IMAGE).convert('RGBA')
            ow, oh = img.size
            nw = int(ow * PET_SCALE); nh = int(oh * PET_SCALE)
            img = img.resize((nw, nh), Image.LANCZOS)
            self.photo = ImageTk.PhotoImage(img)
            self.img_w, self.img_h = nw, nh
            print(f'[OK] Loaded image {nw}×{nh}')
        except Exception as e:
            print(f'[WARN] Cannot load image: {e}')

    # ── Window ──
    def _create_window(self):
        self.root.title('Desktop Pet')
        self.root.overrideredirect(True)
        self.root.wm_attributes('-topmost', True)

        if IS_WIN:
            # Windows: color-key transparency (pixel-perfect)
            self.root.wm_attributes('-transparentcolor', TRANS_COLOR)
            self.root.configure(bg=TRANS_COLOR)
            try:
                hwnd=ctypes.windll.user32.GetParent(self.root.winfo_id())
                GWL_EXSTYLE=-20; WS_EX_TOOLWINDOW=0x80; WS_EX_NOACTIVATE=0x08000000
                style=ctypes.windll.user32.GetWindowLongW(hwnd,GWL_EXSTYLE)
                style|=WS_EX_TOOLWINDOW|WS_EX_NOACTIVATE
                ctypes.windll.user32.SetWindowLongW(hwnd,GWL_EXSTYLE,style)
            except: pass
            CANVAS_BG = TRANS_COLOR
        elif IS_MAC:
            # macOS: transparent background
            self.root.configure(bg='systemTransparent')
            self.root.wm_attributes('-transparent', True)
            CANVAS_BG = 'systemTransparent'
        else:
            # Linux: dark background, try semi-transparency
            self.root.configure(bg=TRANS_COLOR)
            try: self.root.wm_attributes('-alpha', 0.92)
            except: pass
            CANVAS_BG = TRANS_COLOR

        self.canvas=tk.Canvas(self.root, width=CANVAS_W, height=CANVAS_H,
                              bg=CANVAS_BG, highlightthickness=0, bd=0)
        self.canvas.pack()

    # ── Events ──
    def _bind_events(self):
        self.canvas.bind('<Button-1>',self._on_down)
        self.canvas.bind('<B1-Motion>',self._on_drag)
        self.canvas.bind('<ButtonRelease-1>',self._on_up)
        self.canvas.bind('<Button-3>',self._on_right)
        self.canvas.bind('<Enter>',lambda e:self.canvas.config(cursor='hand2'))
        self.canvas.bind('<Leave>',lambda e:self.canvas.config(cursor=''))
        self.root.bind('<KeyPress-f>',lambda e:self._toggle_follow())
        self.root.bind('<KeyPress-w>',lambda e:self._cmd_walk())
        self.root.bind('<KeyPress-s>',lambda e:self._cmd_sit())
        self.root.bind('<KeyPress-g>',lambda e:self._cmd_glitch())
        self.root.bind('<KeyPress-r>',lambda e:self._cmd_reset())
        self.root.bind('<KeyPress-Escape>',lambda e:self.root.destroy())

    def _on_down(self,e):
        self._drag_start=(self.root.winfo_x(),self.root.winfo_y())
        self._mouse_dx=self.root.winfo_x()+PET_CX-(self.root.winfo_x()+e.x)
        self._mouse_dy=self.root.winfo_y()+PET_BASE_Y-(self.root.winfo_y()+e.y)
        self._dragging=False; self.state='dragged'
    def _on_drag(self,e):
        nx=self.root.winfo_pointerx()-PET_CX+self._mouse_dx
        ny=self.root.winfo_pointery()-PET_BASE_Y+self._mouse_dy
        if abs(nx-self._drag_start[0])>3 or abs(ny-self._drag_start[1])>3: self._dragging=True
        if self._dragging:
            self.root.geometry(f'+{nx}+{ny}')
            self.pet_x=nx+PET_CX; self.pet_y=ny+PET_BASE_Y
            self.draw_x=self.pet_x; self.draw_y=self.pet_y
    def _on_up(self,e):
        if not getattr(self,'_dragging',True): self._on_click()
        self.state='falling'; self.pet_vy=0; self.state_timer=0
    def _on_right(self,e): self._show_menu(e.x_root,e.y_root)

    def _on_click(self):
        self.click_count+=1
        self.pet_vy=-8; self.state='falling'
        self._spawn_particles(10)
        msgs={'happy':['Hi!',':)','(*^_^*)','Hello~'],
              'excited':['Wheee!','★~','Yay!'],
              'sleepy':['Zzz..','Mm?','Hmm?'],
              'grumpy':['..!','Hmph!','...']}
        self._say(random.choice(msgs.get(self.mood,['Hi!'])))
        self.mood_timer=random.randint(3000,8000)
        if random.random()<0.3:
            self.mood=random.choice(['happy','happy','excited','sleepy'])

    def _say(self,text): self.speech_text=text; self.speech_timer=2200
    def _toggle_follow(self): self.follow_mouse=not self.follow_mouse
    def _cmd_walk(self):
        self.state='walking'; self.target_x=random.randint(100,self.screen_w-100)
        self.state_timer=random.randint(WALK_MIN,WALK_MAX)
    def _cmd_sit(self): self.state='sitting'; self.state_timer=random.randint(SIT_MIN,SIT_MAX)
    def _cmd_glitch(self):
        self.state='glitch'; self.glitch_timer=random.randint(300,800)
        self._spawn_sparkles(10)
    def _cmd_reset(self):
        self.pet_x=self.screen_w//2; self.pet_y=self.ground_y
        self.pet_vy=0; self.state='idle'; self.state_timer=random.randint(IDLE_MIN,IDLE_MAX)

    # ── Right-click menu ──
    def _show_menu(self,mx,my):
        menu=tk.Menu(self.root,tearoff=0,bg='#1a0a20',fg='#FFB6D3',
                     activebackground='#FF4081',activeforeground='white',
                     font=(FONT_UI,10))
        menu.add_command(label='Pet head',command=lambda:[self._on_click(),self._reset_focus()])
        menu.add_command(label='Sparkle!',command=lambda:[self._spawn_stars(15),self._say('!'),self._reset_focus()])
        menu.add_separator()
        menu.add_command(label='Walk',command=lambda:[self._cmd_walk(),self._reset_focus()])
        menu.add_command(label='Sit',command=lambda:[self._cmd_sit(),self._reset_focus()])
        menu.add_command(label='Sleep',command=lambda:[setattr(self,'state','sleeping'),
            setattr(self,'state_timer',random.randint(8000,15000)),self._reset_focus()])
        menu.add_command(label='Glitch',command=lambda:[self._cmd_glitch(),self._reset_focus()])
        menu.add_separator()
        lb='Unfollow' if self.follow_mouse else 'Follow mouse'
        menu.add_command(label=lb,command=lambda:[self._toggle_follow(),self._reset_focus()])
        db='Talk OFF' if self.dialogue_mode else 'Talk ON'
        menu.add_command(label=db,command=lambda:[self._toggle_dialogue(),self._reset_focus()])
        menu.add_command(label='Reset',command=lambda:[self._cmd_reset(),self._reset_focus()])
        menu.add_separator()
        menu.add_command(label='Exit',command=self.root.destroy)
        try: menu.tk_popup(mx,my)
        finally: menu.grab_release()

    def _toggle_dialogue(self):
        self.dialogue_mode=not self.dialogue_mode
        self._say('Talk ON!' if self.dialogue_mode else 'Quiet...')

    def _reset_focus(self):
        try: self.root.focus_force()
        except: pass

    # ── Particles ──
    def _spawn_particles(self,n):
        for _ in range(n):
            px=PET_CX+random.randint(-15,15); py=PET_BASE_Y-100+random.randint(-20,20)
            self.particles.append(Particle(px,py,random.uniform(-1.5,1.5),
                random.uniform(1,4),random.randint(40,80),
                random.choice(['#FFD700','#FFB6D3','#66BBFF']),random.randint(4,10),'star'))
    def _spawn_stars(self,n):
        for _ in range(n):
            px=PET_CX+random.randint(-20,20); py=PET_BASE_Y-100+random.randint(-15,15)
            self.particles.append(Particle(px,py,random.uniform(-1,1),
                random.uniform(1,3),random.randint(30,60),
                random.choice(['#FFD700','#66BBFF','#FFFFFF']),random.randint(3,7),'star'))
    def _spawn_sparkles(self,n):
        for _ in range(n):
            px=PET_CX+random.randint(-15,15); py=PET_BASE_Y-110+random.randint(-20,20)
            self.particles.append(Particle(px,py,random.uniform(-2,2),
                random.uniform(-2,2),random.randint(15,35),'#66BBFF',random.randint(2,5),'spark'))
    def _spawn_zzz(self):
        self.particles.append(Particle(PET_CX+30,PET_BASE_Y-120,0.3,1.5,
            random.randint(60,100),'#B8A8D0',random.randint(6,10),'zzz'))

    # ── Drawing on canvas ──
    def _circle(self,cx,cy,r,fill,outline='',tags='pet'):
        return self.canvas.create_oval(cx-r,cy-r,cx+r,cy+r,fill=fill,outline=outline,tags=tags)
    def _oval(self,cx,cy,rx,ry,fill,outline='',tags='pet'):
        return self.canvas.create_oval(cx-rx,cy-ry,cx+rx,cy+ry,fill=fill,outline=outline,tags=tags)
    def _poly(self,pts,fill,outline='',tags='pet'):
        flat=[v for p in pts for v in p]; return self.canvas.create_polygon(*flat,fill=fill,outline=outline,tags=tags)
    def _line(self,x1,y1,x2,y2,fill,width=1,tags='pet'):
        return self.canvas.create_line(x1,y1,x2,y2,fill=fill,width=width,tags=tags)
    def _arc(self,cx,cy,rx,ry,start,extent,outline,width=1,tags='pet'):
        return self.canvas.create_arc(cx-rx,cy-ry,cx+rx,cy+ry,start=start,extent=extent,
            style='arc',outline=outline,width=width,tags=tags)

    # ── Main render ──
    def draw_pet(self, cx, base_y):
        s=self.state
        if not self.photo:
            # Fallback: draw a simple figure if no image
            self._circle(cx, base_y-60, 28, '#FF88B8', '#CC6699')
            self.canvas.create_text(cx, base_y-60, text='?', fill='white', font=('Arial',18), tags='pet')
            return

        # Idle breathing / walk bob
        bounce=0
        if s=='idle':
            bounce=math.sin(self.anim_frame*0.025)*2
        elif s=='walking':
            bounce=abs(math.sin(self.anim_frame*0.12*2))*5
        elif s=='sitting':
            bounce=-3+math.sin(self.anim_frame*0.015)*1
        elif s=='sleeping':
            bounce=-5+math.sin(self.anim_frame*0.01)*0.8
        elif s=='falling':
            bounce=-2
        by=base_y+bounce

        # Shadow
        if s not in ('falling','dragged'):
            shad_opacity='#CCC0C0'
            self._oval(cx, base_y+2, 18, 5, shad_opacity, '', 'pet')

        # Draw the character image centered horizontally, bottom-aligned at `by`
        img_x = cx - self.img_w//2
        img_y = by - self.img_h
        self.canvas.create_image(img_x, img_y, image=self.photo, anchor='nw', tags='pet')

        # Energy particles always floating
        if s!='sleeping' or random.random()<0.3:
            for _ in range(3):
                epx=cx+random.randint(-35,35); epy=by-self.img_h+random.randint(-20,self.img_h)
                self._circle(epx,epy,random.randint(1,2),'#66BBFF','','pet')

        # Glitch overlay
        if s=='glitch' and self.glitch_timer>0:
            for _ in range(3):
                gy=by-self.img_h//2+random.randint(-40,40)
                gw=random.randint(15,40)
                gx=cx+random.randint(-30,30)
                self._poly([(gx-gw//2,gy-1),(gx+gw//2,gy-1),
                            (gx+gw//2,gy+random.randint(2,5)),(gx-gw//2,gy+random.randint(2,5))],
                           random.choice(['#FF00FF','#00FFFF','#FFFFFF']),'',tags='pet')

    def draw_particles(self):
        for p in self.particles:
            if not p.alive: continue
            a=p.alpha
            c=p.color
            if p.kind=='star':
                pts=[]
                for i in range(10):
                    r=p.size if i%2==0 else p.size*0.4
                    ang=math.pi/2-(i*math.pi/5)
                    pts.append((p.x+math.cos(ang)*r,p.y-math.sin(ang)*r))
                flat=[v for pt in pts for v in pt]
                self.canvas.create_polygon(*flat,fill=c,outline='',tags='particle')
            elif p.kind=='spark':
                self.canvas.create_oval(p.x-p.size/2,p.y-p.size/2,
                    p.x+p.size/2,p.y+p.size/2,fill=c,outline='',tags='particle')
            elif p.kind=='zzz':
                sz=int(p.size*1.5)
                self.canvas.create_text(p.x,p.y,text='Z',fill=c,
                    font=(FONT_UI,sz),tags='particle')
            else:
                self.canvas.create_oval(p.x-p.size,p.y-p.size,
                    p.x+p.size,p.y+p.size,fill=c,outline='',tags='particle')

    # ── Behavior AI ──
    def _update_behavior(self,dt):
        if self.state=='dragged': return
        if self.state=='glitch':
            self.glitch_timer-=dt
            if self.glitch_timer<=0:
                self.state='idle'; self.state_timer=random.randint(IDLE_MIN,IDLE_MAX)
            return
        if self.state not in ('falling','sleeping') and random.random()<GLITCH_CHANCE:
            self.state='glitch'; self.glitch_timer=random.randint(200,600)
            self._spawn_sparkles(5); return
        on_ground=self.pet_y>=self.ground_y
        if not on_ground and self.state!='falling': self.state='falling'; self.state_timer=0
        if self.state=='falling':
            self.pet_vy+=GRAVITY*dt*0.06; self.pet_y+=self.pet_vy*dt*0.06
            if self.pet_y>=self.ground_y:
                self.pet_y=self.ground_y; self.pet_vy=0
                self.state='idle'; self.state_timer=random.randint(IDLE_MIN,IDLE_MAX)
                self._spawn_sparkles(3)
            return
        if self.follow_mouse:
            mx=self.root.winfo_pointerx(); my=self.root.winfo_pointery()
            d=math.hypot(mx-self.pet_x,my-self.pet_y)
            if d<200:
                self.target_x=mx+(self.pet_x-mx)*0.5
                self.target_y=min(my,self.ground_y)
                if self.state=='idle' and d>40: self.state='walking'; self.state_timer=1000
        if self.state=='idle' and self.state_timer<=0:
            r=random.random()
            if r<0.55:
                self.state='walking'
                m=100; self.target_x=random.randint(m,self.screen_w-m)
                self.target_y=self.ground_y
                self.state_timer=random.randint(WALK_MIN,WALK_MAX)
            elif r<0.85:
                self.state='sitting'; self.state_timer=random.randint(SIT_MIN,SIT_MAX)
            elif r<0.95:
                self.state='sleeping'; self.state_timer=random.randint(8000,15000)
                self.zzz_timer=0
            else:
                self.state='idle'; self.state_timer=random.randint(IDLE_MIN,IDLE_MAX)
        if self.state=='walking':
            dx=self.target_x-self.pet_x; dy=self.target_y-self.pet_y
            d=math.hypot(dx,dy)
            if d<5 or self.state_timer<=0:
                self.state='idle'; self.state_timer=random.randint(IDLE_MIN,IDLE_MAX)
            else:
                speed=WALK_SPEED*dt*0.06
                self.pet_x+=(dx/d)*speed
                if dy!=0: self.pet_y+=(dy/d)*speed*0.5
                if dx!=0: self.facing=1 if dx>0 else -1
        if self.state=='sitting':
            if self.state_timer<=0: self.state='idle'; self.state_timer=random.randint(IDLE_MIN,IDLE_MAX)
        if self.state=='sleeping':
            if self.state_timer<=0: self.state='idle'; self.state_timer=random.randint(IDLE_MIN,IDLE_MAX)
            self.zzz_timer=getattr(self,'zzz_timer',0)+dt
            if self.zzz_timer>1500: self.zzz_timer=0; self._spawn_zzz()
        hw=CANVAS_W//2
        self.pet_x=max(hw+10,min(self.screen_w-hw-10,self.pet_x))
        self.pet_y=max(CANVAS_H//4,min(self.ground_y,self.pet_y))

    def _update_window_pos(self):
        wx=int(self.pet_x-PET_CX); wy=int(self.pet_y-PET_BASE_Y)
        wx=max(-CANVAS_W+40,min(self.screen_w-40,wx))
        wy=max(-CANVAS_H+40,min(self.screen_h-40,wy))
        try: self.root.geometry(f'+{wx}+{wy}')
        except: pass

    # ── Main loop ──
    def _loop(self):
        now=time.perf_counter(); dt=(now-self.last_time)*1000; self.last_time=now
        if dt>100: dt=100
        if dt<=0: dt=16
        self.anim_frame+=1; self.heart_phase+=dt*0.004

        # Blink timing
        self.blink_timer-=dt
        if self.blink_timer<=0 and not self.blinking:
            self.blinking=True; self.blink_end=time.perf_counter()*1000+120
            self.blink_timer=random.randint(3000,8000)
        if self.blinking and time.perf_counter()*1000>self.blink_end:
            self.blinking=False

        self._update_behavior(dt)

        # Smooth draw position
        self.draw_x+=(self.pet_x-self.draw_x)*0.35
        self.draw_y+=(self.pet_y-self.draw_y)*0.35

        # Particles
        for i in range(len(self.particles)-1,-1,-1):
            self.particles[i].update(dt)
            if not self.particles[i].alive: del self.particles[i]

        if self.speech_timer>0: self.speech_timer-=dt

        # Idle chatter / mood
        self.chatter_timer-=dt
        if self.chatter_timer<=0:
            self.chatter_timer=random.randint(10000,28000)
            if self.dialogue_mode and self.state=='idle':
                chats={'happy':['Good day!','La la~','Nice view!','I like it here'],
                       'excited':["Let's play!",'Wheee!','So fun!'],
                       'sleepy':['So tired...','*yawn*','Quiet time...'],
                       'grumpy':["Don't bother me",'Hmph!','...']}
                self._say(random.choice(chats.get(self.mood,['Hi!'])))
            # Auto mood shift
            self.mood_timer-=10000
            if self.mood_timer<=0:
                self.mood=random.choice(['happy','happy','happy','excited','sleepy','grumpy'])
                self.mood_timer=random.randint(15000,35000)

        self._update_window_pos()
        self.canvas.delete('pet','particle','speech')

        self.draw_particles()
        self.draw_pet(PET_CX, PET_BASE_Y)

        # Speech bubble
        if self.speech_timer>0 and self.speech_text:
            self.canvas.create_text(PET_CX, PET_BASE_Y-self.img_h-30,
                text=self.speech_text, font=(FONT_EMOJI,20),
                fill='#FF4081', tags='speech')

        self.root.after(16, self._loop)

    def run(self): self.root.mainloop()

# ═══════════════════════════════════════════════════
if __name__=='__main__':
    if not HAS_PIL:
        cmd = 'pip install Pillow'
        if IS_MAC:
            cmd = 'pip3 install Pillow'
        elif IS_LINUX:
            cmd = 'pip3 install Pillow'
        print(f'[ERR] Pillow is required. Run: {cmd}')
        sys.exit(1)
    print('Starting Desktop Pet (cross-platform)...')
    print('  Right-click for menu  |  F=follow  W=walk  S=sit  G=glitch  R=reset  Esc=quit')
    if not IS_WIN:
        print('  Note: macOS/Linux have limited window transparency vs Windows.')
    HumanPet().run()
