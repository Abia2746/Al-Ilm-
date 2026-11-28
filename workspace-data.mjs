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
        if (m.toolSources !== undefined) requireValue(Array.isArray(m.toolSources) && m.toolSources.length <= 12 && m.toolSources.every(h => h && string(h.title) && h.title.length <= 300 && string(h.quote) && h.quote.length <= 800 && safeResearchURL(h.url) && (h.provider === undefined || (string(h.provider) && h.provider.length <= 60)) && (h.date === undefined || (string(h.date) && h.date.length <= 40))));
        if (m.websiteLinks !== undefined) requireValue(Array.isArray(m.websiteLinks) && m.websiteLinks.length <= 20 && m.websiteLinks.every(h => h && string(h.title) && h.title.length <= 300 && safeResearchURL(h.url)));
        if (m.paperPairs !== undefined) requireValue(Array.isArray(m.paperPairs) && m.paperPairs.length <= 12 && m.paperPairs.every(h => h && string(h.key) && string(h.subject) && string(h.code) && string(h.session) && string(h.year) && safeResearchURL(h.paper) && safeResearchURL(h.scheme)));
        if (m.dataReports !== undefined) requireValue(Array.isArray(m.dataReports) && m.dataReports.length<=4 && m.dataReports.every(d=>d && string(d.name) && d.name.length<=200 && Number.isInteger(d.rowCount) && d.rowCount>0 && d.rowCount<=10000 && Number.isInteger(d.numericCount) && d.numericCount>=0 && d.numericCount<=100 && typeof d.sampled==='boolean' && Array.isArray(d.series) && d.series.length<=12 && d.series.every(v=>string(v)&&v.length<=120) && Array.isArray(d.points) && d.points.length<=100 && d.points.every(p=>p && string(p.label) && p.label.length<=80 && Array.isArray(p.values) && p.values.length===d.series.length && p.values.every(v=>v===null||number(v)))));
        if (m.activity !== undefined) requireValue(Array.isArray(m.activity)&&m.activity.length<=25&&m.activity.every(v=>string(v)&&v.length<=240));
        if (m.retryGoal !== undefined) requireValue(string(m.retryGoal)&&m.retryGoal.length<=16000);
        if (m.repository !== undefined) {
          const v=m.repository;
          requireValue(v && string(v.repo) && /^[A-Za-z0-9][A-Za-z0-9-]{0,38}\/[A-Za-z0-9_.-]{1,100}$/.test(v.repo) && !['.','..'].includes(v.repo.split('/')[1]) && string(v.branch) && v.branch.length<=250 && string(v.commit) && /^[a-f0-9]{40}$/.test(v.commit) && string(v.description) && v.description.length<=500 && typeof v.truncated==='boolean' && Array.isArray(v.files) && v.files.length<=300 && v.files.every(f=>f && string(f.path) && f.path.length<=300 && f.path.split('/').every(p=>p&&!p.startsWith('.')&&!/[\x00-\x1f\\]/.test(p)) && number(f.size) && f.size>=0));
        }
        if (m.artifactId !== undefined) requireValue(string(m.artifactId) && /^[a-f0-9-]{36}$/.test(m.artifactId));
      } else {
        requireValue(m.role === 'user' && string(m.content));
        if (m.excerpt !== undefined) requireValue(string(m.excerpt) && m.excerpt.length <= 12000);
        if (m.fileEvidence !== undefined) requireValue(Array.isArray(m.fileEvidence) && m.fileEvidence.length <= 4 && m.fileEvidence.every((h,i) => h && h.id===i+1 && string(h.name) && h.name.length<=200 && ['pdf','docx','xlsx','pptx','txt','csv','md','png','jpg','jpeg','webp'].includes(h.kind) && string(h.coverage) && h.coverage.length<=250 && string(h.location) && h.location.length<=150 && string(h.quote) && h.quote.length<=700 && typeof h.matched==='boolean'));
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

// Device-local, explicit opt-in memory. Automatic suggestions are limited to
// low-risk assistant preferences, not personal profiles or inferred traits.
export function personalMemory(raw) {
  const items=Array.isArray(raw?.items)?raw.items.filter(x=>x&&typeof x.id==='string'&&typeof x.text==='string'&&x.text.length<=500&&typeof x.key==='string'&&typeof x.updated==='number').slice(0,100).map(x=>({...x})):[];
  return {enabled:raw?.enabled===true,auto:raw?.auto===true,items};
}
export function preferenceCandidate(text) {
  const s=String(text).trim().replace(/[.!]$/,'');
  if(s.length>160||s.includes('\n'))return null;
  const m=s.replace(/^Preferred response style: /i,'I prefer ').match(/^(?:i (?:prefer|like|want)|please (?:always|usually)|from now on(?:,)? (?:please )?)\s+(?:you to |answers (?:that are |to be )?|responses (?:that are |to be )?)?(concise|brief|short|detailed|thorough|step.by.step|structured|bullet.point|plain.language|simple.language|formal|professional)(?: (?:answers|responses|explanations|formatting|language|tone))?$/i);
  if(!m)return null;
  const value=m[1].toLowerCase().replace(/[ -]/g,'-');
  const key=/^(?:concise|brief|short|detailed|thorough)$/.test(value)?'answer-length':/^(?:formal|professional)$/.test(value)?'answer-tone':/language$/.test(value)?'answer-language':'answer-structure';
  return {key,text:'Preferred response style: '+value+'.'};
}
export function memoryAllowed(text) {
  const s=String(text).trim();
  return !!s&&s.length<=500&&!/\b(?:password|passcode|api[ -]?key|secret|token|credit card|bank account|national insurance|passport number|home address|phone number|medical|diagnosis|religion|sexual orientation|self.harm)\b/i.test(s)&&!/\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b/i.test(s);
}
export function upsertMemory(memory,entry,now=Date.now(),idFactory=()=>crypto.randomUUID()) {
  const next=personalMemory(memory);
  if(!next.enabled||!memoryAllowed(entry.text))throw Error('Enable memory and use a non-sensitive preference or project detail.');
  const text=entry.text.trim(), key=entry.key||'manual:'+text.toLowerCase().replace(/\s+/g,' ');
  const existing=next.items.find(x=>x.key===key||x.text.toLowerCase()===text.toLowerCase());
  if(existing){existing.text=text;existing.updated=now;existing.key=key;}
  else{if(next.items.length>=100)throw Error('Memory is full. Remove an entry before adding another.');next.items.push({id:idFactory(),key,text,updated:now});}
  return next;
}
export function retrievePersonalMemory(memory,query,rank) {
  const state=personalMemory(memory);
  if(!state.enabled)return [];
  const matches=rank(query,state.items.filter(x=>!x.key.startsWith('answer-')).map(x=>({title:x.id,text:x.text})));
  const selected=matches.slice(0,2).map(h=>state.items.find(x=>x.id===h.title)).filter(Boolean);
  const preferences=state.items.filter(x=>x.key.startsWith('answer-')).sort((a,b)=>b.updated-a.updated).slice(0,2);
  return [...preferences,...selected].slice(0,3);
}

export function writingSelection(body,start,end,scope='selection'){
  if(typeof body!=='string')throw Error('Invalid document.');
  if(scope==='document'){start=0;end=body.length;}
  if(!Number.isSafeInteger(start)||!Number.isSafeInteger(end)||start<0||end>body.length||start>=end||!body.slice(start,end).trim())throw Error('Select some text to revise.');
  if(end-start>900)throw Error('Select up to 900 characters for one AI revision. Longer documents can be revised section by section.');
  return {start,end,original:body.slice(start,end),base:body};
}
export function writingRevision(body,selection,replacement){
  if(typeof replacement!=='string'||!replacement.trim()||replacement.length>4000)throw Error('Enter a non-empty replacement of up to 4,000 characters.');
  if(!selection||body!==selection.base||body.slice(selection.start,selection.end)!==selection.original)throw Error('The document changed. Request a fresh revision before applying.');
  return body.slice(0,selection.start)+replacement+body.slice(selection.end);
}
export function snapshotPage(page,reason='Saved version',now=Date.now()){
  const history=Array.isArray(page.history)?page.history:[];
  if(history.at(-1)?.body===page.body&&history.at(-1)?.title===page.title)return history.slice(-20);
  return [...history,{title:page.title,body:page.body,reason,at:now}].slice(-20);
}
