export function fresh(name) {
  return {
    name,
    assistant: '',
    notes: [],
    cards: [],
    papers: [],
    sources: [],
    tasks: [],
    chat: [],
  };
}
export const storageKey = 'alilm-workspace-v2';
export function loadWorkspace(storage) {
  const raw = storage.getItem(storageKey);
  if (raw) {
    const data = JSON.parse(raw);
    if (
      !Array.isArray(data.projects) ||
      !Number.isInteger(data.selected) ||
      !data.projects[data.selected]
    )
      throw Error('Unreadable saved projects.');
    for (const p of data.projects) {
      if (
        typeof p.name !== 'string' ||
        typeof p.assistant !== 'string' ||
        ['notes', 'cards', 'papers', 'sources', 'tasks', 'chat'].some((k) => !Array.isArray(p[k]))
      )
        throw Error('Unreadable saved project.');
    }
    return data;
  }
  const legacy = JSON.parse(storage.getItem('alilm-v1') || '{}'),
    p = fresh('Personal');
  p.notes = legacy.notes || [];
  p.cards = legacy.cards || [];
  if (!Array.isArray(p.notes) || !Array.isArray(p.cards)) throw Error('Unreadable legacy data.');
  return { selected: 0, projects: [p] };
}
export function calendarEvent(task, now = Date.now()) {
  const stamp = (d) =>
    new Date(d)
      .toISOString()
      .replace(/[-:]/g, '')
      .replace(/\.\d{3}/, '');
  const escape = (s) =>
    s
      .replace(/\\/g, '\\\\')
      .replace(/\r\n|\r|\n/g, '\\n')
      .replace(/[,;]/g, (c) => '\\' + c);
  return (
    [
      'BEGIN:VCALENDAR',
      'VERSION:2.0',
      'PRODID:-//Al-Ilm//Workspace//EN',
      'BEGIN:VEVENT',
      'UID:' + task.id + '@al-ilm.local',
      'DTSTAMP:' + stamp(now),
      'DTSTART:' + stamp(task.time),
      'SUMMARY:' + escape(task.name),
      ...(['Daily', 'Weekly'].includes(task.repeat)
        ? ['RRULE:FREQ=' + task.repeat.toUpperCase()]
        : []),
      'BEGIN:VALARM',
      'TRIGGER:PT0M',
      'ACTION:DISPLAY',
      'DESCRIPTION:Task due',
      'END:VALARM',
      'END:VEVENT',
      'END:VCALENDAR',
    ].join('\r\n') + '\r\n'
  );
}

export function completeTask(task, now = Date.now()) {
  if (!task.done && ['Daily', 'Weekly'].includes(task.repeat)) {
    const date = new Date(task.time),
      step = task.repeat === 'Weekly' ? 7 : 1;
    // Preserve local time of day across daylight-saving changes.
    do {
      date.setDate(date.getDate() + step);
    } while (date.getTime() <= now);
    return { ...task, time: date.getTime(), done: false, alerted: false };
  }
  return { ...task, done: !task.done, alerted: false };
}
