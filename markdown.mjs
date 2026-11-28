// A deliberately small Markdown grammar. No raw HTML or external resources.
export function markdownParts(text){
  const parts=[];let code=null;
  for(const line of text.split(/\r?\n/)){
    if(/^\s*```/.test(line)){
      if(code===null)code=[];else{parts.push({tag:'pre',text:code.join('\n')});code=null}
    }else if(code!==null)code.push(line);
    else if(/^#{1,3} /.test(line))parts.push({tag:'h3',text:line.replace(/^#{1,3} /,'')});
    else if(/^[-*] /.test(line))parts.push({tag:'li',text:line.slice(2)});
    else if(line)parts.push({tag:'p',text:line});
  }
  if(code!==null)parts.push({tag:'pre',text:code.join('\n')});
  return parts;
}
export function renderMarkdown(parent,text){
  const d=parent.ownerDocument;
  let list;
  for(const part of markdownParts(text)){
    const n=d.createElement(part.tag);
    if(part.tag==='li'){if(!list){list=d.createElement('ul');parent.append(list)}list.append(n)}
    else{list=null;parent.append(n)}
    if(part.tag==='pre'){n.textContent=part.text;continue}
    for(const segment of part.text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g)){
      const tag=segment.startsWith('**')&&segment.endsWith('**')?'strong':segment.startsWith('`')&&segment.endsWith('`')?'code':null;
      if(tag){const child=d.createElement(tag);child.textContent=tag==='strong'?segment.slice(2,-2):segment.slice(1,-1);n.append(child)}
      else n.append(d.createTextNode(segment));
    }
  }
}
