package com.salyvn.mckit.eyes.mixin;

import com.salyvn.mckit.eyes.Lens;
import net.minecraft.client.Camera;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

@Mixin(Camera.class)
abstract class CameraMixin {
    /** The free camera: the player stays where he is, only the picture is taken from somewhere else. */
    @Inject(method = "alignWithEntity", at = @At("RETURN"))
    private void mckitEyes$freeCamera(float partial, CallbackInfo info) {
        Lens.Pose pose = Lens.freeCamera;
        if (pose != null) {
            Camera camera = (Camera) (Object) this;
            camera.detached = true;
            camera.setRotation(pose.yaw(), pose.pitch());
            camera.setPosition(pose.x(), pose.y(), pose.z());
        }
    }

    /** The option stops at 30 to 110 degrees; a close-up of a model wants 15. */
    @Inject(method = "calculateFov", at = @At("HEAD"), cancellable = true)
    private void mckitEyes$fieldOfView(float partial, CallbackInfoReturnable<Float> info) {
        if (Lens.fov > 0) {
            info.setReturnValue(Lens.fov);
        }
    }
}
