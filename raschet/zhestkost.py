#!/usr/bin/env python3
"""Жёсткость, люфты и колебания ETZ_Robot: пространственная рама (балки
Эйлера-Бернулли, 6 степеней свободы в узле) + податливость опор.

Считает два варианта: «было» (один 608 в плече, один 623 в локте, мачта на
пластиковом хвостовике) и «стало» (2x608 в плече, 2x608 в локте, мачта Ø16
стянута сквозной шпилькой M8). Единицы — СИ. Запуск: python3 zhestkost.py

Допущения (их и надо уточнять по живому роботу):
  * осевой люфт подшипников 608 — 0.10 мм, 623 — 0.07 мм (обычный ряд CN,
    дешёвые); с поджатой парой люфт считаем 0.01 мм;
  * демпфирование 2 % от критического;
  * печать PETG: E = 1.8 ГПа; Al 70; сталь 206; фанера 8.
"""
import numpy as np
from math import pi, atan2, degrees, hypot
import json, sys
G0 = 9.81

def tube(D, d): 
    I = pi/64*(D**4-d**4); return pi/4*(D*D-d*d), I, 2*I
def beamK(E, Gm, A, I, J, L):
    k = np.zeros((12,12)); a=E*A/L; t=Gm*J/L
    for i,j,v in ((0,6,a),(3,9,t)):
        k[i,i]+=v;k[j,j]+=v;k[i,j]-=v;k[j,i]-=v
    b=E*I/L**3
    for (u,th,s) in ((1,5,1),(2,4,-1)):
        idx=[u,th,u+6,th+6]
        m=b*np.array([[12,6*L*s,-12,6*L*s],[6*L*s,4*L*L,-6*L*s,2*L*L],[-12,-6*L*s,12,-6*L*s],[6*L*s,2*L*L,-6*L*s,4*L*L]])
        k[np.ix_(idx,idx)]+=m
    return k
class Frame:
    def __init__(s): s.n=[];s.K=[];s.m={};s.names={}
    def node(s,name,p): s.names[name]=len(s.n); s.n.append(np.array(p,float)); return name
    def beam(s,a,b,E,sec,rho=0,nu=.33):
        i,j=s.names[a],s.names[b]; d=s.n[j]-s.n[i]; L=np.linalg.norm(d); x=d/L
        up=np.array([0,0,1.]) if abs(x[2])<.9 else np.array([1.,0,0])
        y=np.cross(up,x); y/=np.linalg.norm(y); z=np.cross(x,y); R=np.array([x,y,z]); T=np.kron(np.eye(4),R)
        A,I,J=sec; s.K.append((i,j,T.T@beamK(E,E/2/(1+nu),A,I,J,L)@T))
        for q in(a,b): s.mass(q,rho*A*L/2)
    def rigid(s,a,b): s.beam(a,b,206e9,tube(.03,0))
    def spring(s,a,b,kt,kr):
        """a-b совпадают в точке; kt=(x,y,z) Н/м, kr=(x,y,z) Н·м/рад"""
        i,j=s.names[a],s.names[b]; D=np.diag(list(kt)+list(kr)); s.K.append((i,j,np.block([[D,-D],[-D,D]])))
    def ground(s,a,kt,kr): s.K.append((s.names[a],None,np.diag(list(kt)+list(kr))))
    def mass(s,a,m,I=1e-6): 
        o=s.m.get(a,(0,0)); s.m[a]=(o[0]+m,o[1]+I)
    def build(s):
        N=6*len(s.n);K=np.zeros((N,N))
        for i,j,k in s.K:
            ix=list(range(6*i,6*i+6))+([] if j is None else list(range(6*j,6*j+6))); K[np.ix_(ix,ix)]+=k
        M=np.full(N,1e-7)
        for a,(m,I) in s.m.items(): i=6*s.names[a]; M[i:i+3]+=m; M[i+3:i+6]+=I
        return K,M
    def solve(s,F):
        K,M=s.build(); f=np.zeros(len(M))
        for a,v in F.items(): f[6*s.names[a]:6*s.names[a]+6]+=v
        u=np.linalg.solve(K,f); return {n:u[6*i:6*i+6] for n,i in s.names.items()}
    def grav(s): return {a:np.array([0,0,-G0*m,0,0,0]) for a,(m,I) in s.m.items()}
    def modes(s,k=8):
        K,M=s.build(); q=1/np.sqrt(M); w,v=np.linalg.eigh(K*q[:,None]*q[None,:]); 
        return np.sqrt(np.maximum(w[:k],0))/2/pi, (v*q[:,None])[:,:k], M

