import { createHash } from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { homedir } from 'node:os';
import { fileURLToPath } from 'node:url';
import { parseArgs } from 'node:util';

const usage = 'node install.mjs <claude|codex|both> <repository> [--apply | --check] [--instructions PATH] [--no-hooks]';
const source = fileURLToPath(new URL('./project', import.meta.url));

const rules = JSON.parse(fs.readFileSync(new URL('./discovery.json', import.meta.url), 'utf8'));
const stat = file => fs.lstatSync(file, { throwIfNoEntry: false });

function discover(root, dir = '') {
  for (const item of fs.readdirSync(path.join(root, dir), { withFileTypes: true })) {
    const name = item.name;
    const rel = dir ? dir + '/' + name : name;
    if (item.isDirectory() && !rules.skip.includes(name)) discover(root, rel);
    if (!item.isFile()) continue;
    if (rules.notes.includes(name.toLowerCase()) || rel.toLowerCase() === '.ai/project.md'
        || rel.toLowerCase().endsWith('docs/architecture.md')) console.log('notes', rel);
    if (Object.hasOwn(rules.markers, name)) console.log('hint', rel, rules.markers[name]);
    const file = path.join(root, rel);
    if (name !== 'package.json' || fs.statSync(file).size > 2000000) continue;
    let manifest;
    try {
      manifest = JSON.parse(fs.readFileSync(file, 'utf8'));
    } catch (error) {
      if (!(error instanceof SyntaxError)) throw error;
      console.log('Cannot parse', rel);
      continue;
    }
    if (!manifest || typeof manifest !== 'object' || Array.isArray(manifest)) continue;
    const deps = { ...manifest.dependencies, ...manifest.devDependencies };
    console.log('hint', rel, 'Node.js', ...rules.packages.filter(p => Object.hasOwn(deps, p)).sort());
    for (const key of Object.keys(manifest.scripts ?? {}).sort()) {
      if (/^(check|lint|build|typecheck)$|^test(:|$)/.test(key))
        console.log('script', rel, JSON.stringify(key));
    }
  }
}

function validateNote(root, name) {
  if (typeof name !== 'string' || !name.toLowerCase().endsWith('.md')
      || name.split('/').some(part => ['', '.', '..'].includes(part))
      || /[\\:\x00-\x1f]/.test(name))
    throw new Error('Expected a relative Markdown path using forward slashes');
  let current = root;
  for (const part of name.split('/')) {
    current = path.join(current, part);
    if (stat(current)?.isSymbolicLink()) throw new Error('Linked instruction path: ' + name);
  }
  if (!stat(current)?.isFile()) throw new Error('Missing instruction file: ' + name);
  console.log('custom notes', name);
}

function main() {
  const { values, positionals } = parseArgs({
    allowPositionals: true,
    options: {
      check: { type: 'boolean' },
      instructions: { type: 'string', multiple: true },
      apply: { type: 'boolean' },
      'no-hooks': { type: 'boolean' },
      help: { type: 'boolean', short: 'h' }
    }
  });
  if (values.help) return console.log(usage, '\nPreview by default. Use --apply to add files.');
  const [tool, repo] = positionals;
  if ((values.apply && values.check) || positionals.length !== 2 || !repo || !['claude', 'codex', 'both'].includes(tool))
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
  discover(root);
  const planned = new Map();
  function collect(name) {
    if (path.basename(name) === '.DS_Store') return;
    if (values['no-hooks'] && ['.claude/settings.json', '.codex/hooks.json'].includes(name)) return;
    const from = path.join(source, name);
    const input = fs.lstatSync(from);
    if (input.isSymbolicLink()) throw new Error('Unexpected template link ' + name);
    if (input.isDirectory()) {
      for (const child of fs.readdirSync(from).sort()) collect(name + '/' + child);
    } else if (input.isFile()) planned.set(name, fs.readFileSync(from));
  }
  for (const entry of entries.sort()) collect(entry);

  const registry = path.join(root, '.ai/team-sources');
  if (stat(path.join(root, '.ai'))?.isSymbolicLink() || stat(registry)?.isSymbolicLink())
    throw new Error('Unsafe context directory');
  if (stat(registry)) {
    for (const entry of fs.readdirSync(registry).filter(file => file.endsWith('.json'))) {
      const file = path.join(registry, entry);
      if (!stat(file)?.isFile()) throw new Error('Invalid source registration');
      validateNote(root, JSON.parse(fs.readFileSync(file, 'utf8')));
    }
  }
  for (const name of values.instructions ?? []) {
    validateNote(root, name);
    const key = createHash('sha256').update(name).digest('hex');
    planned.set('.ai/team-sources/' + key + '.json', Buffer.from(JSON.stringify(name) + '\n'));
  }

  const pending = [];
  let review = false;
  for (const [name, data] of planned) {
    let parent = root;
    for (const part of name.split('/').slice(0, -1)) {
      parent = path.join(parent, part);
      const folder = stat(parent);
      if (folder && !folder.isDirectory()) throw new Error('Unsafe destination ' + name);
    }
    const to = path.join(root, name);
    const existing = stat(to);
    if (!existing) {
      pending.push({ to, data });
      console.log('+', name);
    } else if (!existing.isFile()) throw new Error('Unsafe destination ' + name);
    else if (!data.equals(fs.readFileSync(to))) {
      if (name.startsWith('.ai/team-sources/')) throw new Error('Conflicting source registration ' + name);
      console.log('preserve', name);
      if (name.includes('/skills/') || name.includes('/agents/') || name === '.ai/team-context.md')
        review = true;
    }
  }
  if (review) console.log('Review preserved skills, agents or context for compatibility with .ai/team-context.md.');
  if (values.check) {
    console.log(pending.length, 'missing files');
    process.exitCode = pending.length || review ? 1 : 0;
    return;
  }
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
