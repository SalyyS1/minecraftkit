#!/usr/bin/env node
import { runCli } from "../lib/cli.js";

// Setup asks questions and therefore answers later; every other command answers at once.
process.exitCode = await runCli(process.argv.slice(2));