AL,ST,PET=(70e9,2700),(206e9,7850),(1.8e9,1270)
mm=1e-3
def robot(new, q2=90.):
    f=Frame(); big=1e9
    # фанера 6 мм на столе + 4 винта: круглая подошва на пластине
    a=(23 if new else 18)*mm; Dp=8e9*(6*mm)**3/12/(1-.09)
    krb=4*pi*Dp/(np.log(110*mm/a)-.5); f.node("base",(0,0,0)); f.ground("base",(5e6,5e6,5e6),(krb,krb,krb*2))
    col=30*mm if new else 24*mm
    f.node("col",(0,0,14.5*mm)); f.beam("base","col",PET[0],tube(col,8.4*mm),PET[1])
    # вал: гладкий M8 + печатные втулки / шпилька M8 + дюралевые втулки 12x2
    def shaft(sleeve):
        A,I,J=tube((6.83 if new else 8)*mm,0); a2,i2,j2=tube(12*mm,8.1*mm)
        r=(AL if sleeve and new else PET)[0]/ST[0]; return A+r*a2,I+r*i2,J+r*j2
    zs=[20.5,47.5,67]          # центры 608: плечо (BRG_1, BRG_3) и рычаг (BRG_2), над фанерой
    if not new: zs=[20.5,20.6,52]
    prev="col"
    for i,z in enumerate(zs): f.node("s%d"%i,(0,0,z*mm)); f.beam(prev,"s%d"%i,ST[0],shaft(1),ST[1]); prev="s%d"%i
    ztop=100 if new else 68      # верх соединительной гайки M8x24
    f.node("nut",(0,0,ztop*mm)); f.beam(prev,"nut",ST[0],shaft(1),ST[1])
    # --- плечо
    zt=36*mm
    f.node("hub",(0,0,zt)); f.mass("hub",.055,2e-5)
    kbelt=24000*2/.0777*(25.46*mm)**2                      # ремень GT2x6, Н·м/рад на валу
    kax,krad=4e6,2e7
    if new:
        for i in(0,1):
            f.node("o%d"%i,(0,0,zs[i]*mm)); f.spring("s%d"%i,"o%d"%i,(krad,krad,kax),(30,30,1e-6)); f.beam("o%d"%i,"hub",PET[0],tube(27*mm,22*mm))
    else:
        f.node("o0",(0,0,zs[0]*mm)); f.spring("s0","o0",(krad,krad,kax),(kax*(7.5*mm)**2/2*.5,)*2+(1e-6,)); f.beam("o0","hub",PET[0],tube(40*mm,22*mm))
    f.ground("hub",(0,0,0),(0,0,kbelt))
    sec=tube(10*mm,8*mm)
    x1,xe=15*mm,150*mm; P=175.5*mm
    f.node("t0",(30*mm,0,zt)); f.beam("hub","t0",PET[0],(3e-4,1.6e-8,3e-8),PET[1])
    f.node("t1",(xe-13*mm,0,zt)); f.beam("t0","t1",AL[0],sec,AL[1])
    f.node("el1",(P,0,zt)); f.beam("t1","el1",PET[0],(3.3e-4,1.2e-8,2e-8),PET[1]); f.mass("el1",(.022+.028) if new else .022)
    z2=(69 if new else 53)*mm
    f.node("el2",(P,0,z2)); f.node("el1b",(P,0,zt))
    kr_el=2*kax*(7.5*mm)**2/2+ kax*2*(5.25*mm)**2 if new else 1.2e6*(3.4*mm)**2/2
    f.spring("el1","el1b",(krad,krad,kax),(kr_el,kr_el,1e-6)); f.beam("el1b","el2",PET[0] if not new else 12e9,tube(20*mm,8*mm)); f.mass("el2",.032+(.018 if new else .003))
    c,s=np.cos(np.radians(q2)),np.sin(np.radians(q2)); u=np.array([c,s,0])
    E=np.array([P,0,z2])
    f.node("g",E+u*100*mm); f.beam("el2","g",AL[0],sec,AL[1])
    f.node("br",E+u*126*mm); f.beam("g","br",PET[0],(5e-4,2.5e-8,3e-8),PET[1]); f.mass("br",.043+.038+.010)
    f.node("tip",E+u*156*mm+np.array([0,0,-15*mm])); f.beam("br","tip",PET[0],(3e-4,1.5e-8,2e-8),PET[1]); f.mass("tip",.028+.045+.009+.022)
    # тяга + ремень 2: угол предплечья относительно земли
    EA=1.8e9*(8*4+(3*5 if new else 0))*1e-6; krod=EA/.1755*(50*mm*max(.5,s))**2
    f.ground("el2",(0,0,0),(0,0,1/(1/krod+1/kbelt)))
    # --- мачта
    H=(218 if new else 260)*mm; zc=ztop*mm    # мачта: труба L213 + шайбы; шпилька насквозь
    f.node("m0",(0,0,zc+9*mm))
    if new:
        Am,Im,Jm=tube(16*mm,13*mm); a2,i2,j2=tube(6.83*mm,0); n=ST[0]/AL[0]
        ms=(Am+n*a2,Im+n*i2,Jm); f.beam("nut","m0",AL[0],ms,AL[1]); 
    else:
        ms=tube(16*mm,13*mm); f.node("m00",(0,0,zc+9*mm)); f.beam("nut","m00",PET[0],tube(20*mm,8*mm),PET[1])
        f.spring("m00","m0",(1e7,)*3,(180,180,60))        # хвостовик PETG Ø12.7x25 в трубе
    f.node("m1",(0,0,zc+H)); f.beam("m0","m1",AL[0],ms,(AL[1]*ms[0] + (0.29 if new else 0))/ms[0])
    A_=np.array([18*mm,-24*mm,0]); 
    f.node("ax",np.array([0,0,zc+H])+A_); f.beam("m1","ax",PET[0],(6e-4,3e-8,5e-8),PET[1]); f.mass("ax",.050+.009+.045+.012,3e-5)
    d=np.array([np.cos(.31),np.sin(.31),0]); f.node("cam",f.n[f.names["ax"]]+d*150*mm+np.array([0,0,25*mm]))
    f.node("ax2",f.n[f.names["ax"]]+np.array([0,0,25*mm])); f.beam("ax","ax2",PET[0],tube(22*mm,8*mm))
    f.beam("ax2","cam",AL[0],sec,AL[1]); f.mass("cam",.035,1e-5)
    return f
