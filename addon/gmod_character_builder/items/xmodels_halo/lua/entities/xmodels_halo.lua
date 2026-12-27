-- The halo as a thing you can spawn and pick up: Q > Entities > xmodels > Halo
AddCSLuaFile()

ENT.Type = "anim"
ENT.Base = "base_anim"
ENT.PrintName = "Halo"
ENT.Category = "xmodels"
ENT.Author = "xmodels"
ENT.Instructions = "Press E to put it on"
ENT.Spawnable = true
ENT.RenderGroup = RENDERGROUP_TRANSLUCENT

if SERVER then
    function ENT:Initialize()
        self:SetModel( "models/hunter/plates/plate025x025.mdl" )        -- only its shape is used; it is never drawn
        self:PhysicsInit( SOLID_VPHYSICS )
        self:SetMoveType( MOVETYPE_VPHYSICS )
        self:SetSolid( SOLID_VPHYSICS )
        self:SetUseType( SIMPLE_USE )
        self:DrawShadow( false )
        local phys = self:GetPhysicsObject()
        if IsValid( phys ) then phys:Wake() end
    end

    function ENT:Use( ply )
        if IsValid( ply ) and ply:IsPlayer() then XHalo.PickUp( ply, self ) end
    end
    return
end

function ENT:Draw() end

function ENT:DrawTranslucent()
    local ang = self:GetAngles()
    XHalo.DrawRing( self:GetPos() + ang:Up() * ( 2 + math.sin( CurTime() * 2 ) * 0.4 ), ang:Forward(), ang:Right(), 6.6, 0.8, 255, 205, 30, 1 )
end
