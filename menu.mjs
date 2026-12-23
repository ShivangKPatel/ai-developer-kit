import { emitKeypressEvents } from 'node:readline';

const input = process.stdin, output = process.stdout;
export const tty = input.isTTY && output.isTTY && process.env.TERM !== 'dumb';

export async function menu(title, items, multi = false) {
  let index = 0;
  const marked = new Set();
  const keys = 'Up/Down  ' + (multi ? 'Space mark  A all  ' : '') + 'Enter choose  Q quit';
  function render() {
    const size = Math.max(1, Math.min((output.rows || 24) - 8, 14));
    const start = Math.max(0, Math.min(index - Math.floor(size / 2), items.length - size));
    const rows = ['AI DEVELOPER KIT    /    ' + title, '', keys, ''];
    for (let i = start; i < Math.min(items.length, start + size); i++) {
      const mark = multi ? (marked.has(i) ? '[x] ' : '[ ] ') : '';
      const label = items[i].replace(/[\x00-\x1f\x7f-\x9f]/g, '?');
      const row = ((i === index ? '> ' : '  ') + mark + label).slice(0, Math.max(8, (output.columns || 80) - 2));
      rows.push(i === index ? '\x1b[1;36m' + row + '\x1b[0m' : row);
    }
    rows.push('', (index + 1) + '/' + items.length + (multi ? '    ' + marked.size + ' selected' : ''));
    output.write('\x1b[H\x1b[2J' + rows.join('\n'));
  }
  const raw = input.isRaw;
  emitKeypressEvents(input);
  output.write('\x1b[?1049h\x1b[?25l');
  let handler;
  try {
    input.setRawMode(true);
    input.resume();
    render();
    return await new Promise((resolve, reject) => {
      handler = (_, key = {}) => {
        if (['escape', 'q'].includes(key.name) || (key.ctrl && key.name === 'c'))
          return reject(new Error('Cancelled. Nothing written.'));
        if (['up', 'left', 'k'].includes(key.name)) index = (index + items.length - 1) % items.length;
        if (['down', 'right', 'j'].includes(key.name)) index = (index + 1) % items.length;
        if (multi && key.name === 'space') {
          if (marked.has(index)) marked.delete(index);
          else marked.add(index);
        }
        if (multi && key.name === 'a') {
          if (marked.size === items.length) marked.clear();
          else items.forEach((_, i) => marked.add(i));
        }
        if (['return', 'enter'].includes(key.name)) {
          if (!multi) return resolve(index);
          if (marked.size) return resolve([...marked].sort((a, b) => a - b));
        }
        render();
      };
      input.on('keypress', handler);
    });
  } finally {
    if (handler) input.off('keypress', handler);
    input.setRawMode(Boolean(raw));
    input.pause();
    output.write('\x1b[0m\x1b[?25h\x1b[?1049l');
  }
}
