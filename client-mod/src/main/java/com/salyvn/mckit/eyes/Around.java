package com.salyvn.mckit.eyes;

import com.google.gson.JsonArray;
import com.google.gson.JsonObject;
import java.nio.file.Path;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import net.minecraft.client.multiplayer.ClientLevel;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.tags.FluidTags;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.Interaction;
import net.minecraft.world.entity.monster.Enemy;
import net.minecraft.world.level.block.BasePressurePlateBlock;
import net.minecraft.world.level.block.BedBlock;
import net.minecraft.world.level.block.ButtonBlock;
import net.minecraft.world.level.block.DoorBlock;
import net.minecraft.world.level.block.FenceGateBlock;
import net.minecraft.world.level.block.LeverBlock;
import net.minecraft.world.level.block.TrapDoorBlock;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.entity.SignBlockEntity;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.properties.BlockStateProperties;
import net.minecraft.world.level.block.state.properties.DoubleBlockHalf;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.Vec3;
import net.minecraft.world.phys.shapes.VoxelShape;

/** What stands around the player and can be seen from his eyes, how far the way is free, and what stood at a point of a picture. */
final class Around {
    private static final int FAR = 30;                          // steps a free way is followed
    private static final int NEAR = 8;                          // steps around the player that are searched for holes and handles

    private Around() {
    }

    private record Thing(double far, JsonObject told) {
    }

    static JsonObject around(JsonObject args) throws Eyes.Refused {
        long start = System.nanoTime();
        LocalPlayer me = Look.player();
        double radius = Math.max(1, Math.min(64, Json.number(args, "radius", 32)));
        boolean everything = Json.flag(args, "all", false);
        int most = (int) Json.number(args, "limit", 60);
        List<Thing> things = new ArrayList<>();
        int hidden = entities(me, radius, everything, things) + blocks(me, radius, everything, things);
        things.sort(Comparator.comparingDouble(Thing::far));
        JsonObject out = Json.of("x", me.getX(), "y", me.getY(), "z", me.getZ(), "yaw", net.minecraft.util.Mth.wrapDegrees(me.getYRot()), "screen", Look.screenName(),
            "things", Json.list(things.stream().limit(most).map(Thing::told).toList()), "more", things.size() > most ? things.size() - most : null, "hidden", hidden);
        Ground ground = new Ground(Look.game().level, false);
        ways(me, ground, out);
        holes(me, ground, out);
        return Json.put(out, "ms", (System.nanoTime() - start) / 1e6);
    }

    // ------------------------------------------------------------ entities
    private static int entities(LocalPlayer me, double radius, boolean everything, List<Thing> things) {
        int hidden = 0;
        for (Entity entity : Look.game().level.entitiesForRendering()) {
            if (entity == me || entity.distanceTo(me) > radius + 8) {
                continue;
            }
            Vec3 at = Sight.place(entity);
            if (at.distanceTo(me.position()) > radius) {
                continue;
            }
            double seen = Sight.seen(me, entity);
            if (seen == 0) {
                hidden++;
                if (!everything) {
                    continue;
                }
            }
            JsonObject one = Look.entity(entity);
            Json.put(one, "x", at.x, "y", at.y, "z", at.z, "distance", at.distanceTo(me.position()), "name_shown", entity.hasCustomName() || entity instanceof net.minecraft.world.entity.player.Player ? Sight.nameShown(me, entity) : null);
            Sight.where(one, me, at);
            Json.put(one, "in_view", Sight.inView(me, at.add(0, Math.min(1.5, entity.getBbHeight() / 2), 0)), "seen", seen, "hostile", entity instanceof Enemy ? true : null,
                "invisible", entity instanceof Interaction || entity.isInvisibleTo(me) ? true : null, "riding", entity.getVehicle() == null ? null : entity.getVehicle().getId());
            things.add(new Thing(at.distanceTo(me.position()), one));
        }
        return hidden;
    }

