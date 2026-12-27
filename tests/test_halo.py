"""Runs the halo's Lua in a pretend Garry's Mod (LuaJIT). Not proof that it works in the real game.
Needs:  pip install lupa
Run:    python tests/test_halo.py addon/gmod_character_builder/items/xmodels_halo"""
import sys, math
from pathlib import Path
from lupa.luajit21 import LuaRuntime
A = Path(sys.argv[1])
MOCK = r'''
local V = {} V.__index = V
function Vector(x,y,z) return setmetatable({x=x,y=y,z=z},V) end
V.__add=function(a,b) return Vector(a.x+b.x,a.y+b.y,a.z+b.z) end
V.__sub=function(a,b) return Vector(a.x-b.x,a.y-b.y,a.z-b.z) end
V.__mul=function(a,k) return Vector(a.x*k,a.y*k,a.z*k) end
function V:Distance(b) return math.sqrt((self.x-b.x)^2+(self.y-b.y)^2+(self.z-b.z)^2) end
now=10 function CurTime() return now end
function AddCSLuaFile() end
math.Clamp=function(v,a,b) return math.min(math.max(v,a),b) end
function Color(r,g,b,a) return {r=r,g=g,b=b,a=a} end
function IsValid(e) return e~=nil and e.valid~=false end
RENDERGROUP_TRANSLUCENT,SOLID_VPHYSICS,MOVETYPE_VPHYSICS,SIMPLE_USE=1,2,3,4
hooks,cmds,timers,props,mods,nets,beams,cvs,ran={}, {}, {}, {}, {}, {}, {}, {}, {}
hook={Add=function(n,id,f) hooks[n]=f end}
concommand={Add=function(n,f) cmds[n]=f end}
timer={Create=function(n,d,r,f) timers[n]=f end}
resource={AddFile=function() end,AddSingleFile=function() end}
duplicator={StoreEntityModifier=function(e,t,d) e.mod=d end,ClearEntityModifier=function(e) e.mod=nil end,RegisterEntityModifier=function(t,f) mods[t]=f end}
gamemode={Call=function() return allow~=false end}
properties={Add=function(n,t) props[n]=t end,CanBeTargeted=function() return true end}
net={ReadEntity=function() return target end,WriteEntity=function() end}
CreateClientConVar=function(n,d) assert(type(d)=="string") cvs[n]=d end
cvars={AddChangeCallback=function(n,f) cvs["cb_"..n]=f end}
RunConsoleCommand=function(n) ran[#ran+1]=n end
Material=function(n) return n end
render={SetMaterial=function(m) mat=m end,StartBeam=function(n) cur={mat=mat,n=n} end,AddBeam=function(p,w,t,c) cur[#cur+1]={p=p,w=w,c=c} end,EndBeam=function() end,DrawSprite=function(p,w,hh,c) local l=beams[#beams] if not l or #l==160 then l={} beams[#beams+1]=l end l[#l+1]={p=p,w=w,c=c} end}
lights={} function DynamicLight(i) lights[i]={} return lights[i] end
spawnmenu={AddToolMenuOption=function(a,b,c,d,e,f,fn) panel=fn end}
vgui={Create=function() return setmetatable({},{__index=function() return function() end end}) end}
function V:Length() return math.sqrt(self.x^2+self.y^2+self.z^2) end function V:Dot(b) return self.x*b.x+self.y*b.y+self.z*b.z end
IN_USE,MASK_SOLID_BRUSHONLY=32,1 items={} wall=false util={TraceLine=function() return {Hit=wall} end} hook.Run=function() return usehook end
input={LookupBinding=function() return "e" end} hud={} draw={SimpleTextOutlined=function(t) hud[#hud+1]=t end} function ScrW() return 1920 end function ScrH() return 1080 end
local E={} E.__index=E function E:EyePos() return self.eye end function E:GetAimVector() return self.aim end function E:InVehicle() return false end function E:GetPos() return self.pos end
function Item(x) local i=Ent{kind="item",pos=Vector(x,0,2)} items={i} return i end
function Looker(k) local p=Body("player",k) p.eye=Vector(0,0,64*k) function p:lookat(i) local d=i.pos+Vector(0,0,2)-self.eye self.aim=d*(1/d:Length()) end p.GetModelScale=function() return k end return p end
function E:IsPlayer() return self.kind=="player" end function E:IsNPC() return self.kind=="npc" end
function E:GetClass() return self.class or self.kind end
function E:LookupBone(n) return self.bones and self.bones[n] and n or nil end
function E:LookupAttachment(n) return self.att and 1 or 0 end
function E:GetAttachment(i) return i>0 and self.att or nil end
function E:GetBoneMatrix(n) local b=self.bones[n] return {GetTranslation=function() return b.pos end,GetAngles=function() return {Forward=function() return b.x end,Right=function() return b.y*-1 end,Up=function() return b.z end} end} end
function E:SetNWBool(k,v) self.nw[k]=v end function E:GetNWBool(k,d) local v=self.nw[k] if v==nil then return d end return v end
function E:SetNWFloat(k,v) assert(type(v)=="number") self.nw[k]=v end function E:GetNWFloat(k,d) return self.nw[k] or d end
function E:GetInfoNum(k,d) if self.info and self.info[k]~=nil then return self.info[k] end return d end
function E:ChatPrint(t) self.said=t end function E:EmitSound() end function E:EntIndex() return 1 end
function E:GetModelScale() return 1 end function E:IsDormant() return false end function E:GetNoDraw() return false end
function E:Alive() return self.dead~=true end function E:ShouldDrawLocalPlayer() return third end
function E:Remove() self.valid=false end
function Ent(t) t.nw={} return setmetatable(t,E) end
function Body(kind,k,class,X,Y,Z)
  X,Y,Z=X or Vector(0,0,1),Y or Vector(0,1,0),Z or Vector(-1,0,0)
  local h={pos=Vector(0,0,64*k),x=X,y=Y,z=Z}
  return Ent{kind=kind,class=class,bones={["ValveBiped.Bip01_Head1"]=h,["ValveBiped.Bip01_L_Thigh"]={pos=Vector(4,0,37*k)},["ValveBiped.Bip01_L_Calf"]={pos=Vector(4,0,(37-17.85)*k)}}}
end
function LocalPlayer() return me end
ents={GetAll=function() return all end,FindByClass=function() local o={} for _,i in ipairs(items) do if i.valid~=false then o[#o+1]=i end end return o end}
'''
src = (A/"lua/autorun/xmodels_halo.lua").read_text(); ent = (A/"lua/entities/xmodels_halo.lua").read_text()
L = {}
for side in ("SERVER", "CLIENT"):
    r = LuaRuntime(unpack_returned_tuples=True); r.execute(MOCK); r.execute(f"SERVER={str(side=='SERVER').lower()} CLIENT=not SERVER"); r.execute(src); r.execute("ENT={}"); r.execute(ent); L[side] = r
