# Tools

You do not have to know any tool or switch anything on. Say what you need, for example "my server is lagging" or "the textures are purple". The assistant finds the right tool of the kit and runs it. Before something changes your server or your files, it tells you what will happen and asks.

The list below is for the curious.

## For experts

Every tool can always be used. The MCP server lists a few of them directly to keep sessions light; the others are reached through `mc_find_tool` and `mc_run_tool`. Anything that changes a server, a world or existing files goes through `mc_run_change`, and the assistant asks you first. To list more directly, start it with `npx minecraftkit mcp --tools core,hosting` or `--tools all`, or set `MINECRAFTKIT_TOOLS`.
