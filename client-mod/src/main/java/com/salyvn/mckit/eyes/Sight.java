package com.salyvn.mckit.eyes;

import com.google.gson.JsonObject;
import java.util.ArrayList;
import java.util.List;
import net.minecraft.client.multiplayer.ClientLevel;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.client.renderer.item.ItemStackRenderState;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.network.chat.Component;
import net.minecraft.util.FormattedCharSequence;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.Display;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.Interaction;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.Marker;
import net.minecraft.world.level.BlockGetter;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraft.world.phys.Vec3;
import net.minecraft.world.phys.shapes.CollisionContext;
import net.minecraft.world.phys.shapes.VoxelShape;
import org.joml.Matrix4f;
import org.joml.Quaternionf;
import org.joml.Vector3f;

/** What the eye reaches: lines of sight, the eight directions, and the size of display entities, which have none of their own. Game thread. */
final class Sight {
    static final String[] SIDES = {"ahead", "ahead right", "right", "behind right", "behind", "behind left", "left", "ahead left"};
    private static final float PIXEL = 0.025f;                  // of a text display

    private Sight() {
    }

    // ------------------------------------------------------------ directions
    static String side(double angle) {
        return SIDES[Math.floorMod(Math.round(angle / 45), 8)];
    }

    /** Degrees from where the player looks to a point: + is to his right, 0 also for what is right above or below him. */
    static double angle(LocalPlayer me, double x, double z) {
        double dx = x - me.getX();
        double dz = z - me.getZ();
        return Math.hypot(dx, dz) < 0.4 ? 0 : Mth.wrapDegrees(Math.toDegrees(Math.atan2(-dx, dz)) - me.getYRot());
    }

    static JsonObject where(JsonObject out, LocalPlayer me, Vec3 at) {
        double angle = angle(me, at.x, at.z);
        double up = at.y - me.getY();
        return Json.put(out, "side", side(angle), "angle", Math.round(angle), "steps", steps(me, at), "up", Math.round(up * 10) / 10.0, "height", up > 2.5 ? "above" : up < -1.5 ? "below" : "same");
    }

    static long steps(LocalPlayer me, Vec3 at) {
        return Math.max(1, Math.round(Math.hypot(at.x - me.getX(), at.z - me.getZ())));
    }

    /** Whether a point lies inside the picture this player has in front of him now. */
    static boolean inView(LocalPlayer me, Vec3 at) {
        Vector3f way = at.subtract(me.getEyePosition()).toVector3f();
        turned(me.getYRot(), me.getXRot()).conjugate().transform(way);
        if (way.z > -0.05f) {
            return false;
        }
        double high = Math.tan(Math.toRadians(Port.fov()) / 2);
        double wide = high * Look.game().getWindow().getWidth() / Math.max(1, Look.game().getWindow().getHeight());
        return Math.abs(way.x / way.z) <= wide && Math.abs(way.y / way.z) <= high;
    }

    /** The rotation of a camera, as the game makes it: it looks along -z. */
    static Quaternionf turned(float yaw, float pitch) {
        return new Quaternionf().rotationYXZ((float) Math.PI - yaw * Mth.DEG_TO_RAD, -pitch * Mth.DEG_TO_RAD, 0);
    }

    // ------------------------------------------------------------ lines of sight
    /** Blocks nobody sees, although one runs into some of them. */
    static boolean unseen(BlockState state) {
        return state.isAir() || state.is(Blocks.BARRIER) || state.is(Blocks.LIGHT) || state.is(Blocks.STRUCTURE_VOID);
    }

    /** True when no block hides `to` from `from`. Glass, plants and water let the look pass; the block `except` does not count. */
    static boolean clear(BlockGetter level, Vec3 from, Vec3 to, BlockPos except) {
        return BlockGetter.traverseBlocks(from, to, level, (blocks, at) -> {
            BlockState state = blocks.getBlockState(at);
            if (unseen(state) || at.equals(except)) {
                return null;
            }
            VoxelShape shape = state.getVisualShape(blocks, at, CollisionContext.empty());
            return shape.isEmpty() || shape.clip(from, to, at) == null ? null : Boolean.FALSE;
        }, nothing -> Boolean.TRUE);
    }

