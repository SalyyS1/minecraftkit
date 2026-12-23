// Opens a file or an address with the program the person uses for it.
import { spawn } from "node:child_process";

export function openPath(ctx, path) {
  if (process.env.RBXKIT_NO_WINDOWS || process.env.CI) return false;
  // On Windows an address goes past cmd.exe, which would cut it at the first "&".
  const web = /^https:\/\//.test(path);
  const [program, args] = process.platform === "win32" ? (web ? ["rundll32.exe", ["url.dll,FileProtocolHandler", path]] : ["cmd.exe", ["/d", "/c", "start", "", path]]) : process.platform === "darwin" ? ["open", [path]] : ["xdg-open", [path]];
  try {
    const child = spawn(program, args, { detached: true, stdio: "ignore", windowsHide: true });
    child.on("error", () => {});
    child.unref();
    return true;
  } catch { return false; }
}