s, c = L["SERVER"], L["CLIENT"]
s.execute(r'''
me=Body("player",1); local cmd=cmds.xmodels_halo
cmd(me) assert(XHalo.Has(me),"on") cmd(me) assert(XHalo.Has(me),"spam guard") now=11 cmd(me) assert(not XHalo.Has(me),"off")
me.info={xhalo_size=999,xhalo_r=0/0,xhalo_tilt="junk"} now=12 cmd(me)
assert(me.nw.XHalo_size==3 and me.nw.XHalo_r==255 and me.nw.XHalo_tilt==16,"bad input cleaned")
me.info={xhalo_size=2} now=13 cmds.xmodels_halo_update(me) assert(me.nw.XHalo_size==2,"slider update")
cmd(nil)                                                      -- typed in a server console
local odd=Ent{kind="player"} now=14 cmd(odd) assert(not XHalo.Has(odd) and odd.said,"no head bone")
local doll=Body("x",2,"prop_ragdoll") target=doll
assert(props.xmodels_halo_on:Filter(doll,me) and not props.xmodels_halo_off:Filter(doll,me))
props.xmodels_halo_on:Receive(0,me) assert(XHalo.Has(doll) and doll.mod.size==2,"doll on") assert(props.xmodels_halo_off:Filter(doll,me))
props.xmodels_halo_off:Receive(0,me) assert(not XHalo.Has(doll) and doll.mod==nil,"doll off")
allow=false props.xmodels_halo_on:Receive(0,me) assert(not XHalo.Has(doll),"server rules respected") allow=true
target=Body("player",1) props.xmodels_halo_on:Receive(0,me) assert(not XHalo.Has(target),"cannot touch other players")
mods.xmodels_halo(me,doll,{size=1.5}) assert(doll.nw.XHalo_size==1.5,"saved game")
local item=setmetatable({},{__index=function(t,k) return ENT[k] or getmetatable(me).__index[k] end}) local p2=Body("player",1) item:Use(p2) assert(XHalo.Has(p2) and item.valid==false,"pick up") ''')
s.execute(r'''
local press=hooks.KeyPress
for _,k in ipairs{1,2} do now=now+1 local p,i=Looker(k),Item(100*k) p:lookat(i) press(p,1) assert(not XHalo.Has(p),"other keys") press(p,IN_USE) assert(XHalo.Has(p) and i.valid==false,"E from far, size "..k) assert(p.said:find("Halo on")) end
now=now+1 local p,i=Looker(1),Item(100) p:lookat(i) wall=true press(p,IN_USE) assert(not XHalo.Has(p),"through a wall") wall=false
usehook=false press(p,IN_USE) assert(not XHalo.Has(p),"server says no") usehook=nil
p.aim=Vector(-1,0,0) press(p,IN_USE) assert(not XHalo.Has(p),"looking away") p.pos=nil i=Item(600) p:lookat(i) press(p,IN_USE) assert(not XHalo.Has(p),"too far")
now=now+1 i=Item(60) p:lookat(i) setmetatable(i,{__index=function(t,k) return ENT[k] or getmetatable(me).__index[k] end}) i:Use(p) press(p,IN_USE) assert(XHalo.Has(p) and i.valid==false,"both ways at once")
now=now+1 i=Item(60) press(p,IN_USE) assert(i.valid~=false and p.said:find("already"),"already wearing") ''')
c.execute(r'''
me=Looker(1) local i=Item(100) me.aim=Vector(.8,.6,0) hooks.HUDPaint() assert(hud[1]=="Press E to put on the halo") me.aim=Vector(-1,0,0) hooks.HUDPaint() assert(#hud==1) items={}
me=Body("player",1) me.nw.XHalo=true all={me} timers.xmodels_halo_find()
local draw=hooks.PostDrawTranslucentRenderables
third=false draw(false,false) assert(#beams==0,"hidden in first person") third=true draw(false,true) assert(#beams==0,"not in the skybox") draw(false,false) assert(#beams==4 and #beams[4]==160,"drawn")
me.dead=true beams={} draw(false,false) assert(#beams==0,"dead") me.dead=false
local cb=cvs.cb_xhalo_size cb() timers.xmodels_halo_update() assert(ran[1]=="xmodels_halo_update")
hooks.PopulateToolMenu() panel(setmetatable({},{__index=function() return function() end end}))
ENT.DrawTranslucent({GetAngles=function() return {Up=function() return Vector(0,0,1) end,Forward=function() return Vector(1,0,0) end,Right=function() return Vector(0,1,0) end} end,GetPos=function() return Vector(0,0,0) end})
function Ring(e) beams={} XHalo.DrawOn(e) local lo,hi,mx,my=1e9,-1e9,0,0 local f,b for i,q in ipairs(beams[4]) do local p=q.p lo=math.min(lo,p.z) hi=math.max(hi,p.z) mx=math.max(mx,math.abs(p.x)) if not f or p.y<f.y then f=p end if not b or p.y>b.y then b=p end end return lo,hi,mx,f.z-b.z,f.y,b.y end ''')
print("server and client checks passed")
for k in (1, 2):
    lo, hi, mx, d, fy, by = c.eval(f'Ring(Body("player",{k}))'); print(f"size x{k}: ring from {lo:.1f} to {hi:.1f} units high (head bone {64*k}, top of a stock head about {72*k}), {2*mx:.1f} wide, front edge {d:.1f} higher than back")
a = math.radians(40); C, S = math.cos(a), math.sin(a)
r = c.eval(f'Ring(Body("player",1,nil,Vector(0,{-S},{C}),Vector(0,{C},{S}),Vector(-1,0,0)))'); print("head bowed 40 degrees forward: ring middle moves forward to y =", round((r[4]+r[5])/2, 1))
