// Local run ledger and A2A v1 text relay. Execute from the project root.
import fs from 'node:fs';
import http from 'node:http';
import { execFileSync } from 'node:child_process';
import { createHash, randomBytes, randomUUID } from 'node:crypto';
import { fileURLToPath } from 'node:url';

const [run, action, ...args] = process.argv.slice(2);
const folder = '.ai/runs/' + run;
const stateFile = folder + '/state.json';
const relay = folder + '/relay.json';
const sides = ['frontend', 'backend'];
const stat = f => fs.lstatSync(f, { throwIfNoEntry: false });
const valid = v => typeof v === 'string' && v.trim().length > 0 && [...v].length <= 8000;
function check(ok, reason) { if (!ok) throw new Error(reason); }
function read(file) {
  check(stat(file)?.isFile(), 'Missing or unsafe ' + file);
  return JSON.parse(fs.readFileSync(file, 'utf8'));
}
const flow = read(fileURLToPath(new URL('./flow.json', import.meta.url)));
function save(file, data) {
  const temp = folder + '/' + randomUUID() + '.tmp';
  fs.writeFileSync(temp, JSON.stringify(data, null, 2), { flag: 'wx', mode: 0o600 });
  fs.renameSync(temp, file);
}

function fingerprint() {
  const names = execFileSync('git', ['ls-files', '-co', '--exclude-standard', '-z'], {maxBuffer: 128 << 20});
  const hash = createHash('sha256');
  const files = [...new Set(names.toString().split('\0'))].filter(Boolean);
  const buffer = Buffer.alloc(65536);
  for (const name of files.sort((a,b) => Buffer.compare(Buffer.from(a), Buffer.from(b)))) {
    if (name.startsWith('.ai/runs/')) continue;
    hash.update(name + '\0');
    const file = stat(name);
    if (file?.isSymbolicLink()) hash.update('L' + fs.readlinkSync(name));
    else if (file?.isFile()) {
      hash.update(file.mode & 0o111 ? 'X' : 'F');
      const fd = fs.openSync(name, 'r');
      try {
        let count;
        while ((count = fs.readSync(fd, buffer, 0, buffer.length, null))) hash.update(buffer.subarray(0, count));
      } finally { fs.closeSync(fd); }
    } else hash.update('-');
    hash.update('\0');
  }
  return hash.digest('hex');
}

function summary(s) {
  const {id, round, phase, brief, plan, reports, revision} = s;
  return {id, round, phase, brief, plan, reports, revision,
    reason: s.reason ?? null, next: flow[phase].filter(r => !reports[r]), lastEvent: s.events.at(-1), messages: s.messages.length};
}

