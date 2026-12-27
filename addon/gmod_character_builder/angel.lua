-- @TITLE@: player model at double size, with wings that fold on the ground and open in the air
AddCSLuaFile()

local MODEL, BIG, SCALE = "@MODEL@", "@BIG@", 2

player_manager.AddValidModel( "@NAME@", MODEL, "@TITLE@", "@AUTHOR@" )
player_manager.AddValidHands( "@NAME@", "models/weapons/c_arms_citizen.mdl", 0, "0000000" )
util.PrecacheModel( MODEL )
util.PrecacheModel( BIG )

-- How each wing bone turns, measured from the animation in Blender.
-- FOLD goes from open to folded. BEAT is one wing beat, starting and ending at the same place.
local FOLD = @FOLD@
local BEAT = @BEAT@

local function Mix( rows, at, loop )
    local n = #rows
    local i = math.floor( at )
    local t = at - i
    local a, b
    if loop then
        a, b = rows[ i % n + 1 ], rows[ ( i + 1 ) % n + 1 ]
    else
        a, b = rows[ math.Clamp( i + 1, 1, n ) ], rows[ math.Clamp( i + 2, 1, n ) ]
    end
    return a[1] + ( b[1] - a[1] ) * t, a[2] + ( b[2] - a[2] ) * t, a[3] + ( b[3] - a[3] ) * t
end

