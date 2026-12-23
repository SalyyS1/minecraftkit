// For assistants: llms.txt says what is where, llms-full.txt holds the words of all English pages without their frame.
import { START } from "../scripts/lib/core/start.mjs";
import { CODE, GROUPS, plain, ROOT } from "./shell.mjs";

// Headings, lists and tables of a page as plain markdown.
export function markdown(html) {
  const text = html.replace(/<(script|style|svg|nav|button|form|canvas|iframe)\b[\s\S]*?<\/\1>/g, "").replace(/<a class="here"[\s\S]*?<\/a>/g, "").replace(/<pre[^>]*><code>([\s\S]*?)<\/code><\/pre>/g, (_, code) => `\n\`\`\`\n${code}\n\`\`\`\n`).replace(/<h([1-4])[^>]*>([\s\S]*?)<\/h\1>/g, (_, n, t) => `\n\n${"#".repeat(Number(n))} ${plain(t)}\n\n`).replace(/<tr[^>]*>([\s\S]*?)<\/tr>/g, (_, row) => `- ${[...row.matchAll(/<t[dh][^>]*>([\s\S]*?)<\/t[dh]>/g)].map((m) => plain(m[1])).filter(Boolean).join(" | ")}\n`).replace(/<a href="(https:[^"]+)"[^>]*>([\s\S]*?)<\/a>/g, (_, to, t) => `[${plain(t)}](${to})`).replace(/<summary[^>]*>([\s\S]*?)<\/summary>/g, (_, t) => `\n- ${plain(t)}\n`).replace(/<li[^>]*>/g, "\n- ").replace(/<\/(p|div|ul|ol|table|section|details|figure|dl)>/g, "\n");
  return text.replace(/<[^>]+>/g, " ").replace(/&amp;/g, "&").replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&quot;/g, '"').replace(/[ \t]+/g, " ").replace(/ *\n */g, "\n").replace(/^- *\n+(?=\S)/gm, "- ").replace(/\n{3,}/g, "\n\n").trim();
}
export function llms({ pages, lists, texts }) {
  const head = `# RBXKit ${lists.kit.version}

> A free kit with which an AI assistant builds a Roblox game together with a person who only talks: idea, world, code, screens, sound, tests, release. Independent, not affiliated with Roblox Corporation. Luau is a trademark of Roblox Corporation.

For an assistant that is asked to use it: \`${START}\` puts the kit beside you (Node 18 or newer). Then read SKILL.md of the skill "rbxkit"; it says which command and which guide belongs to which wish. The person types nothing but the first line. Facts about the platform carry their day; look at the page of Roblox before you rely on one. The kit never asks for a password, a cookie or a key in the chat, and publishes nothing without a clear yes.
`;
  return {
    "llms.txt": `${head}
${GROUPS.map((g) => `## ${g.title.en}\n\n${g.pages.map((id) => { const p = pages.find((q) => q.id === id); return `- [${p.title.en}](${ROOT}${id}/): ${p.say.en}`; }).join("\n")}`).join("\n\n")}

## Files

- [SKILL.md](${CODE.replace("/tree/", "/blob/")}/SKILL.md): the entry for assistants
- [All words of these pages](${ROOT}llms-full.txt)
- [Source](${CODE})
- Vietnamese: ${ROOT}vi/
`,
    "llms-full.txt": `${head}\n${pages.map((p) => `<!-- ${ROOT}${p.id ? `${p.id}/` : ""} -->\n\n${markdown(texts[p.id] ?? "")}`).join("\n\n")}\n`,
  };
}
