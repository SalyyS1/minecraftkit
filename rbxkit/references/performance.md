# Fast on an ordinary phone

About 65 of 100 players of a typical game sit at an Android phone, and 60 of 100 of those have 2 to 4 GB of memory ([Test on hardware](https://create.roblox.com/docs/performance-optimization/test-on-hardware), read 23 December 2026). Build for them first. `rbx check --only phone` estimates the cost from the file and names the three best savings. The truth comes from a real phone.

## The plan

| Thing | Plan with | What Roblox or experienced makers say |
|---|---|---|
| Draw calls in the fullest view | 500 | official example for a weak phone 1,000; an experienced maker plans with 500 |
| Triangles in the fullest view | 500,000 | official example 1,000,000, experienced maker 500,000 |
| Lamps with shadows | 24, better under 10 | finished official templates have 0 to 16 |
| Particle streams that always run | 60, better under 20 | one emitter makes 100 particles a second at most on phones, 400 elsewhere |
| Pictures | 512 pixels a side, small ones 256 | [Improve performance](https://create.roblox.com/docs/performance-optimization/improve) |
| Figures with a Humanoid | 30 in the world | "comes with a significant computation cost" |
| Size of the place file | 25 MB | Roblox refuses above 100 MB |
| One mesh | under 20,000 triangles | the limit for uploads |

The numbers, their pages and dates stand in `data/limits.json` (`limits` = Roblox, `own` = lines the kit drew itself). Links: [design for performance](https://create.roblox.com/docs/performance-optimization/design), [an experienced maker](https://devforum.roblox.com/t/3127146).

For comparison, counted by the kit in official templates: racing game 140 draw calls and 363,000 triangles, platformer 49 and 294,000, laser tag 85 and 545,000, village 179 and 485,000. A city with 16,700 parts reaches 727 and about 3 million: that is too much for a phone.

## How the estimate works, and where it is wrong

It stands at every spawn, at every `View` mark and in the six fullest corners, looks in 16 directions 500 studs far, and adds up what lies in 100 degrees. A block counts 12 triangles, a wedge 8, a cylinder 64, a ball 384, terrain 60,000 for the view. An uploaded mesh is not known and counts 1,000. Things that share mesh, material and transparency count as one draw call. Walls hide nothing in the estimate, so indoors the real number is lower. With your own fine meshes it can be higher. Measure before you rebuild half a world.

## Savings, best first

1. **The same thing again and again.** Identical meshes with the same material are drawn in one call, however many there are. Ten trees in other sizes, turnings and colours cost one call, ten different trees cost ten.
2. **Fewer balls.** A ball costs as much as 32 blocks. Leaves of far trees: blocks or wedges. In the world kit: `simple = true` for far pieces.
3. **Shadows off where nobody sees them.** `CastShadow = false` on everything smaller than a stud, on far decoration, on glass. `Shadows = false` on lamps, except the few that carry the mood. Below quality level 4 phones show no shadows at all: never hide something important in a shadow.
4. **Streams only near a player.** Switch a `ParticleEmitter` on when somebody is within 80 studs; for a hit or a reward use `Emit(12)` once.
5. **Solid or invisible.** Every half transparent layer paints the same pixels again. Transparency 0 or 1; one pane of glass, not five behind each other.
6. **Houses far away as one piece.** `Model.LevelOfDetail` = `SLIM` for buildings that never move (needs streaming and a published place).
7. **No collision for decoration.** `CanCollide`, `CanTouch` and `CanQuery` off for grass, papers, leaves; `CollisionFidelity` = `Box` for small meshes.
8. **Figures that only stand** get an `AnimationController` in place of a `Humanoid`.

## Streaming: the switch no script can flip

It stands in `default.project.json` of every new game of the kit:

```json
"Workspace": { "$properties": {
  "StreamingEnabled": true,
  "StreamOutBehavior": "Opportunistic",
  "StreamingIntegrityMode": "PauseOutsideLoadedArea"
} }
```

With streaming a far part does not exist on the player's device. So on the players' side: `WaitForChild(name, 5)` in place of a dot, listen to `CollectionService:GetInstanceAddedSignal(tag)` in place of one loop at the start, and set `Model.ModelStreamingMode` = `Atomic` for things that must arrive whole, such as a vehicle.

## Movement and messages

- Movement you only look at belongs to the players' side. A tween on the server sends every step to every player (rule `server-tween`).
- One loop for all coins, not one loop in each coin. A loop over 200 things every frame is fine, `GetDescendants()` every frame is not.
- What everybody may see lies in attributes and is sent once per change. Messages carry short ids, no tables with names.
- Positions of many moving things: `unreliable = true` in the list of messages, at most 20 a second, up to 900 bytes.
- What is made for a player ends with him: connections and tables too. `Trove` collects them, `Players.PlayerRemoving` empties the tables. Memory that only grows is the usual reason for a server that dies after hours.

## Measuring

| Where | How |
|---|---|
| Without Studio | `rbx check --only phone`; `rbx play` counts how long the scripts of the server take |
| In Studio | Shift F2 shows draw calls and triangles, the MicroProfiler (Ctrl Alt F6, Mac Command Option F6) what takes how long; in the Test tab a phone of the list and a network delay of 100 ms |
| On a phone | publish privately, play ten minutes on the oldest phone in the house, on the fullest place, not at the spawn. A picture that gets slower and slower means: the phone is hot |
| Live | Creator Hub, performance page: memory, frames per second by device, crashes. Above 2 to 3 of 100 sessions with a crash, look for the cause first |

A frame at 60 pictures a second has 16.67 ms for everything. Studio on a computer shows neither the memory nor the speed of a phone.