function update(op, inputs) {
  const lock = folder + '/writing';
  fs.mkdirSync(lock);
  try {
    let s;
    const [first, second] = ['ready','qa','approve','verify','integrate','rework','replan'].includes(op)
      ? inputs.slice(1) : inputs;
    if (op === 'start') {
      check(inputs.length === 1 && valid(first), 'Provide a quoted brief');
      s = {id:run, brief:first, phase:'planning', round:1, plan:null,
        reports:{}, revision:null, events:[], messages:[]};
      save(folder + '/plan.json', {questions:[], criteria:{AC1:''}, contract:'', frontend:'', backend:''});
    } else s = read(stateFile);
    if (['ready','qa','approve','verify','integrate','rework','replan'].includes(op)) {
      check(inputs[0] === String(s.round), 'Supply current round after action');
      inputs = inputs.slice(1);
    }
    const {phase, reports} = s;
    if (op === 'approve') {
      check(phase === 'planning' && inputs.length === 1 && valid(first), 'Need planning phase and approval reference');
      const plan = read(folder + '/plan.json');
      check(Array.isArray(plan.questions) && !plan.questions.length && ['contract', ...sides].every(k => valid(plan[k])),
        'Resolve questions and specify contract and both scopes');
      check(plan.criteria && typeof plan.criteria === 'object' && Object.keys(plan.criteria).length &&
        Object.entries(plan.criteria).every(([k,v]) => /^AC[1-9][0-9]*$/.test(k) && valid(v)),
        'Need AC1 etc. with observable outcomes');
      Object.assign(s, {plan, phase:'building'});
    } else if (op === 'ready' || op === 'qa') {
      const build = op === 'ready';
      check(phase === (build ? 'building' : 'qa'), 'Wrong phase');
      check(inputs.length === 2 && valid(second), 'Provide role and evidence');
      const role = 'team-' + first;
      check(flow[phase].includes(role) && !reports[role], 'Unexpected or duplicate role');
      if (!build) check(fingerprint() === s.revision, 'Candidate changed. Request rework.');
      reports[role] = second;
      if (flow[phase].every(r => reports[r])) s.phase = build ? 'integration' : 'verification';
    } else if (op === 'integrate') {
      check(phase === 'integration' && inputs.length === 1 && valid(first), 'Need both handoffs and integration evidence');
      reports['team-master'] = first;
      Object.assign(s, {phase:'qa', revision:fingerprint()});
    } else if (op === 'verify') {
      check(phase === 'verification' && inputs.length === 1, 'Both QA reports required');
      const evidence = JSON.parse(first);
      const ids = Object.keys(s.plan.criteria);
      check(evidence && Object.keys(evidence).length === ids.length && ids.every(id => valid(evidence[id])),
        'Map every approved criterion to evidence');
      check(fingerprint() === s.revision, 'Candidate changed. Request rework.');
      reports['team-planner'] = evidence;
      s.phase = 'human-review';
    } else if (op === 'rework' || op === 'replan') {
      check(s.plan && inputs.length === 1 && valid(first), 'Provide a reason after plan approval');
      Object.assign(s, {reason:first, phase:op === 'replan' ? 'planning' : 'building', reports:{}, revision:null, round:s.round+1});
      if (op === 'replan') s.plan = null;
    } else if (op === 'delivery') {
      check(first.contextId === run, 'Wrong run');
      const old = s.messages.find(m => m.messageId === first.messageId);
      if (old) {
        check(old.parts[0].text === first.parts[0].text && ['from','to','round'].every(k =>
          old.metadata[k] === first.metadata[k]), 'Message ID reused');
        return 'already delivered';
      }
      check(phase === 'building' && first.metadata.round === s.round, 'Wrong round or phase');
      check(!reports['team-' + first.metadata.to], 'Recipient signed off. Reopen work first.');
      s.messages.push(first);
      save(stateFile, s);
      return 'delivered';
    } else check(op === 'start', 'Unknown action');
    const event = {action:op, round:s.round, args:inputs, revision:s.revision};
    if (op === 'approve') event.plan = s.plan;
    s.events.push(event);
    save(stateFile, s);
    return summary(s);
  } finally { fs.rmdirSync(lock); }
}

function deliver({message}) {
  const {messageId, contextId, role, metadata, parts} = message;
  const {from, to, round} = metadata;
  check(role === 'ROLE_USER' && valid(messageId) && sides.includes(from) && sides.includes(to) && from !== to &&
    Array.isArray(parts) && parts.length === 1 && valid(parts[0].text), 'Invalid handoff');
  const result = update('delivery', [{messageId, contextId, role, metadata:{from, to, round}, parts:[{text:parts[0].text}]}]);
  return {message:{role:'ROLE_AGENT', messageId:randomUUID(), contextId:run, parts:[{text:result}]}};
}