    /** The share of an entity that no block hides, 0 to 1. What cannot be seen at all, because it is invisible or too far, has 0. */
    static double seen(LocalPlayer me, Entity entity) {
        Vec3 eye = me.getEyePosition();
        if (entity instanceof Marker || !entity.shouldRender(eye.x, eye.y, eye.z)) {
            return 0;
        }
        if (entity.isCurrentlyGlowing() || entity instanceof Display.TextDisplay text && text.textRenderState() != null && (text.textRenderState().flags() & Display.TextDisplay.FLAG_SEE_THROUGH) != 0) {
            return 1;                                           // shines through walls
        }
        if (entity.isInvisibleTo(me) && !nameShown(me, entity) && !(entity instanceof LivingEntity living && wears(living))) {
            return 0;
        }
        List<Vec3> points = points(eye, entity);
        long free = points.stream().filter(point -> clear(me.level(), eye, point, null)).count();
        return free == 0 ? 0 : Math.max(0.1, Math.round(free * 10.0 / points.size()) / 10.0);
    }

    private static boolean wears(LivingEntity living) {
        for (var slot : net.minecraft.world.entity.EquipmentSlot.values()) {
            if (!living.getItemBySlot(slot).isEmpty()) {
                return true;
            }
        }
        return false;
    }

    /** The name floats above it for everybody near, without looking at it. */
    static boolean nameShown(LocalPlayer me, Entity entity) {
        return entity.hasCustomName() && entity.isCustomNameVisible() || entity instanceof net.minecraft.world.entity.player.Player && !entity.isInvisibleTo(me) && !entity.isDiscrete();
    }

    /** Points to look at: middle, head, feet and both flanks as seen from the eye; for a display the corners of what it shows. */
    private static List<Vec3> points(Vec3 eye, Entity entity) {
        List<Vec3> out = new ArrayList<>();
        if (entity instanceof Display display) {
            Box box = box(display);
            out.add(box.point(0.5, 0.5, 0.5));
            for (int i = 0; i < 8; i++) {
                out.add(box.point((i & 1) == 0 ? 0.1 : 0.9, (i & 2) == 0 ? 0.1 : 0.9, (i & 4) == 0 ? 0.1 : 0.9));
            }
            return out;
        }
        AABB box = entity.getBoundingBox();
        Vec3 middle = box.getCenter();
        double dx = middle.x - eye.x;
        double dz = middle.z - eye.z;
        double far = Math.max(0.01, Math.hypot(dx, dz));
        double half = Math.max(box.getXsize(), box.getZsize()) * 0.45;
        double top = box.maxY - Math.min(0.1, box.getYsize() / 4);
        out.add(middle);
        out.add(new Vec3(middle.x, top, middle.z));
        out.add(new Vec3(middle.x, box.minY + Math.min(0.1, box.getYsize() / 4), middle.z));
        if (half > 0.05) {
            for (int side : new int[] {-1, 1}) {
                double x = middle.x - dz / far * half * side;
                double z = middle.z + dx / far * half * side;
                out.add(new Vec3(x, middle.y, z));
                out.add(new Vec3(x, top, z));
            }
        }
        return out;
    }

    // ------------------------------------------------------------ displays
    /** A box that may stand at an angle: the matrix leads from its own space, in which it reaches from min to max, into the world around `origin`. */
    record Box(Vec3 origin, Matrix4f matrix, Vector3f min, Vector3f max) {
        Vec3 point(double x, double y, double z) {
            Vector3f at = matrix.transformPosition(new Vector3f((float) Mth.lerp(x, min.x, max.x), (float) Mth.lerp(y, min.y, max.y), (float) Mth.lerp(z, min.z, max.z)));
            return origin.add(at.x, at.y, at.z);
        }

