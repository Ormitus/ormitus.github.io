#!/usr/bin/env node
// Runs on every message sent in Claude Code. Prints instructions that are added to
// Claude's context, so the message is upgraded into an expert brief before work starts.
// Start a message with "!!" to skip the upgrade for that message.
const fs = require("fs");
const path = require("path");

const LIB = path.join(__dirname, "library");
const MAX_PLAYBOOKS = 2;

function read(file) {
  try { return fs.readFileSync(file, "utf8"); } catch (e) { return ""; }
}

function loadPlaybooks() {
  let files = [];
  try { files = fs.readdirSync(LIB).filter(f => f.endsWith(".md") && f !== "core.md"); } catch (e) {}
  return files.map(f => {
    const text = read(path.join(LIB, f));
    const m = text.match(/^keywords:\s*(.+)$/m);
    const keywords = m ? m[1].split(",").map(k => k.trim().toLowerCase()).filter(Boolean) : [];
    const body = text.replace(/^keywords:.*\n?/m, "").trim();
    return { name: f.replace(/\.md$/, ""), keywords, body };
  });
}

function main(raw) {
  let prompt = "";
  try { prompt = String(JSON.parse(raw).prompt || ""); } catch (e) { return; }
  const text = prompt.trim();

  // Leave these alone: opt-outs, slash commands, and short replies such as "yes" or "continue".
  if (!text || text.startsWith("!!") || text.startsWith("/")) return;
  if (text.length < 25 || text.split(/\s+/).length < 5) return;

  const lower = text.toLowerCase();
  const books = loadPlaybooks();
  const scored = books
    .map(b => ({ b, score: b.keywords.filter(k => lower.includes(k)).length }))
    .filter(x => x.score > 0)
    .sort((a, b) => b.score - a.score)
    .slice(0, MAX_PLAYBOOKS)
    .map(x => x.b);

  const out = [];
  out.push("<prompt-system>");
  out.push(read(path.join(LIB, "core.md")).trim());
  for (const b of scored) out.push("\n<playbook name=\"" + b.name + "\">\n" + b.body + "\n</playbook>");
  const rest = books.filter(b => !scored.includes(b)).map(b => b.name);
  if (rest.length) {
    out.push("\nOther playbooks, in .claude/prompt-system/library/ (read one if it fits this request better): " + rest.join(", ") + ".");
  }
  out.push("</prompt-system>");
  process.stdout.write(out.join("\n") + "\n");
}

let input = "";
process.stdin.setEncoding("utf8");
process.stdin.on("data", c => { input += c; });
process.stdin.on("end", () => { try { main(input); } catch (e) {} process.exit(0); });
