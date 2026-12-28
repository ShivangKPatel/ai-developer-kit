#!/usr/bin/env node
import { tty, menu } from './menu.mjs';
import { VERSION, STATE, userFiles, digest, readState, fetchTemplates, localOnly } from './kit-state.mjs';
import { createInterface } from 'node:readline';
import { createHash } from 'node:crypto';
import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { homedir } from 'node:os';
import { fileURLToPath } from 'node:url';
import { parseArgs } from 'node:util';

const usage = 'node install.mjs <claude|codex|both> <repository> [--packs recommended|all|LIST] [--scope team|personal] [--apply | --check] [--instructions PATH|all|select] [--no-hooks]';
const source = fileURLToPath(new URL('./project', import.meta.url));

const rules = JSON.parse(fs.readFileSync(new URL('./discovery.json', import.meta.url), 'utf8'));
const stat = file => fs.lstatSync(file, { throwIfNoEntry: false });

function discover(root, candidates, signals, dir = '') {
  for (const item of fs.readdirSync(path.join(root, dir), { withFileTypes: true })) {
    const name = item.name;
    const rel = dir ? dir + '/' + name : name;
    if (item.isDirectory() && rel !== ".ai/runs" && !rules.skip.includes(name)) discover(root, candidates, signals, rel);
    if (!item.isFile()) continue;
    if (rel.toLowerCase().endsWith('.md') && rel !== '.ai/team-context.md' &&
        !['.ai/workflows/', '.ai/templates/', '.ai/devops/', '.claude/skills/', '.agents/skills/', '.claude/agents/']
          .some(prefix => rel.startsWith(prefix))) {
      const known = rules.notes.includes(name.toLowerCase()) || rel.toLowerCase() === '.ai/project.md'
        || rel.toLowerCase().split('/').slice(-2).join('/') === 'docs/architecture.md';
      if (['AGENTS.md', 'CLAUDE.md', '.ai/project.md'].includes(rel)
          && fs.readFileSync(path.join(root, rel)).equals(fs.readFileSync(path.join(source, rel)))) continue;
      candidates.set(rel, known);
      if (known) console.log('notes', rel);
    }
    signals.add(name);
    if (['requirements.txt','pyproject.toml'].includes(name) && fs.statSync(path.join(root,rel)).size <= 2000000)
      for (const word of fs.readFileSync(path.join(root,rel),'utf8').toLowerCase().match(/[a-z][a-z0-9_-]*/g) ?? []) signals.add(word);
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
    Object.keys(deps).forEach(key => signals.add(key));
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
  if (tty) {
    const reader = createInterface({ input: process.stdin, output: process.stdout });
    try {
      const text = await new Promise(resolve => {
        reader.once('SIGINT', () => resolve('q'));
        reader.once('close', () => resolve('q'));
        reader.question(prompt, resolve);
      });
      if (text.trim().toLowerCase() === 'q') throw new Error('Cancelled. Nothing written.');
      return text.trim();
    } finally {
      reader.close();
    }
  }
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
  console.log('AI Developer Kit', VERSION, '| Q to cancel');
  const action = tty ? await menu('Start', ['Install or configure', 'Update from GitHub', 'Check installation', 'Show installed version', 'Configure Cloud Ops project memory']) : 0;
  let scope = 'team';
  const tools = new Map([['1', 'claude'], ['2', 'codex'], ['3', 'both']]);
  let tool;
  if (tty && !action) {
    scope = ['team', 'personal'][await menu('Sharing', ['Team | share through Git', 'Personal | exclude new files locally'])];
    tool = ['claude', 'codex', 'both'][await menu('Coding assistant', ['Claude Code', 'Codex', 'Both'])];
  } else if (!tty) {
    const sharing = (await ask('Sharing: 1 Team, 2 Personal [1]: ')).toLowerCase();
    if (!['', '1', '2', 'team', 'personal'].includes(sharing)) throw new Error('Choose team or personal.');
    scope = ['2', 'personal'].includes(sharing) ? 'personal' : 'team';
  }
  if (!tty) for (;;) {
    const choice = (await ask('1. Choose 1 Claude Code, 2 Codex or 3 Both: ')).toLowerCase();
    tool = tools.get(choice) ?? choice;
    if (['claude', 'codex', 'both'].includes(tool)) break;
    console.log('Choose 1, 2 or 3.');
  }
  for (;;) {
    const folder = (await ask('Project folder (path to existing repository): ')).replace(/^["']|["']$/g, '');
    const target = folder === '~' || folder.startsWith('~/') ? path.join(homedir(), folder.slice(2)) : folder;
    if (target && fs.statSync(target, { throwIfNoEntry: false })?.isDirectory()) return [tool, folder, scope, action];
    console.log('Enter an existing folder.');
  }
}

async function choose(mode, candidates) {
  const ordered = [...candidates.keys()].sort((a, b) =>
    Number(candidates.get(b)) - Number(candidates.get(a)) || compare(a, b));
  if (!ordered.length) throw new Error('No Markdown files found. Omit the selection option to install defaults.');
  if (mode === 'guided' && tty) {
    const options = ['Keep saved choices or automatic discovery', 'Select individual files'];
    if (ordered.some(name => candidates.get(name))) options.push('All recognized notes');
    const choice = await menu('Project instructions', options);
    if (!choice) return null;
    if (choice === 1) {
      const selected = await menu('Choose notes', ordered.map(n => (candidates.get(n) ? '* ' : '  ') + n), true);
      return selected.map(i => ordered[i]).sort(compare);
    }
    mode = 'all';
  }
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

async function selectPacks(values, state, configure, signals) {
  const catalog = name => JSON.parse(fs.readFileSync(path.join(source, '.ai/catalog', name), 'utf8'));
  const packs = catalog('packs.json'), skills = catalog('index.json').skills;
  const recommended = Object.keys(packs).filter(n => n === 'core' ||
    [...packs[n].files, ...packs[n].packages].some(key => signals.has(key))).sort();
  console.log('Recommended packs:', recommended.join(', '));
  const saved = state?.packs ?? [];
  let requested = values.packs ?? (saved.length ? 'saved' : 'all');
  if (configure && tty) {
    const choices = ['Recommended | ' + recommended.join(', '), 'Choose packs', 'All packs', 'Core only'];
    if (saved.length) choices.unshift('Keep installed packs');
    const index = await menu('Skill packs', choices) - Number(saved.length > 0);
    requested = index < 0 ? 'saved' : ['recommended', 'custom', 'all', 'core'][index];
    if (requested === 'custom') {
      const names = Object.keys(packs).sort();
      const picks = await menu('Add packs | core always included',
        names.map(n => (recommended.includes(n) ? '* ' : '  ') + n), true);
      requested = picks.map(i => names[i]).join(',');
    }
  }
  const selected = new Set(['core', ...saved]);
  if (state && !saved.length) selected.add('cloud-ops');
  const extra = requested === 'all' ? Object.keys(packs) : requested === 'recommended' ?
    recommended : requested === 'saved' ? [] : requested.split(',');
  extra.forEach(n => selected.add(n));
  if ([...selected].some(n => !Object.hasOwn(packs,n)))
    throw new Error('Unknown pack. Choose from ' + Object.keys(packs).join(', '));
  console.log('Selected packs:', [...selected].sort().join(', '));
  const excluded = new Set(skills.filter(s => !selected.has(s.pack)).map(s => s.name));
  function include(name) {
    if (!selected.has('cloud-ops') && (name.startsWith('.ai/devops/') || name.includes('/ops-'))) return false;
    if (name.includes('/skills/')) return !excluded.has(name.split('/skills/')[1].split('/')[0]);
    if (name.startsWith('.ai/workflows/')) return !excluded.has('team-' + path.basename(name, '.md'));
    return true;
  }
  return { packs:[...selected].sort(), recommended, include };
}

async function main() {
  const { values, positionals } = parseArgs({
    allowPositionals: true,
    options: {
      packs: { type: 'string' },
      scope: { type: 'string' },
      version: { type: 'boolean' },
      update: { type: 'boolean' },
      'update-local': { type: 'boolean' },
      'setup-ops': { type: 'boolean' },
      check: { type: 'boolean' },
      instructions: { type: 'string', multiple: true },
      apply: { type: 'boolean' },
      'no-hooks': { type: 'boolean' },
      help: { type: 'boolean', short: 'h' }
    }
  });
  if (values.help) return console.log(usage, '\nRun without arguments for guided setup. Maintenance: --update PATH [--apply], --update-local PATH [--apply], --check PATH, --version [PATH].');
  const guided = process.argv.length === 2;
  if (values.version && !positionals.length) return console.log(VERSION);
  let [tool, repo, scope, action] = guided ? await guidedSetup() : positionals;
  if (action) values[['', 'update', 'check', 'version', 'setup-ops'][action]] = true;
  if (!guided && positionals.length === 1 && (values.check || values.version || values.update || values['update-local'] || values['setup-ops'])) {
    repo = tool;
    tool = undefined;
  }
  if ((values.apply && values.check) || ([values.check, values.update, values['update-local']].filter(Boolean).length > 1) || positionals.length > 2 || !repo)
    throw new Error(usage);
  const target = repo === '~' || repo.startsWith('~/') ? path.join(homedir(), repo.slice(2)) : repo;
  const root = fs.realpathSync(target);
  const rel = path.relative(fs.realpathSync(source), root);
  if (!fs.statSync(root).isDirectory() ||
      !(rel === '..' || rel.startsWith('..' + path.sep) || path.isAbsolute(rel)))
    throw new Error('Choose an existing repository outside the project template.');

  if (values['setup-ops']) {
    if (tool || values.apply || values.check || values.update || values['update-local'] || values.version)
      throw new Error('Use --setup-ops PATH on its own, after installing the kit.');
    const runner = path.join(source, '.ai/devops/ops.py');
    const installed = path.join(root, '.ai/devops/ops.py');
    if ([installed, path.dirname(installed), path.dirname(path.dirname(installed))].some(p => stat(p)?.isSymbolicLink())
        || !stat(installed)?.isFile() || !fs.readFileSync(installed).equals(fs.readFileSync(runner)))
      throw new Error('Install or update Cloud Ops to the reviewed kit version first.');
    const result = spawnSync(process.platform === 'win32' ? 'py' : 'python3',
      [...(process.platform === 'win32' ? ['-3'] : []), runner, 'setup'], { cwd: root, stdio: 'inherit' });
    if (result.error) throw result.error;
    process.exitCode = result.status ?? 1;
    return;
  }
  const state = readState(root);
  if (values.version) {
    console.log('Installer:', VERSION);
    if (!state) console.log('No recorded installation');
    return;
  }
  if (values.update || values['update-local'] || !tool) {
    if (!state || !(values.update || values['update-local'] || values.check)) throw new Error('Install or configure the project first to record its version.');
    tool = state.tool;
    values['no-hooks'] = !state.hooks;
  }
  scope = values.scope ?? (action ? state?.scope : scope) ?? state?.scope ?? 'team';
  if (!['team', 'personal'].includes(scope) || !['claude', 'codex', 'both'].includes(tool)) throw new Error(usage);
  if (state && scope !== state.scope) throw new Error('Scope differs from this installation. Use a separate checkout.');
  const configure = guided && !values.update && !values['update-local'] && !values.check;
  console.log('Scope:', scope, '| Tool:', tool);
  const entries = ['.ai', 'AGENTS.md'];
  if (tool !== 'codex') entries.push('.claude', 'CLAUDE.md');
  if (tool !== 'claude') entries.push('.agents', '.codex');
  const requests = values.instructions ?? [];
  const selectedModes = requests.filter(item => modes.has(item));
  if (selectedModes.length > 1) throw new Error('Choose one selection mode');
  const candidates = new Map();
  const signals = new Set();
  discover(root, candidates, signals);
  const {packs, recommended, include} = await selectPacks(values, state, configure, signals);
  if (configure) {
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
    } else if (input.isFile() && include(name)) planned.set(name, fs.readFileSync(from));
  }
  for (const entry of entries.sort()) collect(entry);
  // npm omits .gitignore files. Keep runs and project memory private in packaged installs.
  const ignored = {'.ai/runs/.gitignore': '/*/\n', '.ai/devops/memory/.gitignore': '/*.json\n/.case-*\n'};
  for (const [name, text] of Object.entries(ignored))
    if (include(name) && !planned.has(name)) planned.set(name, Buffer.from(text));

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
  if (configure) {
    values['no-hooks'] = tty ? (await menu('Startup reminder', ['Skip optional hook', 'Include reminder'])) === 0
      : !await confirm('Include the optional startup reminder hook?');
    if (values['no-hooks']) {
      planned.delete('.claude/settings.json');
      planned.delete('.codex/hooks.json');
    }
    console.log('Preview:', tool, 'in', root);
  }
  const version = values.update ? fetchTemplates(planned) : VERSION;
  for (const name of requests) {
    if (modes.has(name)) continue;
    validateNote(root, name);
    const key = createHash('sha256').update(name).digest('hex');
    planned.set('.ai/team-sources/' + key + '.json', Buffer.from(JSON.stringify(name) + '\n'));
  }

  const previous = state?.files ?? {}, hashes = { ...previous };
  const owned = new Set(state?.local ?? []);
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
      hashes[name] = digest(data);
      pending.push({ to, data });
      console.log('+', name);
    } else if (!existing.isFile()) throw new Error('Unsafe destination ' + name);
    else {
      const original = fs.readFileSync(to);
      if (values.check && Object.hasOwn(previous, name)) {
        if (previous[name] !== digest(original)) {
          console.log('Local change:', name);
          if (!userFiles.has(name)) review = true;
        }
        continue;
      }
      if (data.equals(original)) {
        hashes[name] = digest(data);
        continue;
      }
      if ((values.update || values['update-local']) && !userFiles.has(name) && previous[name] === digest(original)) {
        console.log('update', name);
        hashes[name] = digest(data);
        pending.push({ to, data, replace: true });
        continue;
      }
      if (values['update-local'] && (name.startsWith('.ai/devops/') || name === '.ai/workflows/ops-team.md' || name.includes('/ops-')))
        throw new Error('Customized or unrecorded Cloud Ops file; review before upgrading: ' + name);
      if (name === '.ai/team-context.md' && selectedModes.length &&
          createHash('sha256').update(fs.readFileSync(to)).digest('hex') === rules.previousContextSha256) {
        hashes[name] = digest(data);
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
  if (change) pending.push({ to: path.join(root, selectionFile), data: change, replace: Boolean(stat(path.join(root, selectionFile))) });
  if (scope === 'personal') {
    for (const { to } of pending) {
      const name = path.relative(root, to).split(path.sep).join('/');
      if (stat(to) && !owned.has(name)) throw new Error('Personal mode cannot change existing ' + name);
      owned.add(name);
    }
    owned.add(STATE);
    for (const name of owned) {
      const template = typeof name === 'string' && /^[.a-zA-Z0-9_/-]+$/.test(name)
        && !name.split('/').includes('..') && stat(path.join(source, name))?.isFile();
      if (!template && !planned.has(name) && ![STATE, selectionFile].includes(name) && !/^\.ai\/team-sources\/[0-9a-f]{64}\.json$/.test(name))
        throw new Error('Check the personal installation with its original tools and hooks.');
    }
  }
  const local = [...owned].sort(compare);
  const exclusions = scope === 'personal' ? localOnly(root, local) : 0;
  if (exclusions) console.log('Local Git exclusions to add:', exclusions);
  if (values.check) {
    if (state?.selection && !stat(path.join(root, selectionFile))) {
      console.log('Missing saved selection:', selectionFile);
      review = true;
    }
    for (const name of Object.keys(previous)) {
      if (/^\.ai\/team-sources\/[0-9a-f]{64}\.json$/.test(name) && !stat(path.join(root, name))?.isFile()) {
        console.log('Missing registration:', name);
        review = true;
      }
    }
    if (!state) console.log('No version record. Rerun setup.');
    console.log(pending.length, 'missing files');
    process.exitCode = pending.length || review || exclusions || !state ? 1 : 0;
    console.log(process.exitCode ? 'Needs review' : 'Health check passed');
    return;
  }
  if (state && !values.update && !values['update-local'] && state.version !== VERSION)
    throw new Error('Installer and project versions differ. Use Update or download a matching kit.');
  const record = { format: 'ai-kit/1', version, scope, tool, hooks: !values['no-hooks'],
    files: Object.fromEntries(Object.keys(hashes).sort(compare).map(k => [k, hashes[k]])), packs, recommended, local, selection: Boolean(change || stat(path.join(root, selectionFile))) };
  if (JSON.stringify(record) !== JSON.stringify(state)) {
    pending.push({ to: path.join(root, STATE), data: JSON.stringify(record, null, 2) + '\n', replace: Boolean(state) });
    console.log('record', STATE, version);
  }
  if (guided) {
    if (!pending.length && !exclusions) return console.log('No changes needed.');
    console.log('Preview:', root, scope, tool, '|', pending.length, 'file changes');
    if (tty) {
      await ask('Review the preview above. Press Enter to continue or Q to quit: ');
      values.apply = await menu('Confirm ' + scope + ' setup', ['Cancel without changes', 'Apply reviewed changes']) === 1;
    } else values.apply = await confirm('Apply these changes?');
    if (!values.apply) return console.log('Cancelled. Nothing written.');
  }
  if (values.apply) {
    if (scope === 'personal') localOnly(root, local, true);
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
  if (values.apply) console.log(scope === 'team' ? 'Review git status and commit the kit through a PR.'
    : 'Personal files excluded locally. Do not force-add them.');
  console.log(pending.length, values.apply ? 'files written' : 'file changes proposed. Use --apply to install.');
}
try { await main(); } catch (error) {
  console.error(error.message);
  process.exitCode = 1;
} finally {
  lines?.close();
  if (lines) process.stdin.pause();
}