        Vec3 middle() {
            return point(0.5, 0.5, 0.5);
        }

        /** How far along the line from `from` to `to` (0 to 1) it is hit, or -1. */
        double hit(Vec3 from, Vec3 to) {
            Matrix4f back = new Matrix4f(matrix);
            if (Math.abs(back.determinant()) < 1e-9) {
                return -1;                                      // flat or shrunk to nothing
            }
            back.invert();
            Vector3f a = back.transformPosition(from.subtract(origin).toVector3f());
            Vector3f way = back.transformPosition(to.subtract(origin).toVector3f()).sub(a);
            double first = 0;
            double last = 1;
            for (int axis = 0; axis < 3; axis++) {
                double low = min.get(axis);
                double high = max.get(axis);
                if (high - low < 0.01) {                        // a text is flat
                    low -= 0.01;
                    high += 0.01;
                }
                if (Math.abs(way.get(axis)) < 1e-9) {
                    if (a.get(axis) < low || a.get(axis) > high) {
                        return -1;
                    }
                    continue;
                }
                double one = (low - a.get(axis)) / way.get(axis);
                double two = (high - a.get(axis)) / way.get(axis);
                first = Math.max(first, Math.min(one, two));
                last = Math.min(last, Math.max(one, two));
            }
            return first <= last ? first : -1;
        }
    }

    /** What a display shows and where, worked out the way its renderer does it. */
    static Box box(Display display) {
        var state = display.renderState();
        Vector3f min = new Vector3f();
        Vector3f max = new Vector3f();
        if (state == null) {
            return new Box(display.position(), new Matrix4f(), min, max);
        }
        LocalPlayer me = Look.game().player;                    // some turn towards whoever looks at them
        String turns = state.billboardConstraints().getSerializedName();
        float yaw = turns.equals("fixed") || turns.equals("horizontal") || me == null ? display.getYRot() : me.getYRot() - 180;
        float pitch = turns.equals("fixed") || turns.equals("vertical") || me == null ? display.getXRot() : -me.getXRot();
        Matrix4f matrix = new Matrix4f().rotate(new Quaternionf().rotationYXZ(-yaw * Mth.DEG_TO_RAD, pitch * Mth.DEG_TO_RAD, 0));
        matrix.mul(state.transformation().get(1).getMatrix());
        switch (display) {
            case Display.BlockDisplay block -> {
                BlockState shown = block.blockRenderState() == null ? Blocks.AIR.defaultBlockState() : block.blockRenderState().blockState();
                if (!shown.isAir()) {
                    VoxelShape shape = shown.getShape(display.level(), display.blockPosition());
                    AABB bounds = shape.isEmpty() ? new AABB(0, 0, 0, 1, 1, 1) : shape.bounds();
                    min.set((float) bounds.minX, (float) bounds.minY, (float) bounds.minZ);
                    max.set((float) bounds.maxX, (float) bounds.maxY, (float) bounds.maxZ);
                }
            }
            case Display.ItemDisplay item -> {
                if (item.itemRenderState() != null && !item.itemRenderState().itemStack().isEmpty()) {
                    matrix.rotateY((float) Math.PI);
                    ItemStackRenderState model = new ItemStackRenderState();
                    Look.game().getItemModelResolver().updateForNonLiving(model, item.itemRenderState().itemStack(), item.itemRenderState().itemTransform(), item);
                    AABB bounds = model.isEmpty() ? new AABB(0, 0, 0, 0, 0, 0) : model.getModelBoundingBox();
                    min.set((float) bounds.minX, (float) bounds.minY, (float) bounds.minZ);
                    max.set((float) bounds.maxX, (float) bounds.maxY, (float) bounds.maxZ);
                }
            }
            case Display.TextDisplay text -> {
                var lines = text.cacheDisplay(Sight::split);
                float wide = lines.width() * PIXEL / 2;
                min.set(-wide, 0, 0);
                max.set(wide, lines.lines().size() * 10 * PIXEL, 0);
            }
            default -> {
            }
        }
        return new Box(display.position(), matrix, min, max);
    }

