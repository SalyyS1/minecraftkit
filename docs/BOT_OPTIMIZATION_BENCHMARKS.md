# Memory use of test bots

Measured on Linux against Paper 1.21.11. Plan with the rounded numbers.

| Kind of player | Memory each | Use it for |
|---|---:|---|
| Protocol probe in Python (`mc_bot_play_command_probe`) | about 20 MB | Can a player log in, does a command answer |
| Headless bot in Node (`mc_bot_run_stages`, `bot/`) | 126 to 154 MB measured, plan 160 MB | Movement, chat, menus, sidebars, load with many players |
| Real client without a screen (Xvfb, software rendering) | about 2 GB, plus several CPU cores | Pictures of shaders, resource packs and models |

Ten headless bots therefore need about 1.6 GB, next to the server itself.

```bash
npx minecraftkit bot-plan --bots 10 --ram 8
```

`bot/pool-runner.mjs` stops the run when `BOT_MAX_RAM_MB` is reached, so a test cannot take the whole machine down. It reads the memory of the running bots twice a second on Linux and macOS; on Windows it can only compare the totals after the run.
