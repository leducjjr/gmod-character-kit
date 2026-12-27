-- Halo: a glowing ring that hovers over the head and turns with it.
-- Works on any player model, ragdoll or NPC that has a head bone.
--   Put it on:  Q > Entities > xmodels > Halo, then look at it and press E
--   On or off:  console command  xmodels_halo   (or: bind h xmodels_halo)
--   Others:     hold C, right-click a ragdoll or NPC > Put on halo / Take off halo
--   Settings:   Q > Utilities > xmodels > Halo
AddCSLuaFile()

XHalo = XHalo or {}
local TAG = "xmodels_halo"
local HEADS = { "ValveBiped.Bip01_Head1", "Bip01 Head", "bip_head", "head", "Head" }

-- setting = { default, lowest, highest }
XHalo.Settings = {
    size = { 1, 0.4, 3 }, height = { 0, -8, 20 }, tilt = { 16, -60, 60 }, glow = { 1, 0, 2 },
    r = { 255, 0, 255 }, g = { 205, 0, 255 }, b = { 30, 0, 255 }
}

function XHalo.HeadBone( ent )
    for _, name in ipairs( HEADS ) do
        local id = ent:LookupBone( name )
        if id then return id end
    end
end

function XHalo.CanWear( ent )
    if not IsValid( ent ) then return false end
    if not ( ent:IsPlayer() or ent:IsNPC() or ent:GetClass() == "prop_ragdoll" ) then return false end
    return XHalo.HeadBone( ent ) ~= nil or ( ent:LookupAttachment( "eyes" ) or 0 ) > 0
end

function XHalo.Has( ent )
    return ent:GetNWBool( "XHalo", false )
end

-- The halo lying around that this player is looking at. Reaches further than the game's own E key
function XHalo.FindItem( ply )
    local eye, aim, reach = ply:EyePos(), ply:GetAimVector(), 220 * math.max( ply:GetModelScale(), 1 )
    local best, score
    for _, item in ipairs( ents.FindByClass( "xmodels_halo" ) ) do
        local to = item:GetPos() + Vector( 0, 0, 2 ) - eye
        local far = to:Length()
        if far < reach and not item.XTaken then
            local look = far < 1 and 1 or to:Dot( aim ) / far
            -- close by: anywhere in front will do, because the third-person crosshair is not where he looks
            if look > ( far < reach * 0.65 and 0.25 or 0.8 ) and ( not score or look > score ) then
                local tr = util.TraceLine( { start = eye, endpos = eye + to, filter = { ply, item }, mask = MASK_SOLID_BRUSHONLY } )
                if not tr.Hit then best, score = item, look end
            end
        end
    end
    return best
end

if SERVER then
    resource.AddFile( "materials/xmodels_halo/glow.vmt" )
    resource.AddFile( "materials/xmodels_halo/core.vmt" )
    resource.AddSingleFile( "materials/entities/xmodels_halo.png" )

    -- on: true or false. data: a table of settings; anything missing or odd becomes the default
    function XHalo.Set( ent, on, data )
        if not IsValid( ent ) then return end
        ent:SetNWBool( "XHalo", on )
        if not on then
            if not ent:IsPlayer() then duplicator.ClearEntityModifier( ent, TAG ) end
            return
        end
        local keep = {}
        for name, s in pairs( XHalo.Settings ) do
            local v = tonumber( data and data[ name ] ) or s[1]
            if v ~= v then v = s[1] end
            keep[ name ] = math.Clamp( v, s[2], s[3] )
            ent:SetNWFloat( "XHalo_" .. name, keep[ name ] )
        end
        -- so a halo on a ragdoll or NPC survives saving and duplicating
        if not ent:IsPlayer() then duplicator.StoreEntityModifier( ent, TAG, keep ) end
    end

    function XHalo.SettingsOf( ply )
        local data = {}
        for name, s in pairs( XHalo.Settings ) do data[ name ] = ply:GetInfoNum( "xhalo_" .. name, s[1] ) end
        return data
    end

    duplicator.RegisterEntityModifier( TAG, function( _, ent, data )
        if XHalo.CanWear( ent ) then XHalo.Set( ent, true, data ) end
    end )

    local function Ready( ply )
        if not IsValid( ply ) or ( ply.XHaloNext or 0 ) > CurTime() then return false end
        ply.XHaloNext = CurTime() + 0.1
        return true
    end

    function XHalo.PutOn( ply )
        if not XHalo.CanWear( ply ) then
            ply:ChatPrint( "This model has no head bone, so the halo can't be worn." )
            return false
        end
        XHalo.Set( ply, true, XHalo.SettingsOf( ply ) )
        ply:EmitSound( "items/battery_pickup.wav", 60, 130 )
        ply:ChatPrint( "Halo on! You can't see it in first person. Type xmodels_halo in the console to take it off." )
        return true
    end

    function XHalo.PickUp( ply, item )
        if not IsValid( item ) or item.XTaken or not Ready( ply ) then return end
        if XHalo.Has( ply ) then
            ply:ChatPrint( "You already wear a halo. Type xmodels_halo in the console to take it off." )
        elseif XHalo.PutOn( ply ) then
            item.XTaken = true
            item:Remove()
        end
    end

    -- E, from a comfortable distance
    hook.Add( "KeyPress", TAG, function( ply, key )
        if key ~= IN_USE or not ply:Alive() or ply:InVehicle() then return end
        local item = XHalo.FindItem( ply )
        if item and hook.Run( "PlayerUse", ply, item ) ~= false then XHalo.PickUp( ply, item ) end
    end )

    concommand.Add( "xmodels_halo", function( ply )
        if not Ready( ply ) then return end
        if XHalo.Has( ply ) then
            XHalo.Set( ply, false )
            ply:ChatPrint( "Halo off." )
        else
            XHalo.PutOn( ply )
        end
    end )

    -- the sliders changed: refresh a halo that is already on
    concommand.Add( "xmodels_halo_update", function( ply )
        if Ready( ply ) and XHalo.Has( ply ) then XHalo.Set( ply, true, XHalo.SettingsOf( ply ) ) end
    end )
