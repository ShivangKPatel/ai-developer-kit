import fs from 'node:fs';
import path from 'node:path';
import { homedir } from 'node:os';
import { fileURLToPath } from 'node:url';
import { parseArgs } from 'node:util';

const usage = 'node install.mjs <claude|codex|both> <repository> [--apply] [--no-hooks]';
const source = fileURLToPath(new URL('./project', import.meta.url));

function main() {
  const { values, positionals } = parseArgs({
    allowPositionals: true,
    options: {
      apply: { type: 'boolean' },
      'no-hooks': { type: 'boolean' },
      help: { type: 'boolean', short: 'h' }
    }
  });
  if (values.help) return console.log(usage, '\nPreview by default. Use --apply to add files.');
  const [tool, repo] = positionals;
  if (positionals.length !== 2 || !repo || !['claude', 'codex', 'both'].includes(tool))
    throw new Error(usage);
  const target = repo === '~' || repo.startsWith('~/') ? path.join(homedir(), repo.slice(2)) : repo;
  const root = fs.realpathSync(target);
  const rel = path.relative(fs.realpathSync(source), root);
  if (!fs.statSync(root).isDirectory() ||
      !(rel === '..' || rel.startsWith('..' + path.sep) || path.isAbsolute(rel)))
    throw new Error('Choose an existing repository outside the project template.');

  const entries = ['.ai', 'AGENTS.md'];
  if (tool !== 'codex') entries.push('.claude', 'CLAUDE.md');
  if (tool !== 'claude') entries.push('.agents', '.codex');
  const pending = [], issues = [];
  function inspect(name) {
    if (path.basename(name) === '.DS_Store') return;
    if (values['no-hooks'] && ['.claude/settings.json', '.codex/hooks.json'].includes(name)) return;
    const from = path.join(source, name), to = path.join(root, name);
    const input = fs.lstatSync(from);
    const existing = fs.lstatSync(to, { throwIfNoEntry: false });
    if (input.isSymbolicLink()) throw new Error('Unexpected template link ' + name);
    if (input.isDirectory()) {
      if (existing && !existing.isDirectory()) return issues.push(name);
      for (const child of fs.readdirSync(from).sort()) inspect(name + '/' + child);
    } else if (input.isFile()) {
      const data = fs.readFileSync(from);
      if (!existing) {
        pending.push({ to, data });
        console.log('+', name);
      } else if (!existing.isFile() || !data.equals(fs.readFileSync(to))) {
        issues.push(name);
      }
    }
  }
  for (const entry of entries.sort()) inspect(entry);
  if (issues.length) throw new Error('Nothing written. Review conflicting paths manually:\n' + issues.join('\n'));
  if (values.apply) {
    for (const { to, data } of pending) {
      fs.mkdirSync(path.dirname(to), { recursive: true });
      fs.writeFileSync(to, data, { flag: 'wx' });
    }
  }
  console.log(pending.length, values.apply ? 'files added' : 'new files proposed. Use --apply to install.');
}
try { main(); } catch (error) {
  console.error(error.message);
  process.exitCode = 1;
}
