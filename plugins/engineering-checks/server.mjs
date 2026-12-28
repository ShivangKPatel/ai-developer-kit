// Optional, read-only MCP stdio tool. Only accesses the packaged skills.
import fs from 'node:fs';
import {createInterface} from 'node:readline';

const base = new URL('./skills/', import.meta.url);
const skills = fs.readdirSync(base).filter(n => /^team-[a-z-]+$/.test(n)).sort();
const info = JSON.parse(fs.readFileSync(new URL('./.codex-plugin/plugin.json', import.meta.url)));
const tool = {name:'engineering_check',description:'Read one packaged checklist by name. No commands or network access.',
  inputSchema:{type:'object',properties:{skill:{type:'string',enum:skills}},required:['skill'],additionalProperties:false}};
function reply(id, data) {
  process.stdout.write(JSON.stringify({jsonrpc:'2.0',id,...data})+'\n');
}
for await (const line of createInterface({input:process.stdin})) {
  let request;
  try { request = JSON.parse(line); }
  catch { reply(null,{error:{code:-32700,message:'Parse error'}}); continue; }
  if (!request || request.jsonrpc !== '2.0' || typeof request.method !== 'string') {
    reply(null,{error:{code:-32600,message:'Invalid request'}}); continue;
  }
  const {id,method,params} = request;
  if (id === undefined) continue;
  if (method === 'initialize') reply(id,{result:{protocolVersion:'2025-06-18',capabilities:{tools:{}},
    serverInfo:{name:info.name,version:info.version}}});
  else if (method === 'ping') reply(id,{result:{}});
  else if (method === 'tools/list') reply(id,{result:{tools:[tool]}});
  else if (method === 'tools/call') {
    const key = params?.arguments?.skill;
    if (params?.name !== tool.name || !skills.includes(key)) {
      reply(id,{error:{code:-32602,message:'Unknown checklist'}}); continue;
    }
    const text = fs.readFileSync(new URL(key+'/SKILL.md',base),'utf8');
    reply(id,{result:{content:[{type:'text',text}]}});
  } else reply(id,{error:{code:-32601,message:'Unknown method'}});
}