    // ------------------------------------------------------------ blocks one can read, open or press
    private static int blocks(LocalPlayer me, double radius, boolean everything, List<Thing> things) {
        ClientLevel level = Look.game().level;
        int hidden = 0;
        int reach = ((int) radius >> 4) + 1;
        Set<BlockPos> told = new HashSet<>();
        for (int cx = -reach; cx <= reach; cx++) {
            for (int cz = -reach; cz <= reach; cz++) {
                int x = (me.getBlockX() >> 4) + cx;
                int z = (me.getBlockZ() >> 4) + cz;
                if (!level.getChunkSource().hasChunk(x, z)) {
                    continue;
                }
                for (BlockEntity block : List.copyOf(level.getChunk(x, z).getBlockEntities().values())) {
                    double far = Vec3.atCenterOf(block.getBlockPos()).distanceTo(me.position());
                    if (far <= radius && told.add(block.getBlockPos())) {
                        hidden += block(me, level, block.getBlockPos(), kind(block.getBlockState()), words(me, block), far, everything, things) ? 0 : 1;
                    }
                }
            }
        }
        // Handles stand in every wall of a pretty house: of each kind the nearest in each direction is enough.
        Map<String, Thing> nearest = new LinkedHashMap<>();
        for (BlockPos at : BlockPos.betweenClosed(me.blockPosition().offset(-NEAR, -3, -NEAR), me.blockPosition().offset(NEAR, 4, NEAR))) {
            BlockState state = level.getBlockState(at);
            String kind = handle(state);
            if (kind == null || told.contains(at)) {
                continue;
            }
            double far = Vec3.atCenterOf(at).distanceTo(me.position());
            String key = kind + Sight.side(Sight.angle(me, at.getX() + 0.5, at.getZ() + 0.5));
            if (far <= Math.min(radius, NEAR + 1) && (!nearest.containsKey(key) || nearest.get(key).far > far)) {
                List<Thing> one = new ArrayList<>();
                if (block(me, level, at.immutable(), kind, null, far, everything, one) && !one.isEmpty()) {
                    nearest.put(key, one.getFirst());
                }
            }
        }
        things.addAll(nearest.values());
        return hidden;
    }

    /** False when other blocks hide it. */
    private static boolean block(LocalPlayer me, ClientLevel level, BlockPos at, String kind, String words, double far, boolean everything, List<Thing> things) {
        BlockState state = level.getBlockState(at);
        VoxelShape shape = state.getShape(level, at);
        AABB box = (shape.isEmpty() ? new AABB(0, 0, 0, 1, 1, 1) : shape.bounds()).move(at);
        Vec3 eye = me.getEyePosition();
        Vec3 middle = box.getCenter();
        int free = Sight.clear(level, eye, middle, at) ? 1 : 0;
        for (int i = 0; i < 8; i++) {
            Vec3 corner = new Vec3((i & 1) == 0 ? box.minX : box.maxX, (i & 2) == 0 ? box.minY : box.maxY, (i & 4) == 0 ? box.minZ : box.maxZ);
            free += Sight.clear(level, eye, middle.lerp(corner, 0.85), at) ? 1 : 0;
        }
        if (free == 0 && !everything) {
            return false;
        }
        JsonObject one = Json.of("type", "block", "block", BuiltInRegistries.BLOCK.getKey(state.getBlock()).getPath(), "kind", kind, "text", words == null || words.isEmpty() ? null : words,
            "open", state.hasProperty(BlockStateProperties.OPEN) ? state.getValue(BlockStateProperties.OPEN) : null, "on", state.hasProperty(BlockStateProperties.POWERED) && (state.getBlock() instanceof LeverBlock || state.getBlock() instanceof ButtonBlock)
                ? state.getValue(BlockStateProperties.POWERED) : null, "x", at.getX(), "y", at.getY(), "z", at.getZ(), "distance", far);
        Sight.where(one, me, new Vec3(middle.x, box.minY, middle.z));
        things.add(new Thing(far, Json.put(one, "in_view", Sight.inView(me, middle), "seen", free == 0 ? 0.0 : Math.max(0.1, Math.round(free / 0.9) / 10.0))));
        return free > 0;
    }

    /** A plain word for a block with something inside. */
    private static String kind(BlockState state) {
        String name = BuiltInRegistries.BLOCK.getKey(state.getBlock()).getPath();
        for (String word : new String[] {"sign", "chest", "banner", "bed", "head", "skull", "shulker_box", "shelf", "pot"}) {
            if (name.endsWith(word)) {
                return word.replace('_', ' ').replace("skull", "head");
            }
        }
        return name.replace('_', ' ');
    }

