// A deliberately small Markdown grammar. No raw HTML or external resources.
export function markdownParts(text, codeMetadata = false) {
  const parts = [];
  let code = null, language = '';
  const codePart = (closed) => ({tag: 'pre', text: code.join('\n'), ...(codeMetadata ? {language, closed} : {})});
  const lines = text.split(/\r?\n/),
    cells = (line) =>
      line
        .trim()
        .replace(/^\||\|$/g, '')
        .split('|')
        .map((s) => s.trim());
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    if (code === null && /^\s*```/.test(line)) {
      language = (line.trim().slice(3).trim().match(/^[\w+#.-]{1,32}/)?.[0] || '').toLowerCase();
      code = [];
    } else if (code !== null && /^\s*```\s*$/.test(line)) {
      parts.push(codePart(true));
      code = null;
    } else if (code !== null) code.push(line);
    else if (
      line.includes('|') &&
      lines[i + 1]?.includes('|') &&
      cells(lines[i + 1]).every((cell) => /^:?-{3,}:?$/.test(cell))
    ) {
      const headers = cells(line),
        rows = [];
      i++;
      while (
        i + 1 < lines.length &&
        lines[i + 1].includes('|') &&
        cells(lines[i + 1]).length === headers.length
      )
        rows.push(cells(lines[++i]));
      parts.push({ tag: 'table', headers, rows });
    } else if (/^#{1,6} /.test(line)) parts.push({ tag: codeMetadata ? 'h'+Math.min(4,Math.max(2,line.match(/^#+/)[0].length+1)) : 'h3', text: line.replace(/^#{1,6} /, '') });
    else if (/^\s*[-*+] /.test(line)) parts.push({tag:'li',text:line.replace(/^\s*[-*+] /,'')});
    else if (/^\s*\d{1,4}[.)] /.test(line)) parts.push({tag:'li',text:line.replace(/^\s*\d{1,4}[.)] /,''),ordered:true,start:Number(line.match(/^\s*(\d+)/)[1])});
    else if (/^\s*>\s?/.test(line)) parts.push({tag:'blockquote',text:line.replace(/^\s*>\s?/,'')});
    else if (/^\s*(?:-{3,}|\*{3,}|_{3,})\s*$/.test(line)) parts.push({tag:'hr',text:''});
    else if (line) parts.push({ tag: 'p', text: line });
  }
  if (code !== null) parts.push(codePart(false));
  return parts;
}
// Parse a bounded subset of TeX. Unknown notation stays visible in its original form.
export function mathTree(source) {
  if (!source.trim() || source.length > 800) return null;
  const tokens = source.match(/\\[a-zA-Z]+|\d+(?:\.\d+)?|[^\s]/gu) || [];
  const commands = {
    times: '×',
    div: '÷',
    pm: '±',
    le: '≤',
    ge: '≥',
    ne: '≠',
    approx: '≈',
    cdot: '·',
    pi: 'π',
    theta: 'θ',
    sigma: 'σ',
    mu: 'μ',
    alpha: 'α',
    beta: 'β',
  };
  let at = 0;
  function atom(depth) {
    if (depth > 24) throw Error();
    const t = tokens[at++];
    if (!t) throw Error();
    if (t === '{') {
      const children = sequence(depth + 1);
      if (tokens[at++] !== '}' || !children.length) throw Error();
      return ['mrow', ...children];
    }
    if (t === '\\frac') return ['mfrac', atom(depth + 1), atom(depth + 1)];
    if (t === '\\sqrt') return ['msqrt', atom(depth + 1)];
    const v = t.startsWith('\\') ? commands[t.slice(1)] : t;
    if (!v || typeof v !== 'string') throw Error();
    if (/^\d/.test(v)) return ['mn', v];
    if (/^\p{L}$/u.test(v)) return ['mi', v];
    if (/^[+\-−=*×÷/(),.±≤≥≠≈·<>|!]$/u.test(v)) return ['mo', v];
    throw Error();
  }
  function sequence(depth) {
    const parts = [];
    while (at < tokens.length && tokens[at] !== '}') {
      const base = atom(depth);
      let sub, sup;
      while (tokens[at] === '^' || tokens[at] === '_') {
        if (tokens[at++] === '^') {
          if (sup) throw Error();
          sup = atom(depth + 1);
        } else {
          if (sub) throw Error();
          sub = atom(depth + 1);
        }
      }
      parts.push(
        sub && sup
          ? ['msubsup', base, sub, sup]
          : sup
            ? ['msup', base, sup]
            : sub
              ? ['msub', base, sub]
              : base,
      );
    }
    return parts;
  }
  try {
    const result = sequence(0);
    return at === tokens.length && result.length ? ['math', ...result] : null;
  } catch {
    return null;
  }
}
function mathElement(doc, [tag, ...children]) {
  const element = doc.createElementNS('http://www.w3.org/1998/Math/MathML', tag);
  for (const child of children)
    element.append(typeof child === 'string' ? doc.createTextNode(child) : mathElement(doc, child));
  return element;
}