end

-- ------------------------------------------------------------ hold C, right-click
if properties then
    local function Option( name, label, icon, on )
        properties.Add( name, {
            MenuLabel = label, Order = 1500, MenuIcon = icon,
            Filter = function( self, ent, ply )
                if not IsValid( ent ) or ent:IsPlayer() or not XHalo.CanWear( ent ) then return false end
                if not gamemode.Call( "CanProperty", ply, name, ent ) then return false end
                return XHalo.Has( ent ) ~= on
            end,
            Action = function( self, ent )
                self:MsgStart()
                    net.WriteEntity( ent )
                self:MsgEnd()
            end,
            Receive = function( self, length, ply )
                local ent = net.ReadEntity()
                if not properties.CanBeTargeted( ent, ply ) or not self:Filter( ent, ply ) then return end
                XHalo.Set( ent, on, on and XHalo.SettingsOf( ply ) or nil )
            end
        } )
    end
    Option( "xmodels_halo_on", "Put on halo", "icon16/star.png", true )
    Option( "xmodels_halo_off", "Take off halo", "icon16/cross.png", false )
end

if SERVER then return end

-- ------------------------------------------------------------ settings
for name, s in pairs( XHalo.Settings ) do
    CreateClientConVar( "xhalo_" .. name, tostring( s[1] ), true, true, "Halo: " .. name, s[2], s[3] )
    cvars.AddChangeCallback( "xhalo_" .. name, function()
        timer.Create( "xmodels_halo_update", 0.4, 1, function() RunConsoleCommand( "xmodels_halo_update" ) end )
    end, TAG )
end

hook.Add( "PopulateToolMenu", TAG, function()
    spawnmenu.AddToolMenuOption( "Utilities", "xmodels", "xmodels_halo", "Halo", "", "", function( p )
        p:Help( "Puts a glowing halo over your head. You see it in third person, and other players see it too." )
        p:Button( "Put on / take off", "xmodels_halo" )
        p:NumSlider( "Size", "xhalo_size", 0.4, 3, 2 )
        p:NumSlider( "Height", "xhalo_height", -8, 20, 1 )
        p:NumSlider( "Tilt", "xhalo_tilt", -60, 60, 0 )
        p:NumSlider( "Glow", "xhalo_glow", 0, 2, 2 )
        local mix = vgui.Create( "DColorMixer" )
        mix:SetTall( 180 )
        mix:SetAlphaBar( false )
        mix:SetConVarR( "xhalo_r" )
        mix:SetConVarG( "xhalo_g" )
        mix:SetConVarB( "xhalo_b" )
        p:AddItem( mix )
        p:Help( "For a ragdoll or NPC: hold C, right-click it and choose Put on halo. It gets the settings you have here." )
        p:Help( "To use a key, type this in the console: bind h xmodels_halo" )
    end )
end )

-- a hint while you look at a halo that lies around
hook.Add( "HUDPaint", TAG, function()
    local ply = LocalPlayer()
    if not IsValid( ply ) or not ply:Alive() or not XHalo.FindItem( ply ) then return end
    local key = string.upper( input.LookupBinding( "+use" ) or "E" )
    draw.SimpleTextOutlined( "Press " .. key .. " to put on the halo", "DermaLarge", ScrW() / 2, ScrH() * 0.62,
        Color( 255, 215, 80 ), TEXT_ALIGN_CENTER, TEXT_ALIGN_CENTER, 2, Color( 0, 0, 0, 200 ) )
end )