    private static String handle(BlockState state) {
        return switch (state.getBlock()) {
            case DoorBlock door -> state.getValue(DoorBlock.HALF) == DoubleBlockHalf.LOWER ? "door" : null;
            case FenceGateBlock gate -> "gate";
            case TrapDoorBlock door -> "trapdoor";
            case ButtonBlock button -> "button";
            case LeverBlock lever -> "lever";
            case BasePressurePlateBlock plate -> "pressure plate";
            case BedBlock bed -> null;                          // has a block entity
            default -> state.is(net.minecraft.world.level.block.Blocks.CRAFTING_TABLE) || state.is(net.minecraft.tags.BlockTags.ANVIL) || state.is(net.minecraft.world.level.block.Blocks.SMITHING_TABLE)
                || state.is(net.minecraft.world.level.block.Blocks.GRINDSTONE) || state.is(net.minecraft.world.level.block.Blocks.STONECUTTER) || state.is(net.minecraft.world.level.block.Blocks.LOOM)
                || state.is(net.minecraft.world.level.block.Blocks.CARTOGRAPHY_TABLE) ? BuiltInRegistries.BLOCK.getKey(state.getBlock()).getPath().replace('_', ' ') : null;
        };
    }

    /** What is written on a sign, on the side that faces the player. */
    private static String words(LocalPlayer me, BlockEntity block) {
        if (!(block instanceof SignBlockEntity sign)) {
            return null;
        }
        List<String> lines = new ArrayList<>();
        for (var line : Port.written(sign, me)) {
            String text = Texts.plain(line);
            if (text != null && !text.isEmpty()) {
                lines.add(text);
            }
        }
        return String.join(" / ", lines);
    }

    // ------------------------------------------------------------ the way
    /** Follows the ground in eight directions as far as somebody can walk without turning. */
    private static void ways(LocalPlayer me, Ground ground, JsonObject out) {
        ClientLevel level = ground.level();
        JsonObject way = new JsonObject();
        JsonObject ends = new JsonObject();
        JsonObject by = new JsonObject();
        BlockPos start = ground.foot(me.blockPosition(), 2);
        for (int i = 0; i < 8; i++) {
            String side = Sight.SIDES[i];
            double yaw = Math.toRadians(me.getYRot() + i * 45);
            double dx = -Math.sin(yaw);
            double dz = Math.cos(yaw);
            BlockPos at = start;
            Ground.Obstacle end = start == null ? new Ground.Obstacle("no ground here", null) : null;
            double gone = 0;
            while (end == null && gone < FAR) {
                gone += 0.25;
                int nx = net.minecraft.util.Mth.floor(me.getX() + dx * gone);
                int nz = net.minecraft.util.Mth.floor(me.getZ() + dz * gone);
                while (end == null && (at.getX() != nx || at.getZ() != nz)) {
                    int sx = Integer.signum(nx - at.getX());
                    int sz = Integer.signum(nz - at.getZ());
                    BlockPos next = sx == 0 || sz == 0 ? ground.neighbour(at, sx, sz) : corner(ground, at, sx, sz);
                    if (next == null) {
                        end = sx != 0 && ground.neighbour(at, sx, 0) == null ? ground.obstacle(at, sx, 0) : sz != 0 && ground.neighbour(at, 0, sz) == null ? ground.obstacle(at, 0, sz)
                            : ground.obstacle(at, sx, sz);
                    } else if (deepWater(level, next) && !deepWater(level, at)) {
                        end = new Ground.Obstacle("water", next);
                    } else {
                        at = next;
                    }
                }
            }
            way.addProperty(side, Math.round(end == null ? FAR : Math.max(0, gone - 0.5)));
            if (end != null) {
                ends.addProperty(side, end.what());
                if (end.by() != null) {
                    by.addProperty(side, BuiltInRegistries.BLOCK.getKey(level.getBlockState(end.by()).getBlock()).getPath());
                }
            }
        }
        Json.put(out, "way", way, "way_ends", ends, "way_by", by);
    }

    /** Two steps around a corner of the grid, whichever side is free. */
    private static BlockPos corner(Ground ground, BlockPos at, int dx, int dz) {
        BlockPos one = ground.neighbour(at, dx, 0);
        BlockPos two = one == null ? null : ground.neighbour(one, 0, dz);
        if (two == null) {
            one = ground.neighbour(at, 0, dz);
            two = one == null ? null : ground.neighbour(one, dx, 0);
        }
        return two;
    }

    private static boolean deepWater(ClientLevel level, BlockPos at) {
        return level.getFluidState(at).is(FluidTags.WATER) && level.getFluidState(at.below()).is(FluidTags.WATER);
    }

