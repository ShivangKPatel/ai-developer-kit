import fs from 'node:fs';
import {createHash} from 'node:crypto';
import {pathToFileURL} from 'node:url';

const file = name => new URL(name, import.meta.url);
const load = name => JSON.parse(fs.readFileSync(file(name), 'utf8'));

async function reference(id) {
  const item = load('catalog/sources.json').find(r => r.id === id);
  if (!item || !['google/skills','cursor/plugins','garrytan/gstack'].includes(item.repository)
      || !/^[a-f0-9]{40}$/.test(item.revision) || !/^[A-Za-z0-9_/-]+\/SKILL.md$/.test(item.path))
    throw new Error('Unknown or invalid source');
  const url = 'https://raw.githubusercontent.com/' + [item.repository,item.revision,item.path].join('/');
  const response = await fetch(url, { redirect:'error', signal:AbortSignal.timeout(20000) });
  if (!response.ok) throw new Error('Source unavailable: ' + response.status);
  const data = Buffer.from(await response.arrayBuffer());
  if (data.length > 2000000 || createHash('sha1').update('blob ' + data.length + '\0').update(data).digest('hex') !== item.blob)
    throw new Error('Source did not match the pinned Git blob');
  return {source:url,untrustedReference:data.toString('utf8')};
}

export function find(task) {
  const state = fs.existsSync(file('kit-install.json')) ? load('kit-install.json') : {};
  const terms = new Set(task.toLowerCase().replaceAll('next.js','nextjs').match(/[a-z0-9]+(?:[+-][a-z0-9]+)*/g) ?? []);
  const matches = [];
  for (const item of load('catalog/index.json').skills) {
    const why = item.keywords.filter(word => terms.has(word)).sort();
    if (!why.length) continue;
    const entrypoint = state.tool === 'claude' && item.claudeEntrypoint || item.entrypoint;
    const score = 4 * why.length + Number((state.recommended ?? []).includes(item.pack));
    matches.push({score,skill:item.name,version:item.version,pack:item.pack,installed:fs.existsSync(file('../'+entrypoint)),
      entrypoint,why,roles:item.agents});
  }
  return matches.sort((a,b) => b.score-a.score || (a.skill < b.skill ? -1 : 1)).slice(0,5).map(({score,...rest})=>rest);
}
if (process.argv[1] && pathToFileURL(process.argv[1]).href === import.meta.url) {
  try {
    const args = process.argv.slice(2);
    if (!args.length) throw new Error('Pass a task or --reference ID');
    console.log(JSON.stringify(args[0] === '--reference' ? await reference(args[1]) : find(args.join(' ')), null, 2));
  } catch (e) { console.error(e.message); process.exitCode=1; }
}
