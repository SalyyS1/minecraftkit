#!/usr/bin/env node
// Old words only in this file: an old Node has to be able to read it, so that it can say what is wrong.
var major = Number(process.versions.node.split(".")[0]);
if (major < 18) {
  console.error("RBXKit needs Node 18 or newer. This computer has " + process.versions.node + ". Install the LTS version from https://nodejs.org and run the same command again.");
  process.exitCode = 1;
} else {
  import("../lib/main.mjs").then(function (main) { return main.run(process.argv.slice(2)); }).then(function (code) { process.exitCode = code; });
}
