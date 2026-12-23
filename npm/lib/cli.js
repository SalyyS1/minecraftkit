import { parseCliArguments, usage } from "./arguments.js";
import { DOCS_URL, packageMetadata, REPOSITORY_URL, ROUTES, SHOWCASE_URL } from "./constants.js";
import { collectDoctorReport, doctorExitCode, formatDoctor } from "./doctor.js";
import { runMcpCommand } from "./mcp.js";
import { runBundledInstaller } from "./powershell.js";
import { PROJECT_COMMANDS, runProjectCommand } from "./project.js";
import { runSetup } from "./setup.js";

function printCommands(json, output) {
  if (json) return output(JSON.stringify(ROUTES.map(([command, description]) => ({ command, description })), null, 2));
  output(ROUTES.map(([command, description]) => `${command.padEnd(12)} ${description}`).join("\n"));
}

export function buildBotPlan({ bots = 10, ramGb = 8, visual = false } = {}) {
  const count = Math.max(1, Math.min(25, bots));
  const hostGb = Math.max(2, Math.min(256, ramGb));
  const tier0Mb = count * 18;
  const tier1Mb = count * 160;
  const recommendedMb = visual ? 1400 + Math.max(0, count - 1) * 160 : tier1Mb;
  const desktopTabsMb = count * 2600;
  const budgetMb = Math.round(hostGb * 1024 * 0.65);
  const fitsLocal = recommendedMb <= budgetMb;
  const savingsPct = Number((((desktopTabsMb - recommendedMb) / desktopTabsMb) * 100).toFixed(1));
  return {
    bots: count,
    hostRamGb: hostGb,
    visualCapture: Boolean(visual),
    strategy: visual
      ? `hybrid-1-xvfb-plus-${Math.max(0, count - 1)}-protocol`
      : "tier1-headless-protocol",
    tier0WireProbeRamMb: tier0Mb,
    estimatedRamMb: recommendedMb,
    desktopTabsRamMb: desktopTabsMb,
    ramSavingsPercent: savingsPct,
    safeLocalBudgetMb: budgetMb,
    fitsLocalHost: fitsLocal,
    screenLockFree: true,
    cloudOffloadTarget: "oracle_free_arm64 ($0/mo, 24 GB RAM, 4 OCPU)",
    recommendation: fitsLocal
      ? "Run locally with zero screen/focus lock."
      : "Offload visual Docker/Xvfb container to cloud grid (oracle_free_arm64 or fly_io)."
  };
}

function printShowcase(metadata, json, output) {
  const payload = {
    name: metadata.name,
    version: metadata.version,
    mcpTools: 122,
    inlinePngCharts: 7,
    offlineLabEngines: 10,
    showcase: SHOWCASE_URL,
    docs: DOCS_URL,
    repository: REPOSITORY_URL
  };
  if (json) return output(JSON.stringify(payload, null, 2));
  output([
    `MCKit ${metadata.version}: examples, guides and tools`,
    `  Showcase : ${SHOWCASE_URL}`,
    `  Docs     : ${DOCS_URL}`,
    `  GitHub   : ${REPOSITORY_URL}`,
    `Quick MCP  : npx -y minecraftkit mcp --print-config`
  ].join("\n"));
}

export function runCli(
  argv,
  {
    output = console.log,
    error = console.error,
    runInstaller = runBundledInstaller,
    doctor = collectDoctorReport,
    runMcp = runMcpCommand,
    runProject = runProjectCommand,
    runSetupCommand = runSetup
  } = {}
) {
  let options;
  try { options = parseCliArguments(argv); } catch (caught) { error(`${caught.message}\n\n${usage()}`); return 2; }

  if (PROJECT_COMMANDS.includes(options.command)) return runProject(options, { output, error });
  if (options.command === "setup") return runSetupCommand(options, { output, error });
  const metadata = packageMetadata();
  if (options.command === "help") { output(usage()); return 0; }
  if (options.command === "version") { output(`${metadata.name} ${metadata.version}`); return 0; }
  // "wiki" is kept as an alias: the old wiki page now redirects to the docs page.
  if (options.command === "docs" || options.command === "wiki") { output(DOCS_URL); return 0; }
  if (options.command === "showcase") { printShowcase(metadata, options.json, output); return 0; }
  if (options.command === "bot-plan") {
    const plan = buildBotPlan({ bots: options.bots, ramGb: options.ramGb, visual: options.visual });
    if (options.json) {
      output(JSON.stringify(plan, null, 2));
    } else {
      output([
        `MCKit Anti-OOM Bot Plan (${plan.bots} bots on ${plan.hostRamGb} GB host)`,
        `  Strategy       : ${plan.strategy}`,
        `  Estimated RAM  : ${plan.estimatedRamMb} MB (vs ${plan.desktopTabsRamMb} MB desktop tabs — saves ${plan.ramSavingsPercent}%)`,
        `  Safe Budget    : ${plan.safeLocalBudgetMb} MB (${plan.fitsLocalHost ? "FITS LOCALLY" : "OFFLOAD TO CLOUD"})`,
        `  Screen Lock    : none (100% off-screen)`,
        `  Next Step      : ${plan.recommendation}`
      ].join("\n"));
    }
    return 0;
  }
  if (options.command === "commands") { printCommands(options.json, output); return 0; }
  if (options.command === "mcp") { return runMcp(options, { output, error }); }
  if (options.command === "doctor") {
    const report = doctor();
    output(options.json ? JSON.stringify(report, null, 2) : formatDoctor(report));
    return doctorExitCode(report);
  }

  output(`${options.dryRun ? "Planning" : "Installing"} MCKit ${metadata.version} for ${options.target} via the bundled verified bootstrap.`);
  const result = runInstaller({ ...options, kitVersion: metadata.version });
  if (result.error) error(result.error);
  return result.code;
}