export function codeTokens(text,language) {
  if(!/^(python|py|javascript|js|typescript|ts|jsx|tsx|java|c|cpp|csharp|cs|go|rust|rb|ruby|sh|bash|sql|json|css|html|xml|yaml|yml)$/.test(language)||text.length>30000)return [{kind:'plain',text}];
  const pattern=/(\/\*[\s\S]*?\*\/|\/\/[^\n]*|#[^\n]*|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|\b(?:const|let|var|function|async|await|return|if|else|for|while|class|import|from|export|def|print|try|except|catch|finally|raise|throw|new|public|private|static|true|false|null|None|True|False|SELECT|FROM|WHERE|JOIN|CREATE|INSERT|UPDATE|DELETE|AND|OR|fn|struct|impl|package|func)\b|\b\d+(?:\.\d+)?\b)/g;
  const parts=[];let at=0;
  for(const match of text.matchAll(pattern)){
    const t=match[0],i=match.index;
    if(i>at)parts.push({kind:'plain',text:text.slice(at,i)});
    parts.push({kind:/^(?:\/[/*]|#)/.test(t)?'comment':/^['"]/.test(t)?'string':/^\d/.test(t)?'number':'keyword',text:t});
    at=i+t.length;
  }
  if(at<text.length)parts.push({kind:'plain',text:text.slice(at)});
  return parts;
}
export function codeFilename(language,index=1){
  const ext={python:'py',py:'py',javascript:'js',js:'js',typescript:'ts',ts:'ts',jsx:'jsx',tsx:'tsx',html:'html',css:'css',json:'json',sql:'sql',sh:'sh',bash:'sh',java:'java',cpp:'cpp',c:'c',csharp:'cs',cs:'cs',go:'go',rust:'rs',ruby:'rb',yaml:'yaml',yml:'yaml',xml:'xml'};
  return 'snippet-'+index+'.'+(Object.hasOwn(ext,language)?ext[language]:'txt');
}
function renderCodeBlock(parent,part,index) {
  const d=parent.ownerDocument, wrap=d.createElement('div');wrap.className='code-card';
  const bar=d.createElement('div');bar.className='code-toolbar';
  const label=d.createElement('span');label.textContent=(part.language||'Code')+(part.closed?'':' · incomplete');bar.append(label);
  const copy=d.createElement('button');copy.type='button';copy.textContent='Copy code';
  copy.onclick=async()=>{try{await navigator.clipboard.writeText(part.text);copy.textContent='Copied';}catch{copy.textContent='Copy unavailable';}};
  const save=d.createElement('button');save.type='button';save.textContent='Download';
  save.onclick=()=>{const href=URL.createObjectURL(new Blob([part.text],{type:'text/plain;charset=utf-8'}));const a=d.createElement('a');a.href=href;a.download=codeFilename(part.language,index);d.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(href),3000);};
  bar.append(copy,save);wrap.append(bar);
  const pre=d.createElement('pre'),code=d.createElement('code');
  for(const token of codeTokens(part.text,part.language)){if(token.kind==='plain')code.append(d.createTextNode(token.text));else{const span=d.createElement('span');span.className='syntax-'+token.kind;span.textContent=token.text;code.append(span);}}
  pre.append(code);wrap.append(pre);parent.append(wrap);
}

export function citationParts(text, ids) {
  const known=new Set(ids), parts=[];
  let at=0;
  for(const match of text.matchAll(/\[(\d{1,3})\](?!\()/g)){
    if(match.index>at)parts.push({text:text.slice(at,match.index)});
    const id=Number(match[1]);
    parts.push({text:match[0],id,known:known.has(id)&&String(id)===match[1]});
    at=match.index+match[0].length;
  }
  if(at<text.length)parts.push({text:text.slice(at)});
  return parts;
}

export function appendCitationText(parent, text, citations) {
  const d=parent.ownerDocument;
  if(!citations){parent.append(d.createTextNode(text));return;}
  for(const part of citationParts(text,[...citations.sources.keys()])){
    if(part.id===undefined){parent.append(d.createTextNode(part.text));continue;}
    if(!part.known){
      const unknown=d.createElement('span');unknown.className='citation-unknown';unknown.textContent=part.text;unknown.title='No retrieved source matches this reference';parent.append(unknown);continue;
    }
    const source=citations.sources.get(part.id);
    const button=d.createElement('button');button.type='button';button.className='citation-inline';
    button.textContent=part.text;button.title=source.title;
    button.setAttribute('aria-label','Inspect source '+part.id+': '+source.title);
    button.onclick=()=>citations.open(part.id,button);
    parent.append(button);
  }
}

export function renderMarkdown(parent, text, citations) {
  const d = parent.ownerDocument;
  let list, codeIndex = 0;
  for (const part of markdownParts(text, true)) {
    if (part.tag === 'pre') { list = null; renderCodeBlock(parent, part, ++codeIndex); continue; }
    const n = d.createElement(part.tag);
    if (part.tag === 'li') {
      const kind=part.ordered?'OL':'UL';
      if (!list || list.tagName!==kind) {
        list = d.createElement(kind.toLowerCase());
        if(part.ordered&&part.start!==1)list.start=part.start;
        parent.append(list);
      }
      list.append(n);
    } else {
      list = null;
      if(part.tag==='table'){const shell=d.createElement('div');shell.className='table-scroll';shell.tabIndex=0;shell.setAttribute('aria-label','Scrollable table');shell.append(n);parent.append(shell);}
      else parent.append(n);
    }
    if (part.tag === 'hr') continue;
    if (part.tag === 'table') {
      const head = n.createTHead().insertRow();
      for (const name of part.headers) {
        const th = d.createElement('th');
        appendInline(th,name,citations);
        head.append(th);
      }
      const body = n.createTBody();
      for (const values of part.rows) {
        const row = body.insertRow();
        for (const v of values) appendInline(row.insertCell(),v,citations);
      }
      continue;
    }
    appendInline(n,part.text,citations);
  }
}

export function appendInline(n,text,citations){
  const d=n.ownerDocument;
  for (const segment of text.split(
      /(\*\*[^*]+\*\*|`[^`]+`|\[[^\]\n]{1,200}\]\(https?:\/\/[^\s)<>]+\)|(?<!\*)\*[^*\n]+\*(?!\*)|\\\(.+?\\\)|\\\[.+?\\\]|\$\$[^$]+\$\$|\$(?!\s)[^$\n]+?(?<!\s)\$(?!\d))/g,
    )) {
      const link=segment.match(/^\[([^\]\n]{1,200})\]\((https?:\/\/[^\s)<>]+)\)$/);
      if(link){
        try{const url=new URL(link[2]);if(url.username||url.password||!['http:','https:'].includes(url.protocol))throw Error();
          const anchor=d.createElement('a');anchor.href=url.href;anchor.target='_blank';anchor.rel='noopener noreferrer';anchor.textContent=link[1];n.append(anchor);continue;
        }catch{}
      }
      const display =
        (segment.startsWith('$$') && segment.endsWith('$$')) ||
        (segment.startsWith('\\[') && segment.endsWith('\\]'));
      const delimited = segment.startsWith('\\(') && segment.endsWith('\\)');
      const dollars = segment.startsWith('$') && segment.endsWith('$') && segment.length > 2;
      if (display || delimited || dollars) {
        const trim = display || delimited ? 2 : 1;
        const tree = mathTree(segment.slice(trim, -trim));
        if (tree) {
          const math = mathElement(d, tree);
          if (display) math.setAttribute('display', 'block');
          n.append(math);
          continue;
        }
      }
      const tag =
        segment.startsWith('**') && segment.endsWith('**')
          ? 'strong'
          : segment.startsWith('`') && segment.endsWith('`')
            ? 'code'
            : segment.startsWith('*') && segment.endsWith('*') && segment.length>2 ? 'em' : null;
      if (tag) {
        const child = d.createElement(tag);
        if(tag==='strong')appendCitationText(child,segment.slice(2,-2),citations);
        else if(tag==='em')appendCitationText(child,segment.slice(1,-1),citations);
        else child.textContent=segment.slice(1,-1);
        n.append(child);
      } else appendCitationText(n,segment,citations);
    }
}
