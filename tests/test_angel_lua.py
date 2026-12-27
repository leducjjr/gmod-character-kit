"""Runs an angel's game script in a pretend Garry's Mod. Not proof that it works in the real game.
Needs:  pip install lupa
Run:    python tests/test_angel_lua.py path/to/addon/lua/autorun/xmodels_angelfoyer.lua   (build her as Angelfoyer first)"""
import sys
from pathlib import Path
from lupa.luajit21 import LuaRuntime
src = Path(sys.argv[1]).read_text()
M = r'''
function AddCSLuaFile() end player_manager={AddValidModel=function() end,AddValidHands=function() end} util={PrecacheModel=function() end}
math.Clamp=function(v,a,b) return math.min(math.max(v,a),b) end math.Approach=function(a,b,d) if a<b then return math.min(a+d,b) end return math.max(a-d,b) end
function Vector(x,y,z) return {x=x,y=y,z=z} end function Angle(p,y,r) assert(p==p and y==y and r==r) return {p,y,r} end function IsValid(e) return e~=nil and e.valid~=false end
timers,hooks,props={}, {}, {} timer={Create=function(n,d,r,f) timers[n]=f end} hook={Add=function(e,n,f) hooks[e]=f end} properties={Add=function(n,t) props[n]=t end,CanBeTargeted=function() return true end}
cmds={} concommand={Add=function(n,f) cmds[n]=f end} gamemode={Call=function() return true end} net={ReadEntity=function() return target end} function FrameTime() return 1/60 end function SafeRemoveEntityDelayed() end COLLISION_GROUP_DEBRIS_TRIGGER=1
P={} P.__index=P function P:GetModel() return self.model end function P:Alive() return not self.dead end function P:LookupBone(n) return n end function P:ManipulateBoneAngles(b,a) self.bones[b]=a end
function P:GetClass() return self.class end function P:SetHull(a,b) self.hull=b end function P:SetHullDuck() end function P:ResetHull() self.hull=Vector(16,16,72) end function P:GetHull() return nil,self.hull end
function P:SetViewOffset(v) self.view=v end function P:GetViewOffset() return self.view end function P:SetViewOffsetDucked() end function P:SetStepSize() end function P:SetModelScale(s) self.scale=s end function P:GetModelScale() return self.scale end
function P:SetWalkSpeed() end function P:SetRunSpeed() end function P:SetJumpPower() end function P:IsOnGround() return self.ground end function P:GetBoneCount() return 75 end
function P:GetRagdollEntity() return nil end function P:GetPos() return setmetatable({x=0,y=0,z=0},{__add=function(a) return a end}) end function P:EyeAngles() return {y=0} end
function P:SetModel(m) self.model=m end function P:SetPos() end function P:SetAngles() end function P:Spawn() end function P:SetCollisionGroup() end function P:GetPhysicsObjectCount() return 0 end
function P:FindBodygroupByName(n) return self.nohood and -1 or 3 end function P:GetBodygroup(i) return self.bg or 0 end function P:SetBodygroup(i,v) assert(i==3) self.bg=v end function P:ChatPrint(t) self.said=t end
function New(m,c) return setmetatable({model=m,class=c,bones={},ground=true,scale=1,hull=Vector(16,16,72),view=Vector(0,0,64)},P) end
ents={Create=function() made=New("x","prop_ragdoll") return made end} me=New("models/xmodels/angelfoyer.mdl","player") player={GetAll=function() return {me} end}
'''
for side in ("true", "false"):
    r = LuaRuntime(); r.execute(M); r.execute(f"SERVER={side}"); r.execute(src); r.execute(r'''
for _,f in pairs(timers) do f() end assert(me.hull.z==144 and me.view.z==128) if SERVER then assert(me.scale==2) end
if SERVER then
  local d=New("models/xmodels/angelfoyer_big.mdl","prop_ragdoll") hooks.PlayerSpawnedRagdoll(me,"models/xmodels/angelfoyer_big.mdl",d) local n=0 for _ in pairs(d.bones) do n=n+1 end assert(n==20,"ragdoll wings "..n)
  local shut=d.bones["Angel.L_Arm1"][2] target=d for k,p in pairs(props) do if k:find("_open") then p:Receive(0,me) end end assert(math.abs(d.bones["Angel.L_Arm1"][2])<.2 and math.abs(shut)>5,"open and fold differ")
  cmds.xmodels_hood(me) assert(me.bg==1,"down") target=d props["xmodels_angelfoyer_hood"]:Receive(0,me) assert(d.bg==1,"ragdoll down") props["xmodels_angelfoyer_hood"]:Receive(0,me) assert(d.bg==0,"ragdoll up")
  local x=New("models/other.mdl","prop_ragdoll") target=x props["xmodels_angelfoyer_hood"]:Receive(0,me) assert(x.bg==nil,"other ragdolls untouched") local y=New("m","player") y.nohood=true cmds.xmodels_hood(y) assert(y.said) cmds.xmodels_hood(nil)
  hooks.PlayerDeath(me) assert(made.bg==1,"body keeps the hood") assert(made.model:find("_big"))
else
  local T=hooks.Think for i=1,120 do T() end local down=me.bones["Angel.L_Arm3"][2] me.ground=false local a,b=1e9,-1e9 local prev,jump=nil,0
  for i=1,400 do T() local v=me.bones["Angel.L_Arm1"][2] if prev then jump=math.max(jump,math.abs(v-prev)) end prev=v if i>120 then a=math.min(a,v) b=math.max(b,v) end end
  print(string.format("folded hand turn %.0f deg, beat swings %.0f deg at the shoulder, biggest step in one frame %.1f deg",down,b-a,jump)) assert(b-a>30 and jump<8)
  me.dead=true timers["xmodels_angelfoyer_size"]() T() assert(me.bones[0] and me.XWingsPosed==nil and me.hull.z==72)
end''')
print("game script checks passed")