    /** Holes, water and what hurts, near the ground this player can walk on: the nearest in each direction. */
    private static void holes(LocalPlayer me, Ground ground, JsonObject out) {
        ClientLevel level = ground.level();
        BlockPos start = ground.foot(me.blockPosition(), 2);
        Map<String, JsonObject> holes = new LinkedHashMap<>();
        Map<String, JsonObject> water = new LinkedHashMap<>();
        Map<String, JsonObject> dangers = new LinkedHashMap<>();
        if (start != null) {
            ArrayDeque<BlockPos> open = new ArrayDeque<>(List.of(start));
            Set<BlockPos> been = new HashSet<>(Set.of(start));
            Set<Long> columns = new HashSet<>();
            while (!open.isEmpty()) {
                BlockPos at = open.poll();                      // in the order of steps, so the first find in a direction is the nearest
                if (level.getFluidState(at).is(FluidTags.WATER)) {
                    note(me, water, "water", at, () -> waterDepth(level, at));
                }
                for (int[] step : new int[][] {{1, 0}, {-1, 0}, {0, 1}, {0, -1}}) {
                    BlockPos next = ground.neighbour(at, step[0], step[1]);
                    if (next != null) {
                        if (Math.abs(next.getX() - start.getX()) <= NEAR && Math.abs(next.getZ() - start.getZ()) <= NEAR && been.add(next)) {
                            open.add(next);
                        }
                        continue;
                    }
                    BlockPos side = at.offset(step[0], 0, step[1]);
                    if (!columns.add(side.asLong())) {
                        continue;
                    }
                    Ground.Obstacle stop = ground.obstacle(at, step[0], step[1]);
                    if (stop.what().equals("hole")) {
                        BlockPos floor = ground.landing(side);
                        if (floor != null && level.getFluidState(floor).is(FluidTags.WATER)) {
                            note(me, water, "water", side, () -> waterDepth(level, floor));
                        }
                        note(me, holes, "hole", side, () -> ground.depth(side));
                    } else if (stop.by() != null && Ground.hurts(level.getBlockState(stop.by()))) {
                        note(me, dangers, stop.what(), stop.by(), () -> null);
                    }
                }
            }
        }
        Json.put(out, "holes", Json.list(holes.values()), "water", Json.list(water.values()), "dangers", Json.list(dangers.values()));
    }

    private static void note(LocalPlayer me, Map<String, JsonObject> found, String what, BlockPos at, java.util.function.Supplier<Integer> deep) {
        double angle = Sight.angle(me, at.getX() + 0.5, at.getZ() + 0.5);
        String side = Sight.side(angle);
        if (!found.containsKey(side)) {
            JsonObject one = Json.of("what", what, "side", side, "angle", Math.round(angle), "steps", Sight.steps(me, Vec3.atCenterOf(at)), "deep", deep.get());
            if (what.equals("hole") && !one.has("deep")) {
                one.add("deep", com.google.gson.JsonNull.INSTANCE);         // no ground at all
            }
            found.put(side, one);
        }
    }

    private static int waterDepth(ClientLevel level, BlockPos at) {
        int deep = 0;
        while (deep < 30 && level.getFluidState(at.below(deep)).is(FluidTags.WATER)) {
            deep++;
        }
        return deep;
    }

    // ------------------------------------------------------------ a point of a picture
    /** From where a picture was taken, for questions about it later. */
    record View(String file, Vec3 eye, org.joml.Quaternionf turned, double fov, int width, int height, double[] crop, int wide, int high, net.minecraft.client.gui.screens.Screen screen,
                        int guiWidth, int guiHeight, net.minecraft.resources.ResourceKey<?> world) {
    }

    private static final ArrayDeque<View> VIEWS = new ArrayDeque<>();

    /** The camera of the picture that was just drawn. */
    static View view() {
        var camera = Port.camera();
        var window = Look.game().getWindow();
        return new View(null, camera.position(), new org.joml.Quaternionf(camera.rotation()), Port.fov(), window.getWidth(), window.getHeight(), null, 0, 0, Lens.noScreen ? null : Port.screen(),
            window.getGuiScaledWidth(), window.getGuiScaledHeight(), Look.game().level == null ? null : Look.game().level.dimension());
    }

    /** `crop` in pixels of the whole picture; wide and high are the size of the file that was written. */
    static void remember(View from, Path file, double[] crop, int wide, int high) {
        VIEWS.addFirst(new View(file.toString(), from.eye, from.turned, from.fov, from.width, from.height, crop, wide, high, from.screen, from.guiWidth, from.guiHeight, from.world));
        if (VIEWS.size() > 40) {
            VIEWS.removeLast();
        }
    }

