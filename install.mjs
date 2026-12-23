import { createInterface } from 'node:readline';
import { createHash } from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { homedir } from 'node:os';
import { fileURLToPath } from 'node:url';
import { parseArgs } from 'node:util';

const usage = 'node install.mjs <claude|codex|both> <repository> [--apply | --check] [--instructions PATH|all|select] [--no-hooks]';
const source = fileURLToPath(new URL('./project', import.meta.url));

const rules = JSON.parse(fs.readFileSync(new URL('./discovery.json', import.meta.url), 'utf8'));
const stat = file => fs.lstatSync(file, { throwIfNoEntry: false });

function discover(root, candidates, dir = '') {
  for (const item of fs.readdirSync(path.join(root, dir), { withFileTypes: true })) {
    const name = item.name;
    const rel = dir ? dir + '/' + name : name;
    if (item.isDirectory() && !rules.skip.includes(name)) discover(root, candidates, rel);
    if (!item.isFile()) continue;
    if (rel.toLowerCase().endsWith('.md') && rel !== '.ai/team-context.md' &&
        !['.ai/workflows/', '.ai/templates/', '.claude/skills/', '.agents/skills/', '.claude/agents/']
          .some(prefix => rel.startsWith(prefix))) {
      const known = rules.notes.includes(name.toLowerCase()) || rel.toLowerCase() === '.ai/project.md'
        || rel.toLowerCase().split('/').slice(-2).join('/') === 'docs/architecture.md';
      if (['AGENTS.md', 'CLAUDE.md', '.ai/project.md'].includes(rel)
          && fs.readFileSync(path.join(root, rel)).equals(fs.readFileSync(path.join(source, rel)))) continue;
      candidates.set(rel, known);
      if (known) console.log('notes', rel);
    }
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

const selectionFile = '.ai/team-selection.json';
const modes = new Set(['all', 'select', 'custom']);
const compare = (a, b) => Buffer.compare(Buffer.from(a), Buffer.from(b));

let lines, answers;
async function ask(prompt) {
  if (!lines) {
    lines = createInterface({ input: process.stdin, terminal: false });
    answers = lines[Symbol.asyncIterator]();
  }
  process.stdout.write(prompt);
  const { value, done } = await answers.next();
  if (done || value.trim().toLowerCase() === 'q') throw new Error('Cancelled. Nothing written.');
  return value.trim();
}

async function confirm(prompt) {
  for (;;) {
    const answer = (await ask(prompt + ' [y/N] ')).toLowerCase();
    if (['', 'n', 'no', 'y', 'yes'].includes(answer)) return ['y', 'yes'].includes(answer);
    console.log('Enter y or n.');
  }
}

async function guidedSetup() {
  console.log('AI Developer Kit | Enter q to cancel');
  const tools = new Map([['1', 'claude'], ['2', 'codex'], ['3', 'both']]);
  let tool;
  for (;;) {
    const choice = (await ask('1. Choose 1 Claude Code, 2 Codex or 3 Both: ')).toLowerCase();
    tool = tools.get(choice) ?? choice;
    if (['claude', 'codex', 'both'].includes(tool)) break;
    console.log('Choose 1, 2 or 3.');
  }
  for (;;) {
    const folder = (await ask('2. Project folder (path to existing repository): ')).replace(/^["']|["']$/g, '');
    const target = folder === '~' || folder.startsWith('~/') ? path.join(homedir(), folder.slice(2)) : folder;
    if (target && fs.statSync(target, { throwIfNoEntry: false })?.isDirectory()) return [tool, folder];
    console.log('Enter an existing folder.');
  }
}

async function choose(mode, candidates) {
  const ordered = [...candidates.keys()].sort((a, b) =>
    Number(candidates.get(b)) - Number(candidates.get(a)) || compare(a, b));
  if (!ordered.length) throw new Error('No Markdown files found. Omit the selection option to install defaults.');
  if (mode !== 'all') {
    console.log('Select trusted instructions. * marks recognized notes.');
    ordered.forEach((name, i) => console.log(i + 1, candidates.get(name) ? '*' : '-', name));
    const answer = (await ask(mode === 'guided'
      ? '3. Type all for starred notes, numbers (1,3), or Enter for saved/default rules: '
      : 'Type all for starred notes, file numbers (1,3,5), or q to cancel: ')).toLowerCase();
    if (!answer && mode === 'guided') return null;
    if (!answer || answer === 'q') throw new Error('Selection cancelled. Nothing written.');
    if (answer !== 'all') {
      const chosen = new Set();
      for (const input of answer.split(',')) {
        const token = input.trim();
        if (!/^[0-9]+$/.test(token) || Number(token) < 1 || Number(token) > ordered.length)
          throw new Error('Invalid selection. Enter file numbers separated by commas.');
        chosen.add(ordered[Number(token) - 1]);
      }
      return [...chosen].sort(compare);
    }
  }
  const selected = ordered.filter(name => candidates.get(name));
  if (!selected.length) throw new Error('No recognized notes found. Try --instructions select.');
  return selected;
}

async function selection(root, mode, candidates, checking) {
  const file = path.join(root, selectionFile);
  const info = stat(file);
  if (info && !info.isFile()) throw new Error('Unsafe selection file');
  let existing;
  if (info) {
    existing = JSON.parse(fs.readFileSync(file, 'utf8'));
    if (existing?.format !== 'ai-developer-kit/v1' || Object.keys(existing).length !== 2 ||
        !Array.isArray(existing.paths) || !existing.paths.length || existing.paths.some(p => typeof p !== 'string'))
      throw new Error('Unrecognized selection file. Nothing written.');
  }
  if (!mode && !existing) return;
  const paths = (mode ? await choose(mode, candidates) : null) ?? existing?.paths;
  if (!paths) {
    console.log('Using automatic discovery.');
    return;
  }
  for (const name of paths) validateNote(root, name);
  if (JSON.stringify(paths) === JSON.stringify(existing?.paths)) return;
  if (checking) throw new Error('Selection differs from saved paths.');
  console.log(existing ? 'update' : '+', selectionFile);
  return JSON.stringify({ format: 'ai-developer-kit/v1', paths }, null, 2) + '\n';
}

async function main() {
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
  const guided = process.argv.length === 2;
  const [tool, repo] = guided ? await guidedSetup() : positionals;
  if ((values.apply && values.check) || (!guided && positionals.length !== 2) || !repo || !['claude', 'codex', 'both'].includes(tool))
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
  const requests = values.instructions ?? [];
  const selectedModes = requests.filter(item => modes.has(item));
  if (selectedModes.length > 1) throw new Error('Choose one selection mode');
  const candidates = new Map();
  discover(root, candidates);
  if (guided) {
    if (candidates.size) selectedModes.push('guided');
    else console.log('3. No Markdown files found. Using automatic discovery.');
  }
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
  const change = await selection(root, selectedModes[0], candidates, values.check);
  if (guided) {
    if (!await confirm('4. Include the optional startup reminder hook?')) {
      planned.delete('.claude/settings.json');
      planned.delete('.codex/hooks.json');
    }
    console.log('Preview:', tool, 'in', root);
  }
  for (const name of requests) {
    if (modes.has(name)) continue;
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
      if (name === '.ai/team-context.md' && selectedModes.length &&
          createHash('sha256').update(fs.readFileSync(to)).digest('hex') === rules.previousContextSha256) {
        console.log('update stock context', name);
        pending.push({ to, data, replace: true });
        continue;
      }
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
  if (change) pending.push({ to: path.join(root, selectionFile), data: change, replace: Boolean(stat(path.join(root, selectionFile))) });
  if (guided) {
    if (!pending.length) return console.log('No changes needed.');
    if (!await confirm('5. Apply ' + pending.length + ' file changes to ' + root + ' for ' + tool + '?'))
      return console.log('Cancelled. Nothing written.');
    values.apply = true;
  }
  if (values.apply) {
    for (const { to, data, replace } of pending) {
      fs.mkdirSync(path.dirname(to), { recursive: true });
      if (replace) {
        const temp = fs.mkdtempSync(path.join(path.dirname(to), '.selection-'));
        const file = path.join(temp, 'paths.json');
        fs.writeFileSync(file, data, { flag: 'wx' });
        fs.renameSync(file, to);
        fs.rmdirSync(temp);
      } else fs.writeFileSync(to, data, { flag: 'wx' });
    }
  }
  console.log(pending.length, values.apply ? 'files written' : 'file changes proposed. Use --apply to install.');
}
try { await main(); } catch (error) {
  console.error(error.message);
  process.exitCode = 1;
} finally {
  lines?.close();
  if (lines) process.stdin.pause();
}