function serve() {
  const token = randomBytes(32).toString('hex');
  const card = read(fileURLToPath(new URL('./agent-card.json', import.meta.url)));
  const server = http.createServer(async (req, res) => {
    function reply(code, body) {
      res.writeHead(code, {'Content-Type':req.method === 'GET' ? 'application/json' : 'application/a2a+json'});
      res.end(JSON.stringify(body));
    }
    if (req.method === 'GET' && req.url === '/.well-known/agent-card.json') return reply(200, card);
    if (req.method !== 'POST' || req.url !== '/message:send') return reply(404, {});
    if (req.headers.authorization !== 'Bearer ' + token) return reply(401, {error:'Unauthorized'});
    try {
      check(req.headers['a2a-version'] === '1.0', 'Version required');
      const chunks = [];
      let length = 0;
      for await (const chunk of req) {
        length += chunk.length;
        check(length <= 65536, 'Too large');
        chunks.push(chunk);
      }
      reply(200, deliver(JSON.parse(Buffer.concat(chunks).toString())));
    } catch { reply(400, {error:'Invalid handoff, busy run or stale phase'}); }
  });
  server.listen(0, '127.0.0.1', () => {
    const {port} = server.address();
    card.supportedInterfaces[0].url = 'http://127.0.0.1:' + port;
    save(relay, {port, token});
    console.log('Listening on 127.0.0.1', port);
  });
  for (const signal of ['SIGINT','SIGTERM']) process.once(signal, () => {
    if (stat(relay) && read(relay).token === token) fs.unlinkSync(relay);
    server.close();
  });
}

async function send(s, current, from, note) {
  check(current === String(s.round), 'Wrong round');
  check(sides.includes(from) && valid(note), 'Use send frontend|backend "text"');
  const {port, token} = read(relay);
  check(Number.isInteger(port) && port > 0 && port <= 65535, 'Invalid port');
  const message = {role:'ROLE_USER', messageId:randomUUID(), contextId:run,
    metadata:{from, to:sides[1 - sides.indexOf(from)], round:s.round}, parts:[{text:note}]};
  const response = await fetch('http://127.0.0.1:' + port + '/message:send', {
    method:'POST', redirect:'error', signal:AbortSignal.timeout(6000),
    headers:{'Content-Type':'application/a2a+json', 'A2A-Version':'1.0', Authorization:'Bearer ' + token},
    body:JSON.stringify({message})
  });
  check(response.ok, 'Relay rejected delivery. Check status and retry.');
  return response.json();
}

async function main() {
  check(run && /^[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}$/.test(run) && action, 'Use RUN ACTION');
  check(execFileSync('git', ['rev-parse', '--show-toplevel']).toString().trim() === process.cwd(), 'Use the Git root');
  for (const dir of ['.ai', '.ai/runs', folder]) check(!stat(dir)?.isSymbolicLink(), 'Unsafe run directory');
  execFileSync('git', ['check-ignore', '-q', stateFile]);
  if (action === 'start') {
    check(args.length === 1 && valid(args[0]), 'Provide a quoted brief');
    fs.mkdirSync(folder, {mode:0o700});
  }
  if (['status','serve','send','inbox','packet'].includes(action)) {
    const s = read(stateFile);
    if (action === 'serve') return serve();
    if (action === 'send') return send(s, ...args);
    if (action === 'inbox') {
      check(args.length === 1 && sides.includes(args[0]), 'Specify frontend or backend');
      return s.messages.filter(m => m.metadata.to === args[0] && m.metadata.round === s.round);
    }
    const result = summary(s);
    if (s.revision && fingerprint() !== s.revision) Object.assign(result, {phase:'stale',next:['rework']});
    if (action === 'packet') {
      check(args.length === 1 && result.next.includes(args[0]) && args[0].startsWith('team-'), 'Role is not pending');
      result.role = args[0];
      if (s.phase === 'building') result.reports = {};
      if (s.phase === 'qa') result.reports = Object.fromEntries(Object.entries(s.reports).filter(([k]) => !k.startsWith('team-qa')));
      delete result.lastEvent;
    }
    return result;
  }
  check(action !== 'delivery', 'Use the A2A endpoint');
  return update(action, args);
}
try {
  const result = await main();
  if (result) console.log(JSON.stringify(result, null, 2));
} catch (error) {
  console.error(error.message);
  process.exitCode = 1;
}