def play(new):
    """Люфт (не упругость): наклон в шарнирах -> перемещение захвата и камеры, мм."""
    L1,L2=175.5,156.
    sh=0.10/15. if not new else 0.02/27.      # 608: осевой люфт/диаметр шариков 15; пара: на базе 27 мм
    el=0.07/6.5 if not new else 0.02/11.5
    zdrop=sh*hypot(L1,L2)+el*L2
    mast=0.30/25. if not new else 0.0         # хвостовик 0.15 на сторону на 25 мм; шпилька — предзатяг
    yaw=(np.radians(1.2)+np.radians(1.5)) if not new else np.radians(.15)   # люфт SG90+зуб, люфт винта M3 в мачте; стало — упор
    return zdrop, mast*285, yaw*155
def dyn(f,Fnode,amp,T,obs,zeta=.02,dt=2e-4,tend=1.5):
    """отклик на торможение руки: импульс силы amp (6) длительностью T в узле; огибающая в obs"""
    fr,V,M=f.modes(24); w=2*pi*fr; i=6*f.names[Fnode]; o=6*f.names[obs]
    g=V[i:i+6].T@np.array(amp); t=np.arange(0,tend,dt); y=np.zeros((3,len(t)))
    for k in range(len(w)):
        wd=w[k]*np.sqrt(1-zeta**2); q=0;v=0;h=np.zeros(len(t))
        # точный шаг для кусочно-постоянной силы
        e=np.exp(-zeta*w[k]*dt);c=np.cos(wd*dt);s=np.sin(wd*dt)
        for n in range(1,len(t)):
            fo=g[k] if t[n]<=T else 0.; qs=fo/w[k]**2; a=q-qs;b=(v+zeta*w[k]*a)/wd
            q=qs+e*(a*c+b*s); v=e*((-zeta*w[k]*a+wd*b)*c-(zeta*w[k]*b+wd*a)*s); h[n]=q
        y+=V[o:o+3,k][:,None]*h
    r=np.sqrt((y**2).sum(0))*1e3; pk=r.max(); last=np.where(r>.05)[0]
    return pk, (t[last[-1]]-T if len(last) else 0)
if __name__=="__main__":
    out={}
    for new in(0,1):
        print("\n=== %s ==="%("СТАЛО" if new else "БЫЛО")); res={}
        for q2 in(60,90,150):
            f=robot(new,q2); u=f.solve(f.grav()); fr,_,_=f.modes(6)
            kz=1/ (f.solve({"tip":np.array([0,0,1.,0,0,0])})["tip"][2])/1000; kh=1/np.linalg.norm(f.solve({"tip":np.array([0,1.,0,0,0,0])})["tip"][:3])/1000
            print("q2=%3d: провис захвата %.2f мм, жёсткость вниз %.2f Н/мм, вбок %.2f Н/мм, частоты %s Гц"%(q2,-u["tip"][2]*1e3,kz,kh," ".join("%.1f"%x for x in fr)))
            res[q2]=dict(sag=-u["tip"][2]*1e3,kz=kz,kh=kh,f=list(fr))
        zd,ms,yw=play(new); print("люфт: захват по высоте %.2f мм; камера — качание мачты %.2f мм, поворот консоли %.2f мм"%(zd,ms,yw))
        f=robot(new,90.)
        # торможение руки: 0.33 кг на 0.25 м, ускорение захвата 3 м/с2, 0.1 с
        F=[0,-.33*3*.7,0,0,0,-.33*3*.7*.24]
        p,tt=dyn(f,"hub",F,.1,"cam"); p2,t2=dyn(f,"tip",[0,-.25*3,0,0,0,0],.1,"tip")
        p3,t3=dyn(f,"cam",[0,.1,0,0,0,0],.02,"cam")
        print("после торможения руки (3 м/с2): камера размах %.3f мм, успокоение до 0.05 мм %.2f с; захват %.2f мм, %.2f с"%(p,tt,p2,t2))
        res.update(play=dict(z=zd,mast=ms,yaw=yw),cam=dict(peak=p,settle=tt),tip=dict(peak=p2,settle=t2)); out["new" if new else "old"]=res
    json.dump(out,open(sys.path[0]+"/zhestkost.json","w"),indent=1,default=float)