-- open: 0 folded, 1 open. beat: 0 still, 1 full strength. phase: 0 to 1, where in the beat
local function PoseWings( ent, open, beat, phase )
    for name, rows in pairs( FOLD ) do
        local bone = ent:LookupBone( name )
        if bone then
            local p, y, r = Mix( rows, ( 1 - open ) * ( #rows - 1 ) )
            if beat > 0 then
                local bp, by, br = Mix( BEAT[ name ], phase * #BEAT[ name ], true )
                p, y, r = p + bp * beat, y + by * beat, r + br * beat
            end
            ent:ManipulateBoneAngles( bone, Angle( p, y, r ) )
        end
    end
end

local function IsAngel( ply )
    return string.lower( ply:GetModel() or "" ) == MODEL
end

-- The dragons use the same field, so that big characters hand a player over to each other properly
local function Resize( ply, on )
    ply.XDragonModel = on and MODEL or nil
    if on then
        ply:SetHull( Vector( -24, -24, 0 ), Vector( 24, 24, 72 * SCALE ) )
        ply:SetHullDuck( Vector( -24, -24, 0 ), Vector( 24, 24, 36 * SCALE ) )
        ply:SetViewOffset( Vector( 0, 0, 64 * SCALE ) )
        ply:SetViewOffsetDucked( Vector( 0, 0, 28 * SCALE ) )
        ply:SetStepSize( 18 * SCALE )
    else
        ply:ResetHull()
        ply:SetViewOffset( Vector( 0, 0, 64 ) )
        ply:SetViewOffsetDucked( Vector( 0, 0, 28 ) )
        ply:SetStepSize( 18 )
    end
    if SERVER then
        ply:SetModelScale( on and SCALE or 1, 0 )
        ply:SetWalkSpeed( on and 320 or 200 )
        ply:SetRunSpeed( on and 640 or 400 )
        ply:SetJumpPower( on and 320 or 200 )
    end
end

timer.Create( "@NAME@_size", 0.25, 0, function()
    for _, ply in ipairs( player.GetAll() ) do
        local on = IsAngel( ply ) and ply:Alive()
        local mine = ply.XDragonModel == MODEL
        if on then
            local _, top = ply:GetHull()
            if not mine or top.z ~= 72 * SCALE or ply:GetViewOffset().z ~= 64 * SCALE
                or ( SERVER and ply:GetModelScale() ~= SCALE ) then Resize( ply, true ) end
        elseif mine then
            Resize( ply, false )
        end
    end
end )

-- The hood is a body group: 0 is up, 1 is down
local function HoodOf( ent )
    local id = ent:FindBodygroupByName( "hood" )
    if id and id >= 0 then return id end
end

if SERVER then
    -- Works for every character with a hood, so it does no harm that each angel adds the same command
    concommand.Add( "xmodels_hood", function( ply )
        if not IsValid( ply ) then return end
        local id = HoodOf( ply )
        if not id then ply:ChatPrint( "This character has no hood to put up or down." ) return end
        ply:SetBodygroup( id, ply:GetBodygroup( id ) == 0 and 1 or 0 )
    end )
end

-- Ragdolls: hold C and right-click her to fold or open the wings, or to change the hood
if properties then
    properties.Add( "@NAME@_hood", {
        MenuLabel = "Hood up / down", Order = 1511, MenuIcon = "icon16/user.png",
        Filter = function( self, ent, ply )
            if not IsValid( ent ) or ent:GetClass() ~= "prop_ragdoll" then return false end
            local m = string.lower( ent:GetModel() or "" )
            return ( m == BIG or m == MODEL ) and HoodOf( ent ) ~= nil and gamemode.Call( "CanProperty", ply, "@NAME@_hood", ent ) ~= false
        end,
        Action = function( self, ent )
            self:MsgStart()
                net.WriteEntity( ent )
            self:MsgEnd()
        end,
        Receive = function( self, length, ply )
            local ent = net.ReadEntity()
            if not properties.CanBeTargeted( ent, ply ) or not self:Filter( ent, ply ) then return end
            local id = HoodOf( ent )
            ent:SetBodygroup( id, ent:GetBodygroup( id ) == 0 and 1 or 0 )
        end
    } )
    local function Option( name, label, icon, open )
        properties.Add( "@NAME@_" .. name, {
            MenuLabel = label, Order = 1510, MenuIcon = icon,
            Filter = function( self, ent, ply )
                if not IsValid( ent ) or ent:GetClass() ~= "prop_ragdoll" then return false end
                local m = string.lower( ent:GetModel() or "" )
                return ( m == BIG or m == MODEL ) and gamemode.Call( "CanProperty", ply, "@NAME@_" .. name, ent ) ~= false
            end,
            Action = function( self, ent )
                self:MsgStart()
                    net.WriteEntity( ent )
                self:MsgEnd()
            end,
            Receive = function( self, length, ply )
                local ent = net.ReadEntity()
                if not properties.CanBeTargeted( ent, ply ) or not self:Filter( ent, ply ) then return end
                PoseWings( ent, open, 0, 0 )
            end
        } )
    end
    Option( "open", "Open wings", "icon16/star.png", 1 )
    Option( "half", "Half-open wings", "icon16/star.png", 0.5 )
    Option( "fold", "Fold wings", "icon16/cross.png", 0 )
end

if SERVER then
    hook.Add( "PlayerSpawnedRagdoll", "@NAME@_wings", function( _, model, ent )
        model = string.lower( model or "" )
        if model == BIG or model == MODEL then PoseWings( ent, 0, 0, 0 ) end
    end )

    -- When she dies, leave a full-size body behind instead of a small one
    hook.Add( "PlayerDeath", "@NAME@_body", function( ply )
        if not IsAngel( ply ) then return end
        local small = ply:GetRagdollEntity()
        if IsValid( small ) then small:Remove() end
        local body = ents.Create( "prop_ragdoll" )
        if not IsValid( body ) then return end
        body:SetModel( BIG )
        body:SetPos( ply:GetPos() + Vector( 0, 0, 4 ) )
        body:SetAngles( Angle( 0, ply:EyeAngles().y + 90, 0 ) )
        body:Spawn()
        PoseWings( body, 0.4, 0, 0 )
        local hood, mine = HoodOf( body ), HoodOf( ply )
        if hood and mine then body:SetBodygroup( hood, ply:GetBodygroup( mine ) ) end
        body:SetCollisionGroup( COLLISION_GROUP_DEBRIS_TRIGGER )
        for i = 0, body:GetPhysicsObjectCount() - 1 do
            local phys = body:GetPhysicsObjectNum( i )
            if IsValid( phys ) then phys:SetVelocity( ply:GetVelocity() ) end
        end
        SafeRemoveEntityDelayed( body, 20 )
    end )
    return
end

-- Folded on the ground, open and beating in the air
hook.Add( "Think", "@NAME@_wings", function()
    for _, ply in ipairs( player.GetAll() ) do
        if ply.XDragonModel == MODEL then
            local want = ply:IsOnGround() and 0 or 1
            ply.XWingsOpen = math.Approach( ply.XWingsOpen or 0, want, FrameTime() * ( want == 1 and 2.2 or 1.3 ) )
            local open = ply.XWingsOpen
            local ease = open * open * ( 3 - 2 * open )
            local beat = math.Clamp( ( open - 0.75 ) / 0.25, 0, 1 )
            ply.XWingsPhase = ( ( ply.XWingsPhase or 0 ) + FrameTime() * ( beat > 0 and 0.85 or 0 ) ) % 1
            PoseWings( ply, ease, beat, ply.XWingsPhase )
            ply.XWingsPosed = true
        elseif ply.XWingsPosed then
            -- She changed model or died: straighten every bone we moved
            for i = 0, ( ply:GetBoneCount() or 0 ) - 1 do ply:ManipulateBoneAngles( i, Angle( 0, 0, 0 ) ) end
            ply.XWingsPosed, ply.XWingsOpen = nil, nil
        end
    end
end )
