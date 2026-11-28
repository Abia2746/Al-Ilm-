export const studySkills = [
  {
    name: 'Guided study',
    instructions:
      'Tutor me one question at a time. First ask what I already know. After I answer, identify one specific gap and offer one hint before showing a worked answer. Use the conversation so far.',
  },
  {
    name: 'Essay feedback',
    instructions:
      'Read my question, answer and any supplied marking criteria. Identify the argument, quote one concrete strength and one gap in my wording, then suggest one revision. Distinguish provided criteria from your own suggestions. Avoid inventing marks.',
  },
];
export function projectSkills(project) {
  return [...studySkills, ...(project.skills || [])];
}
export function validSkill(skill) {
  return (
    !!skill &&
    typeof skill.name === 'string' &&
    !!skill.name.trim() &&
    skill.name.length <= 80 &&
    typeof skill.instructions === 'string' &&
    !!skill.instructions.trim() &&
    skill.instructions.length <= 4000
  );
}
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

// Merge a validated local backup as new projects, preserving existing projects.
export function restoreProjects(raw, validateBlocks) {
  if (typeof raw !== 'string' || raw.length > 6000000) throw Error('Backup exceeds 6 MB.');
  const root = JSON.parse(raw);
  const imported = loadWorkspace({
    getItem: (k) =>
      k === storageKey && root.projects ? raw : k === 'alilm-v1' && !root.projects ? raw : null,
  });
  function requireValue(ok) {
    if (!ok) throw Error('Invalid workspace backup.');
  }
  const string = (x) => typeof x === 'string',
    number = (x) => Number.isFinite(x);
  requireValue(root.projects || (Array.isArray(root.notes) && Array.isArray(root.cards)));
  function safeResearchURL(value) {
    if (!string(value) || value.length > 500 || /[\s\\]/.test(value)) return false;
    try { const u = new URL(value); return u.protocol === 'https:' && !!u.hostname && !u.username && !u.password && !u.port; } catch { return false; }
  }
  function conversation(chat) {
    requireValue(Array.isArray(chat));
    for (const m of chat) {
      if (m.role === 'assistant') {
        requireValue(string(m.model));
        validateBlocks({ blocks: m.blocks });
        if (m.toolSources !== undefined) requireValue(Array.isArray(m.toolSources) && m.toolSources.length <= 4 && m.toolSources.every(h => h && string(h.title) && h.title.length <= 300 && string(h.quote) && h.quote.length <= 800 && safeResearchURL(h.url) && (h.provider === undefined || (string(h.provider) && h.provider.length <= 60)) && (h.date === undefined || (string(h.date) && h.date.length <= 40))));
        if (m.websiteLinks !== undefined) requireValue(Array.isArray(m.websiteLinks) && m.websiteLinks.length <= 20 && m.websiteLinks.every(h => h && string(h.title) && h.title.length <= 300 && safeResearchURL(h.url)));
        if (m.paperPairs !== undefined) requireValue(Array.isArray(m.paperPairs) && m.paperPairs.length <= 12 && m.paperPairs.every(h => h && string(h.key) && string(h.subject) && string(h.code) && string(h.session) && string(h.year) && safeResearchURL(h.paper) && safeResearchURL(h.scheme)));
        if (m.artifactId !== undefined) requireValue(string(m.artifactId) && /^[a-f0-9-]{36}$/.test(m.artifactId));
      } else {
        requireValue(m.role === 'user' && string(m.content));
        if (m.excerpt !== undefined) requireValue(string(m.excerpt) && m.excerpt.length <= 12000);
        if (m.memoryHits !== undefined)
          requireValue(
            Array.isArray(m.memoryHits) &&
              m.memoryHits.length <= 3 &&
              m.memoryHits.every((h) => h && string(h.title) && string(h.quote)),
          );
      }
    }
    requireValue(!chat.length || chat[0].role === 'user');
  }
  for (const p of imported.projects) {
    if (p.workRuns !== undefined)
      requireValue(
        Array.isArray(p.workRuns) &&
          p.workRuns.every(
            (j) =>
              j &&
              string(j.id) &&
              string(j.goal) &&
              j.goal.length <= 300 &&
              typeof j.memory === 'boolean' &&
              typeof j.online === 'boolean' &&
              Number.isInteger(j.stage) &&
              j.stage >= 0 &&
              j.stage <= 3 &&
              Array.isArray(j.failed) &&
              j.failed.every(string) &&
              Array.isArray(j.hits) &&
              j.hits.every(
                (h) =>
                  h &&
                  string(h.title) &&
                  string(h.quote) &&
                  Number.isInteger(h.line) &&
                  (!h.url || /^https:\/\//.test(h.url)),
              ) &&
              string(j.error),
          ),
      );
    if (p.skills !== undefined)
      requireValue(
        Array.isArray(p.skills) &&
          p.skills.every(validSkill) &&
          new Set(projectSkills(p).map((s) => s.name.toLowerCase())).size ===
            projectSkills(p).length,
      );
    if (p.pages !== undefined) {
      const validPage = (page) => page && string(page.title) && string(page.body);
      requireValue(
        Array.isArray(p.pages) &&
          p.pages.every(
            (page) =>
              validPage(page) &&
              Array.isArray(page.history) &&
              page.history.length <= 20 &&
              page.history.every(validPage),
          ),
      );
    }
    requireValue(p.notes.every(string));
    requireValue(
      p.cards.every((c) => string(c.q) && string(c.a) && number(c.known) && number(c.missed)),
    );
    requireValue(
      p.sources.every(
        (s) =>
          string(s.title) &&
          string(s.text) &&
          (!s.url ||
            /^https:\/\/en\.wikipedia\.org\/w\/index\.php\?oldid=\d+$/.test(s.url) ||
            /^https:\/\/doi\.org\/10\.\d{4,9}\/[^\s?#\\]{1,660}$/i.test(s.url)),
      ),
    );
    requireValue(
      p.papers.every(
        (s) =>
          string(s.title) &&
          string(s.year) &&
          Array.isArray(s.rows) &&
          s.rows.every(
            (r) =>
              string(r.id) && string(r.topic) && string(r.text) && (!r.scheme || string(r.scheme)),
          ),
      ),
    );
    requireValue(
      p.tasks.every(
        (t) =>
          string(t.id) &&
          /^[a-z0-9-]+$/i.test(t.id) &&
          string(t.name) &&
          number(t.time) &&
          t.time >= 0,
      ),
    );
    conversation(p.chat);
    if (p.threads) {
      requireValue(Array.isArray(p.threads));
      for (const t of p.threads) {
        requireValue(string(t.title));
        conversation(t.chat);
      }
    }
    if (p.jobs)
      requireValue(
        Array.isArray(p.jobs) &&
          p.jobs.every((j) => /^[a-zA-Z0-9_-]+$/.test(j.ticket) && number(j.time)),
      );
  }
  return imported.projects;
}