    /** The same lines the renderer makes; whoever comes first leaves them for the other. */
    private static Display.TextDisplay.CachedInfo split(Component text, int width) {
        List<Display.TextDisplay.CachedLine> lines = new ArrayList<>();
        int widest = 0;
        for (FormattedCharSequence line : Look.game().font.split(text, width)) {
            int wide = Look.game().font.width(line);
            widest = Math.max(widest, wide);
            lines.add(new Display.TextDisplay.CachedLine(line, wide));
        }
        return new Display.TextDisplay.CachedInfo(lines, widest);
    }

    /** Where an entity is for somebody who looks at it: a display often hangs far from its own position. */
    static Vec3 place(Entity entity) {
        if (entity instanceof Display display) {
            Box box = box(display);
            Vec3 low = box.point(0.5, 0, 0.5);
            Vec3 middle = box.middle();
            return new Vec3(middle.x, Math.min(low.y, middle.y), middle.z);
        }
        return entity.position();
    }

    // ------------------------------------------------------------ one ray into the picture
    /** What a ray meets first. `front` is a plant or a glass before it. */
    record Hit(BlockHitResult block, BlockState state, Entity entity, Vec3 point, String front) {
    }

    static Hit ray(ClientLevel level, LocalPlayer me, Vec3 from, Vec3 to) {
        String[] front = {null};
        BlockHitResult[] soft = {null};
        boolean wet = !level.getFluidState(BlockPos.containing(from)).isEmpty();
        BlockHitResult block = BlockGetter.traverseBlocks(from, to, level, (blocks, at) -> {
            BlockState state = blocks.getBlockState(at);
            if (unseen(state)) {
                return null;
            }
            if (!wet && !state.getFluidState().isEmpty()) {
                BlockHitResult water = state.getFluidState().getShape(blocks, at).clip(from, to, at);
                if (water != null) {
                    return water;
                }
            }
            BlockHitResult hit = state.getShape(blocks, at).clip(from, to, at);
            if (hit != null && state.getVisualShape(blocks, at, CollisionContext.empty()).isEmpty()) {
                if (soft[0] == null) {
                    soft[0] = hit;
                    front[0] = BuiltInRegistries.BLOCK.getKey(state.getBlock()).getPath();
                }
                return null;
            }
            return hit;
        }, nothing -> null);
        double best = block == null ? 1 : from.distanceTo(block.getLocation()) / from.distanceTo(to);
        Entity nearest = null;
        for (Entity entity : level.entitiesForRendering()) {
            if (entity == me || entity instanceof Interaction || entity instanceof Marker || entity.isInvisibleTo(me)) {
                continue;
            }
            double far;
            if (entity instanceof Display display) {
                far = display.position().distanceToSqr(from) > 160 * 160 ? -1 : box(display).hit(from, to);
            } else {
                Vec3 hit = entity.getBoundingBox().inflate(0.05).clip(from, to).orElse(null);
                far = hit == null ? -1 : from.distanceTo(hit) / from.distanceTo(to);
            }
            if (far >= 0 && far < best) {
                best = far;
                nearest = entity;
            }
        }
        if (nearest != null) {
            return new Hit(null, null, nearest, from.lerp(to, best), softBefore(soft[0], from, to, best) ? front[0] : null);
        }
        if (block == null) {
            return soft[0] == null ? null : new Hit(soft[0], level.getBlockState(soft[0].getBlockPos()), null, soft[0].getLocation(), null);
        }
        return new Hit(block, level.getBlockState(block.getBlockPos()), null, block.getLocation(), front[0]);
    }

    private static boolean softBefore(BlockHitResult soft, Vec3 from, Vec3 to, double best) {
        return soft != null && from.distanceTo(soft.getLocation()) / from.distanceTo(to) < best;
    }
}