    static JsonObject atPicture(JsonObject args) throws Exception {
        if (!args.has("x") || !args.has("y")) {
            throw new Eyes.Refused("which point? Give x and y, in pixels of the picture");
        }
        List<Texts.Drawn> texts = Eyes.call(() -> Port.screen() != null) ? Texts.onScreen() : List.of();
        return Eyes.call(() -> {
            String name = Json.text(args, "picture", null);
            View view = VIEWS.stream().filter(one -> name == null || one.file.endsWith(name)).findFirst()
                .orElseThrow(() -> new Eyes.Refused(VIEWS.isEmpty() ? "no picture was taken yet. Take one with `shot` first" : "there is no picture \"" + name + "\" among the last " + VIEWS.size()));
            double[] of = Json.numbers(Json.of("of", args.has("of") ? Json.text(args, "of", "").replace('x', ' ') : null), "of", 2);
            double x = Json.number(args, "x", 0) / (of == null ? view.wide : of[0]);
            double y = Json.number(args, "y", 0) / (of == null ? view.high : of[1]);
            if (x < 0 || y < 0 || x > 1 || y > 1) {
                throw new Eyes.Refused("the picture has " + view.wide + "x" + view.high + " pixels. Was it made smaller afterwards? Then say of what size it is: of " + "768x432");
            }
            double px = view.crop == null ? x * view.width : view.crop[0] + x * view.crop[2];
            double py = view.crop == null ? y * view.height : view.crop[1] + y * view.crop[3];
            JsonObject out = Json.of("picture", Path.of(view.file).getFileName());
            if (view.screen != null) {
                if (view.screen != Port.screen()) {
                    throw new Eyes.Refused("the picture shows a window that is not open any more. " + Look.where());
                }
                double gx = px / view.width * view.guiWidth;
                double gy = py / view.height * view.guiHeight;
                Json.put(out, "on", "window");
                Words.under(out, Words.read(texts), gx, gy);
                out.add("what", out.remove("over"));
                return Json.put(out, "x", gx, "y", gy);
            }
            LocalPlayer me = Look.player();
            if (view.world != me.level().dimension()) {
                throw new Eyes.Refused("the picture was taken in another world");
            }
            double high = Math.tan(Math.toRadians(view.fov) / 2);
            var ray = new org.joml.Vector3f((float) ((2 * px / view.width - 1) * high * view.width / view.height), (float) ((1 - 2 * py / view.height) * high), -1);
            view.turned.transform(ray).normalize();
            double reach = Math.max(64, Look.game().options.getEffectiveRenderDistance() * 16);
            Sight.Hit hit = Sight.ray(Look.game().level, me, view.eye, view.eye.add(ray.x * reach, ray.y * reach, ray.z * reach));
            Json.put(out, "on", "world", "what", hit == null ? "sky" : hit.entity() != null ? "entity" : "block");
            if (hit == null) {
                return out;
            }
            Vec3 at = hit.point();
            if (hit.entity() != null) {
                Json.put(out, "entity", Look.entity(hit.entity()));
                at = Sight.place(hit.entity());
            } else {
                BlockPos block = hit.block().getBlockPos();
                Json.put(out, "block", BuiltInRegistries.BLOCK.getKey(hit.state().getBlock()).getPath(), "face", hit.block().getDirection().getName(), "block_x", block.getX(), "block_y", block.getY(), "block_z", block.getZ());
            }
            Json.put(out, "in_front", hit.front(), "x", at.x, "y", at.y, "z", at.z, "distance", at.distanceTo(me.position()));
            Sight.where(out, me, at);
            return reach(out, me, at);
        });
    }

    /** The place nearest to a point where the player can stand, and how far he has to walk for it. */
    static JsonObject reach(JsonObject out, LocalPlayer me, Vec3 at) {
        Ground ground = new Ground(Look.game().level, false);
        BlockPos start = ground.foot(me.blockPosition(), 2);
        if (start == null) {
            return out;
        }
        BlockPos end = ground.foot(BlockPos.containing(at.x, at.y + 0.01, at.z), 2);
        Ground.Path path = ground.search(start, end == null ? BlockPos.containing(at) : end, 6_000, at);
        BlockPos stand = path.steps().getLast();
        Vec3 there = new Vec3(stand.getX() + 0.5, stand.getY() + Math.max(0, ground.height(stand)), stand.getZ() + 0.5);
        double gap = there.distanceTo(at);
        double flat = Math.hypot(there.x - at.x, there.z - at.z);
        double steps = 0;
        for (int i = 1; i < path.steps().size(); i++) {
            steps += Math.sqrt(path.steps().get(i).distSqr(path.steps().get(i - 1)));
        }
        return Json.put(out, "reach", flat <= 3 && at.y - there.y <= 4 && at.y - there.y >= -1.5, "walk_to", Json.list(List.of(there.x, there.y, there.z)), "gap", gap, "way", Math.round(steps));
    }
}
