import fs from 'node:fs';
import path from 'node:path';
import { tmpdir } from 'node:os';
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';

export const VERSION = fs.readFileSync(new URL('./VERSION', import.meta.url), 'utf8').trim();
export const STATE = '.ai/kit-install.json';
const remote = 'https://github.com/ShivangKPatel/ai-developer-kit.git';
export const userFiles = new Set(['AGENTS.md', 'CLAUDE.md', '.ai/project.md', '.claude/settings.json', '.codex/hooks.json']);
export const digest = data => createHash('sha256').update(data).digest('hex');
const stat = file => fs.lstatSync(file, { throwIfNoEntry: false });
const git = (cwd, args, input) => execFileSync('git', args, {
  cwd, input, timeout: 90000, env: { ...process.env, GIT_TERMINAL_PROMPT: '0' }
});

export function readState(root) {
  const file = path.join(root, STATE);
  if (stat(path.join(root, '.ai'))?.isSymbolicLink() || stat(file)?.isSymbolicLink())
    throw new Error('Unsafe installation record');
  if (!stat(file)) return;
  const state = JSON.parse(fs.readFileSync(file, 'utf8'));
  if (state?.format !== 'ai-kit/1' || !['team','personal'].includes(state.scope) ||
      !['claude','codex','both'].includes(state.tool) || typeof state.hooks !== 'boolean' ||
      !state.files || typeof state.files !== 'object' || Array.isArray(state.files) ||
      !/^\d+\.\d+\.\d+$/.test(state.version))
    throw new Error('Unrecognized installation record. Nothing written.');
  console.log('Installed:', state.version, state.scope, state.tool);
  return state;
}

export function fetchTemplates(planned) {
  const tmp = fs.mkdtempSync(path.join(tmpdir(), 'ai-kit-'));
  try {
    git(tmp, ['clone', '--quiet', '--no-checkout', '--depth=1', '--branch=main', remote, 'kit']);
    const folder = path.join(tmp, 'kit');
    const version = git(folder, ['show', 'HEAD:VERSION']).toString().trim();
    if (!/^\d+\.\d+\.\d+$/.test(version)) throw new Error('Invalid remote version');
    console.log('Fetched', version, git(folder, ['rev-parse', 'HEAD']).toString().trim());
    for (const name of planned.keys()) planned.set(name, git(folder, ['show', 'HEAD:project/' + name]));
    return version;
  } finally {
    fs.rmSync(tmp, { recursive: true, force: true });
  }
}

export function localOnly(root, names, apply = false) {
  if (!stat(path.join(root, '.git'))?.isDirectory())
    throw new Error('Personal mode needs a Git checkout root with a .git directory. Run git init in a new folder first.');
  const info = path.join(root, '.git/info'), exclude = path.join(info, 'exclude');
  if (stat(info)?.isSymbolicLink() || (stat(exclude) && !stat(exclude).isFile()))
    throw new Error('Unsafe Git exclusion file');
  if (git(root, ['ls-files', '-z', '--', ...names]).length)
    throw new Error('Personal files are already tracked by Git. Use a separate checkout.');
  const lines = new Set(stat(exclude) ? fs.readFileSync(exclude, 'utf8').split(/\r?\n/) : []);
  const missing = names.map(n => '/' + n).filter(n => !lines.has(n));
  if (missing.length && apply) {
    fs.mkdirSync(info, { recursive: true });
    fs.appendFileSync(exclude, '\n# AI Developer Kit - local only\n' + missing.join('\n') + '\n');
  }
  if (!missing.length || apply) {
    const paths = names.join('\0') + '\0';
    const ignored = new Set(git(root, ['check-ignore', '--stdin', '-z'], paths).toString().split('\0'));
    if (names.some(n => !ignored.has(n))) throw new Error('Git ignore rules expose personal files. Check .gitignore.');
  }
  return missing.length;
}