-- ------------------------------------------------------------ drawing
local GLOW, CORE = Material( "xmodels_halo/glow" ), Material( "xmodels_halo/core" )
local STEPS = 160
local COS, SIN = {}, {}
for i = 1, STEPS do COS[i], SIN[i] = math.cos( i / STEPS * math.pi * 2 ), math.sin( i / STEPS * math.pi * 2 ) end

-- Round dots close together. A flat ribbon would twist into spikes when the ring is seen from the side
local function Dots( mat, points, width, col )
    render.SetMaterial( mat )
    for i = 1, STEPS do render.DrawSprite( points[i], width, width, col ) end
end

function XHalo.DrawRing( center, front, side, radius, thick, r, g, b, glow )
    local points = {}
    for i = 1, STEPS do points[i] = center + front * ( COS[i] * radius ) + side * ( SIN[i] * radius ) end
    if glow > 0 then
        local a, step = math.min( glow, 1 ), 2 * math.pi * radius / STEPS
        -- many dots overlap, so each one is faint
        local wide, near = thick * 8 * math.max( glow, 0.6 ), thick * 3.6
        local kw, kn = math.min( 1, 1.9 * step / wide ) * 0.8 * a, math.min( 1, 1.9 * step / near ) * a
        Dots( GLOW, points, wide, Color( r * kw, g * kw, b * kw, 255 ) )
        Dots( GLOW, points, near, Color( r * kn, g * kn, b * kn, 255 ) )
    end
    Dots( CORE, points, thick * 1.8, Color( r, g, b, 255 ) )
    Dots( CORE, points, thick * 0.9, Color( r + ( 255 - r ) * 0.35, g + ( 255 - g ) * 0.35, b + ( 255 - b ) * 0.35, 255 ) )
end

-- Where the head is, which way it points, and how big this character is
local function Head( ent )
    local id = XHalo.HeadBone( ent )
    local m = id and ent:GetBoneMatrix( id )
    if m then
        local ang, k = m:GetAngles(), nil
        local a, b = ent:LookupBone( "ValveBiped.Bip01_L_Thigh" ), ent:LookupBone( "ValveBiped.Bip01_L_Calf" )
        a, b = a and ent:GetBoneMatrix( a ), b and ent:GetBoneMatrix( b )
        if a and b then k = a:GetTranslation():Distance( b:GetTranslation() ) / 17.85 end
        if not k or k < 0.1 then k = ent:GetModelScale() end
        return m:GetTranslation(), ang:Forward(), ang:Right(), ang:Up(), k
    end
    local att = ent:GetAttachment( ent:LookupAttachment( "eyes" ) or 0 )
    if att then
        local k = ent:GetModelScale()
        return att.Pos - att.Ang:Up() * ( 3.5 * k ), att.Ang:Up(), att.Ang:Forward(), att.Ang:Right(), k
    end
end

function XHalo.DrawOn( ent )
    local pos, up, face, side, k = Head( ent )
    if not pos then return end
    local function S( name ) return ent:GetNWFloat( "XHalo_" .. name, XHalo.Settings[ name ][1] ) end
    local tilt, roll = math.rad( S( "tilt" ) ), math.rad( 7 )
    local bob = math.sin( CurTime() * 1.7 + ent:EntIndex() ) * 0.22
    local center = pos + up * ( ( 11.5 + S( "height" ) + bob ) * k ) + face * ( 0.8 * k )
    local front = face * math.cos( tilt ) + up * math.sin( tilt )
    local across = side * math.cos( roll ) + up * math.sin( roll )
    local r, g, b, glow = S( "r" ), S( "g" ), S( "b" ), S( "glow" )
    XHalo.DrawRing( center, front, across, 6.6 * k * S( "size" ), 0.8 * k * math.sqrt( S( "size" ) ), r, g, b, glow )
    if glow > 0 then
        local light = DynamicLight( ent:EntIndex() + 4096 )
        if light then
            light.pos, light.r, light.g, light.b = center, r, g, b
            light.brightness, light.decay, light.size, light.dietime = glow, 1000, 70 * k, CurTime() + 0.2
        end
    end
end

local wearing = {}
timer.Create( "xmodels_halo_find", 0.25, 0, function()
    wearing = {}
    for _, ent in ipairs( ents.GetAll() ) do
        if IsValid( ent ) and XHalo.Has( ent ) then wearing[ #wearing + 1 ] = ent end
    end
end )

hook.Add( "PostDrawTranslucentRenderables", TAG, function( depth, sky )
    if depth or sky then return end
    for _, ent in ipairs( wearing ) do
        if IsValid( ent ) and XHalo.Has( ent ) and not ent:IsDormant() and not ent:GetNoDraw() then
            local show = true
            if ent:IsPlayer() then show = ent:Alive() and ( ent ~= LocalPlayer() or ent:ShouldDrawLocalPlayer() ) end
            if show then XHalo.DrawOn( ent ) end
        end
    end
end )
