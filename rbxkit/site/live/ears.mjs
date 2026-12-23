// The sounds of the kit, made in the browser by its own synthesiser at the moment they are needed. Nothing is loaded.
import { render } from "../../scripts/lib/fx/recipes.mjs";

export class Ears {
  constructor(on = true) { this.on = on; this.kept = new Map(); this.playing = new Set(); }
  async play(id, { loop = false, loud = 0.7, long = 0 } = {}) {
    if (!this.on) return null; let sound; try { this.audio ??= new AudioContext(); if (this.audio.state === "suspended") this.audio.resume(); sound = this.kept.get(id) ?? this.make(id); } catch { return null; } // no sound card, or a name without a sound: then it stays quiet
    if (!sound) return null; const node = this.audio.createBufferSource(), gain = this.audio.createGain(); node.buffer = sound.buffer; node.loop = loop && sound.loop; gain.gain.value = loud; node.connect(gain).connect(this.audio.destination); node.start(); const one = { node, gain, id }; this.playing.add(one); node.onended = () => this.playing.delete(one); if (sound.loop && !loop) this.fade(one, long || 3); return one;
  }
  make(id) { const s = render(id, 0); if (!s) return null; const buffer = this.audio.createBuffer(s.right ? 2 : 1, s.left.length, s.rate); buffer.copyToChannel(s.left, 0); if (s.right) buffer.copyToChannel(s.right, 1); const kept = { buffer, loop: Boolean(s.loop) }; this.kept.set(id, kept); return kept; }
  fade(one, after = 0) { const t = this.audio.currentTime + after; one.gain.gain.setTargetAtTime(0, t, 0.12); one.node.stop(t + 0.7); }
  quiet() { for (const one of this.playing) this.fade(one); }
}
