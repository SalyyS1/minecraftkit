// What goes wrong in the first minute: planted once each, played by newcomers with real physics, found in the report.
import { engineTest } from "./play-engine.mjs";

engineTest("the first minute", ["clean", "a-screen-stops", "waits-for-ever", "covered-too-long", "cannot-move", "no-reward", "too-expensive", "empty-place", "window-at-the-start", "falls-at-the-start", "deadly-ground"]);
