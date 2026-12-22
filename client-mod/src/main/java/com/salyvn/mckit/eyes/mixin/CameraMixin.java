package com.salyvn.mckit.eyes.mixin;

import com.salyvn.mckit.eyes.Lens;
import net.minecraft.client.Camera;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.level.Level;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(Camera.class)
abstract class CameraMixin {
    /** The free camera: the player stays where he is, only the picture is taken from somewhere else. */
    @Inject(method = "setup", at = @At("RETURN"))
    private void mckitEyes$freeCamera(Level level, Entity entity, boolean detached, boolean mirrored, float partial, CallbackInfo info) {
        Lens.Pose pose = Lens.freeCamera;
        if (pose != null) {
            Camera camera = (Camera) (Object) this;
            camera.detached = true;
            camera.setRotation(pose.yaw(), pose.pitch());
            camera.setPosition(pose.x(), pose.y(), pose.z());
        }
    }
}
