'use strict';
const $=s=>document.querySelector(s), main=$('#main');
function el(tag,txt,cls){const n=document.createElement(tag);if(txt!=null)n.textContent=txt;if(cls)n.className=cls;return n;}
function add(parent,tag,txt,cls){const n=el(tag,txt,cls);parent.append(n);return n;}
function btn(parent,title,fn,cls){const b=add(parent,'button',title,cls);b.type='button';b.onclick=fn;return b;}
const themes={'Формула-1':'f1','Игра престолов':'thrones','Minecraft':'minecraft','Очень странные дела':'stranger','Общая тема курса':'intro'};
function setTheme(subject){if(document.documentElement)document.documentElement.dataset.theme=themes[subject]||'default';}
function enhanceEditor(input,frame,language='sql'){
 const gutter=el('pre',null,'editor-gutter'),mirror=el('pre',null,'editor-mirror');gutter.setAttribute('aria-hidden','true');mirror.setAttribute('aria-hidden','true');frame.replaceChildren(gutter,mirror,input);input.wrap='off';
 const words=new Set((language==='python'?'FALSE NONE TRUE AND AS ASSERT ASYNC AWAIT BREAK CLASS CONTINUE DEF DEL ELIF ELSE EXCEPT FINALLY FOR FROM GLOBAL IF IMPORT IN IS LAMBDA NONLOCAL NOT OR PASS RAISE RETURN TRY WHILE WITH YIELD':'SELECT FROM WHERE JOIN INNER LEFT RIGHT FULL OUTER CROSS ON AS AND OR NOT NULL IS IN BETWEEN LIKE GLOB EXISTS CASE WHEN THEN ELSE END DISTINCT GROUP BY HAVING ORDER ASC DESC LIMIT OFFSET UNION ALL INTERSECT EXCEPT WITH RECURSIVE OVER PARTITION ROWS RANGE CURRENT ROW PRECEDING FOLLOWING INSERT INTO VALUES UPDATE SET DELETE CREATE TABLE ALTER DROP INDEX VIEW TRIGGER PRIMARY KEY FOREIGN REFERENCES UNIQUE CHECK DEFAULT CONSTRAINT CASCADE RESTRICT ACTION NO BEGIN COMMIT ROLLBACK TRANSACTION SAVEPOINT RELEASE CONFLICT DO NOTHING RETURNING PRAGMA INTEGER REAL TEXT BLOB NUMERIC AUTOINCREMENT IF COLLATE USING ADD RENAME TO').split(' '));
 const tokens=language==='python'? /#[^\n]*|"""[\s\S]*?(?:"""|$)|'''[\s\S]*?(?:'''|$)|'(?:\\.|[^'\\\n])*(?:'|$)|"(?:\\.|[^"\\\n])*(?:"|$)|\b\d+(?:\.\d+)?\b|[A-Za-z_][A-Za-z_0-9]*|[^]/g : /--[^\n]*|\/\*[\s\S]*?(?:\*\/|$)|'(?:''|[^'])*(?:'|$)|"(?:""|[^"])*(?:"|$)|\b\d+(?:\.\d+)?\b|[A-Za-z_][A-Za-z_0-9]*|[^]/g;
 function sync(){mirror.scrollTop=input.scrollTop;mirror.scrollLeft=input.scrollLeft;gutter.scrollTop=input.scrollTop;}
 function render(){const value=input.value||'';mirror.replaceChildren();for(const m of value.matchAll(tokens)){const tok=m[0],k=(tok.startsWith('--')||tok.startsWith('/*')||language==='python'&&tok.startsWith('#'))?'comment':tok.startsWith("'")||tok.startsWith('"')?'string':words.has(tok.toUpperCase())?'keyword':/^\d/.test(tok)?'number':'';if(k)add(mirror,'span',tok,'sql-'+k);else mirror.append(document.createTextNode(tok));}mirror.append(document.createTextNode('\n'));gutter.textContent=value.split('\n').map((_,i)=>i+1).join('\n')+'\n';sync();}input.onscroll=sync;render();return render;
}
function storage(key,val){try{if(val===undefined)return localStorage.getItem('sqlite-practice:'+key);localStorage.setItem('sqlite-practice:'+key,val);}catch{}return null;}
function inline(parent,text){for(const token of String(text).split(/(`[^`]+`|\*\*[^*]+\*\*)/g)){if(token.startsWith('`')&&token.endsWith('`'))add(parent,'code',token.slice(1,-1));else if(token.startsWith('**')&&token.endsWith('**'))add(parent,'strong',token.slice(2,-2));else parent.append(document.createTextNode(token));}}
function table(parent,cols,rows,limit,markup=false){const wrap=add(parent,'div',null,'tablewrap'), t=add(wrap,'table'), header=add(add(t,'thead'),'tr');cols.forEach(v=>{const c=add(header,'th');inline(c,v);});const body=add(t,'tbody');for(const r of rows){const tr=add(body,'tr');r.forEach(v=>{const c=add(tr,'td');if(v===null)add(c,'em','NULL');else if(markup)inline(c,v);else c.textContent=String(v);});}if(limit)add(parent,'small','Показаны первые 100 строк.');}
function markdown(parent,text){const lines=String(text).split('\n');for(let i=0;i<lines.length;i++){const line=lines[i].trim();if(!line)continue;if(line.startsWith('|')&&i+1<lines.length&&/^\s*\|[\s:|-]+\|\s*$/.test(lines[i+1])){const parse=s=>s.trim().replace(/^\||\|$/g,'').split('|').map(x=>x.trim());const cols=parse(line),rows=[];i+=2;while(i<lines.length&&lines[i].trim().startsWith('|')){rows.push(parse(lines[i]));i++;}i--;table(parent,cols,rows,false,true);continue;}const h=line.match(/^#{1,6}\s+(.+)/);if(h){inline(add(parent,'h3'),h[1]);continue;}const item=line.match(/^([-*]|\d+\.)\s+(.+)/);if(item){const ordered=/\d/.test(item[1]), list=add(parent,ordered?'ol':'ul');inline(add(list,'li'),item[2]);while(i+1<lines.length){const match=lines[i+1].trim().match(/^([-*]|\d+\.)\s+(.+)/);if(!match||/\d/.test(match[1])!==ordered)break;i++;inline(add(list,'li'),match[2]);}continue;}inline(add(parent,'p'),line);}}
let worker=null,timer=null,busy=false,pendingReject=null;
function terminate(){clearTimeout(timer);if(worker)worker.terminate();worker=null;busy=false;const reject=pendingReject;pendingReject=null;if(reject)reject(Error('Операция остановлена.'));}
function request(data,onStatus){if(busy)return Promise.reject(Error('Дождитесь окончания операции.'));busy=true;return new Promise((resolve,reject)=>{pendingReject=reject;const fail=msg=>{pendingReject=null;terminate();reject(Error(msg));};try{if(!worker)worker=new Worker('worker.js');}catch(e){fail(e.message);return;}const deadline=(ms,msg)=>{clearTimeout(timer);timer=setTimeout(()=>fail(msg),ms);};deadline(120000,'Не удалось загрузить среду за 120 секунд. Проверьте доступ к CDN.');worker.onerror=e=>fail(e.message||'Ошибка Web Worker');worker.onmessage=({data:m})=>{if(m.type==='loading'){onStatus('Загрузка Python и SQLite…');return;}if(m.type==='running'){onStatus('Выполнение кода…');deadline(10000,'Превышено время выполнения кода (10 секунд).');return;}clearTimeout(timer);busy=false;pendingReject=null;if(m.type==='error'){terminate();reject(Error(m.message));}else if(m.type==='result')resolve(m.result);};try{worker.postMessage(data);}catch(e){fail(e.message);}});}
function drawTables(parent,tables){
 if(!tables.length){add(parent,'p','База данных пуста.','muted');return;}
 const list=add(parent,'div',null,'source-table-list');
 tables.forEach(t=>{
  const card=add(list,'details',null,'source-table-card');
  card.open=false;
  const summary=add(card,'summary',null,'source-table-head');
  add(summary,'h4',t.name,'source-table-name');
  const meta=[];
  meta.push(`строк: ${t.rows.length}${t.truncated?'+':''}`);
  if((t.foreign_keys||[]).length)meta.push(`связей: ${(t.foreign_keys||[]).length}`);
  add(summary,'p',meta.join(' · '),'muted');
  const grid=add(card,'div',null,'source-table-layout');
  const data=add(grid,'div',null,'source-pane');
  add(data,'h5','Данные');
  if(t.rows.length)table(data,t.columns,t.rows,t.truncated); else add(data,'p','В таблице пока нет записей.','muted');
  const schema=add(grid,'div',null,'source-pane');
  add(schema,'h5','Структура');
  table(schema,t.schema.columns,t.schema.rows,t.schema.truncated);
 });
}
// Foreign-key diagrams are built only from the actual initial SQLite schema.
// Orthogonal edge routing. Every visible relationship joins its actual field ports.
// The routing grid treats cards (with a safety margin) as obstacles.
function schemaLayout(tables){
 const header=38,row=32,pad=42,gapX=92,gapY=48;
 const layouts=tables.map((t,i)=>({id:i,t,rows:t.schema.rows,width:Math.max(205,24+9*t.name.length,...t.schema.rows.map(r=>76+8*String(r[1]).length+7*String(r[2]||'—').length)),height:header+row*t.schema.rows.length,neighbors:new Set()}));
 if(!layouts.length)return {layouts,edges:[],width:0,height:0,header,row};
 const byName=new Map(layouts.map(x=>[x.t.name.toLowerCase(),x])),edges=[];
 for(const a of layouts)for(const fk of a.t.foreign_keys||[]){
  const b=byName.get(String(fk.table).toLowerCase());if(!b)continue;
  const source=a.rows.findIndex(r=>String(r[1]).toLowerCase()===String(fk.column).toLowerCase()),target=fk.target==null?b.rows.findIndex(r=>r[5]===(fk.target_pk||1)):b.rows.findIndex(r=>String(r[1]).toLowerCase()===String(fk.target).toLowerCase());
  if(source>=0&&target>=0){edges.push({a,b,source,target,fk});if(a!==b){a.neighbors.add(b);b.neighbors.add(a);}}
 }
 // Place central reference tables between groups of dependent tables for the
 // larger Minecraft graph. Smaller graphs use compact, topology-based columns.
 let columns;
 if(['players','items','gathering','inventories','trades','recipe_ingredients','recipes'].every(n=>byName.has(n))){
  columns=[['trades','gathering','trade_log'],['players','items'],['inventories','craft_orders','recipes','recipe_ingredients']].map(c=>c.map(n=>byName.get(n)).filter(Boolean));
  for(const a of layouts)if(!columns.some(c=>c.includes(a)))columns[0].push(a);
 }else if(layouts.length<=2){columns=layouts.map(a=>[a]);}
 else if(layouts.length===3){const hub=[...layouts].sort((a,b)=>b.neighbors.size-a.neighbors.size||b.height-a.height||a.id-b.id)[0];columns=[[hub],layouts.filter(a=>a!==hub)];}
 else{
  const count=layouts.length<=4?2:3;
  const hub=[...layouts].sort((a,b)=>b.neighbors.size-a.neighbors.size||b.height-a.height||a.id-b.id)[0],order=[hub],seen=new Set(order);
  for(let i=0;i<order.length;i++)for(const a of [...order[i].neighbors].sort((a,b)=>b.neighbors.size-a.neighbors.size||a.id-b.id))if(!seen.has(a)){seen.add(a);order.push(a);}
  for(const a of layouts)if(!seen.has(a))order.push(a);
  columns=Array.from({length:count},()=>[]);order.forEach((a,i)=>columns[(i+(count===3?1:0))%count].push(a));
  // Improve the initial placement by deterministic swaps, favoring adjacent
  // columns and shorter connections. Vertical order remains free to change.
  const score=()=>{const pos=new Map();columns.forEach((c,x)=>c.forEach((a,y)=>pos.set(a,[x,y])));let s=0;for(const e of edges){if(e.a===e.b)continue;const [x,y]=pos.get(e.a),[u,v]=pos.get(e.b);s+=Math.abs(x-u)*2+Math.abs(y-v)*1.4+(x===u?2.5:0)+(Math.abs(x-u)>1?2:0);}return s;};
  for(let pass=0;pass<5;pass++){let improved=false;for(let a=0;a<count;a++)for(let i=0;i<columns[a].length;i++)for(let b=a;b<count;b++)for(let j=(a===b?i+1:0);j<columns[b].length;j++){const old=score();[columns[a][i],columns[b][j]]=[columns[b][j],columns[a][i]];if(score()+.01<old)improved=true;else [columns[a][i],columns[b][j]]=[columns[b][j],columns[a][i]];}if(!improved)break;}
 }
 const heights=columns.map(c=>c.reduce((s,a)=>s+a.height,0)+gapY*Math.max(0,c.length-1)),maxH=Math.max(...heights);let x=pad;
 columns.forEach((c,i)=>{const w=Math.max(...c.map(a=>a.width));let y=pad+Math.round((maxH-heights[i])/2);for(const a of c){a.x=x+Math.round((w-a.width)/2);a.y=y;a.col=i;y+=a.height+gapY;}x+=w+gapX;});
 const width=x-gapX+pad,height=maxH+2*pad;
 if(!edges.length)return {layouts,edges,width,height,header,row};
 // Each field gets distinct ports for multiple references, even when several
 // foreign keys point to the same primary key. Only side ports are allowed.
 const groups=new Map();for(const e of edges)for(const end of ['a','b']){const a=e[end],r=end==='a'?e.source:e.target,k=a.id+':'+r;if(!groups.has(k))groups.set(k,[]);groups.get(k).push({e,end});}
 for(const g of groups.values())g.forEach(({e,end},i)=>{e[end+'Offset']=g.length===1?0:Math.round(-12+24*i/(g.length-1));});
 const port=(e,end,side)=>{const a=e[end],r=end==='a'?e.source:e.target,y=a.y+header+row*(r+.5)+e[end+'Offset'],x=side===0?a.x:a.x+a.width;return {border:[x,y],outer:[x+(side===0?-12:12),y]};};
 const X=new Set([8,width-8]),Y=new Set([8,height-8]);
 for(const a of layouts){for(const d of [12,23,34]){X.add(a.x-d);X.add(a.x+a.width+d);Y.add(a.y-d);Y.add(a.y+a.height+d);}}
 for(const e of edges)for(const end of ['a','b'])for(const side of [0,1]){const p=port(e,end,side);X.add(p.outer[0]);Y.add(p.outer[1]);}
 const xs=[...X].sort((a,b)=>a-b),ys=[...Y].sort((a,b)=>a-b),nx=xs.length,ny=ys.length,N=nx*ny;
 const index=(x,y)=>ys.indexOf(y)*nx+xs.indexOf(x),points=Array.from({length:N},(_,i)=>[xs[i%nx],ys[Math.floor(i/nx)]]);
 const obstacles=layouts.map(a=>[a.x-7,a.y-7,a.x+a.width+7,a.y+a.height+7]);
 const blocked=(p,q)=>obstacles.some(([l,t,r,b])=>p[0]===q[0]?p[0]>l&&p[0]<r&&Math.max(p[1],q[1])>t&&Math.min(p[1],q[1])<b:p[1]>t&&p[1]<b&&Math.max(p[0],q[0])>l&&Math.min(p[0],q[0])<r);
 const adj=Array.from({length:N},()=>[]),segments=[];
 function connect(i,j,dir){const p=points[i],q=points[j];if(blocked(p,q))return;const s={p,q,dir,len:Math.abs(p[0]-q[0])+Math.abs(p[1]-q[1]),penalty:0};segments.push(s);adj[i].push({j,s});adj[j].push({j:i,s});}
 for(let i=0;i<N;i++){if(i%nx<nx-1)connect(i,i+1,0);if(i+nx<N)connect(i,i+nx,1);}
 const routes=[];
 function interaction(p,q,u,v){const h=p[1]===q[1],k=u[1]===v[1];if(h===k){const d=h?0:1,c=1-d;if(p[c]!==u[c])return 0;const overlap=Math.min(Math.max(p[d],q[d]),Math.max(u[d],v[d]))-Math.max(Math.min(p[d],q[d]),Math.min(u[d],v[d]));return overlap>0?140+overlap*8:0;}if(!h)return interaction(u,v,p,q);const x=u[0],y=p[1];return x>=Math.min(p[0],q[0])&&x<=Math.max(p[0],q[0])&&y>=Math.min(u[1],v[1])&&y<=Math.max(u[1],v[1])?45:0;}
 function simplify(ps){const out=[];for(const p of ps){const n=out.length;if(n&&p[0]===out[n-1][0]&&p[1]===out[n-1][1])continue;if(n>1&&(out[n-2][0]===out[n-1][0]&&out[n-1][0]===p[0]||out[n-2][1]===out[n-1][1]&&out[n-1][1]===p[1]))out.pop();out.push(p);}return out;}
 function route(e){
  const starts=[0,1].map(s=>port(e,'a',s)),ends=[0,1].map(s=>port(e,'b',s));const dist=new Float64Array(N*2).fill(Infinity),prev=new Int32Array(N*2).fill(-1),origin=new Int8Array(N*2).fill(-1),heap=[];
  function push(a){let i=heap.length;heap.push(a);while(i){const p=(i-1)>>1;if(heap[p][0]<=a[0])break;heap[i]=heap[p];i=p;}heap[i]=a;}
  function pop(){const first=heap[0],last=heap.pop();if(heap.length){let i=0;while(i*2+1<heap.length){let j=i*2+1;if(j+1<heap.length&&heap[j+1][0]<heap[j][0])j++;if(heap[j][0]>=last[0])break;heap[i]=heap[j];i=j;}heap[i]=last;}return first;}
  const stubCost=p=>routes.reduce((s,r)=>s+r.slice(1).reduce((v,q,i)=>v+interaction(p.border,p.outer,r[i],q),0),0);
  starts.forEach((p,i)=>{const n=index(...p.outer)*2,c=12+stubCost(p);if(c<dist[n]){dist[n]=c;origin[n]=i;push([c,n]);}});
  const goals=new Map(ends.map((p,i)=>[index(...p.outer),i]));let best=Infinity,finish=-1,endSide=-1;
  while(heap.length){const [d,state]=pop();if(d!==dist[state])continue;if(d>=best)break;const n=state>>1,dir=state%2;
   if(goals.has(n)){const i=goals.get(n),c=d+12+(dir===1?18:0)+stubCost(ends[i]);if(c<best){best=c;finish=state;endSide=i;}}
   for(const {j,s} of adj[n]){const v=j*2+s.dir,c=d+s.len+s.penalty+(s.dir===dir?0:18);if(c<dist[v]){dist[v]=c;prev[v]=state;origin[v]=origin[state];push([c,v]);}}
  }
  if(finish<0)throw Error('Не удалось проложить связь '+e.a.t.name+' → '+e.b.t.name);
  const ps=[];for(let n=finish;n>=0;n=prev[n])ps.push(points[n>>1]);ps.reverse();return simplify([starts[origin[finish]].border,...ps,ends[endSide].border]);
 }
 // Route short local edges first, then longer edges around them. Crossings
 // and shared segments are penalized, rather than blindly drawing over cards.
 const ordered=[...edges].sort((a,b)=>Math.abs(a.a.col-a.b.col)-Math.abs(b.a.col-b.b.col)||Math.abs(a.a.y-a.b.y)-Math.abs(b.a.y-b.b.y));
 for(const e of ordered){e.points=route(e);routes.push(e.points);for(const s of segments)for(let i=1;i<e.points.length;i++)s.penalty+=interaction(s.p,s.q,e.points[i-1],e.points[i]);e.path=e.points.map((p,i)=>`${i?'L':'M'} ${p[0]} ${p[1]}`).join(' ');}
 return {layouts,edges,width,height,header,row};
}
function svgNode(parent,tag,attrs={},text){const n=document.createElementNS('http://www.w3.org/2000/svg',tag);for(const [k,v] of Object.entries(attrs))n.setAttribute(k,String(v));if(text!=null)n.textContent=text;parent.append(n);return n;}
function drawLinkedSchema(grid,layout){
 const {layouts,edges,width,height,header,row}=layout;
 grid.classList.add('schema-linked');
 const svg=svgNode(grid,'svg',{viewBox:`0 0 ${width} ${height}`,width,height,role:'img','aria-label':'Схема базы данных: стрелки от внешних ключей к связанным полям',class:'schema-diagram'});
 svgNode(svg,'title',{},'Связи внешних ключей SQLite');
 const defs=svgNode(svg,'defs'),marker=svgNode(defs,'marker',{id:'schema-arrow',viewBox:'0 0 10 6',refX:10,refY:3,markerWidth:10,markerHeight:6,markerUnits:'userSpaceOnUse',orient:'auto-start-reverse'});
 svgNode(marker,'path',{d:'M 0 0 L 10 3 L 0 6 Z',fill:'var(--schema-arrow)'});
 for(const a of layouts){
  const g=svgNode(svg,'g',{class:'schema-card',transform:`translate(${a.x} ${a.y})`});
  svgNode(g,'rect',{width:a.width,height:a.height,rx:8,fill:'white',stroke:'var(--line-strong)'});
  svgNode(g,'path',{d:`M 8 0 H ${a.width-8} Q ${a.width} 0 ${a.width} 8 V ${header} H 0 V 8 Q 0 0 8 0`,fill:'var(--soft)'});
  svgNode(g,'text',{x:12,y:24,class:'schema-svg-name'},a.t.name);
  a.rows.forEach((r,i)=>{
   const [,name,type,,,pk]=r,y=header+i*row;
   svgNode(g,'line',{x1:0,x2:a.width,y1:y,y2:y,stroke:'var(--line)'});
   const flags=[pk?'PK':'',(a.t.foreign_keys||[]).some(f=>f.column===name)?'FK':''].filter(Boolean).join(' ');
   let tx=12;
   if(flags){const w=flags.length*6+8;svgNode(g,'rect',{x:9,y:y+7,width:w,height:18,rx:3,fill:'var(--soft)'});svgNode(g,'text',{x:13,y:y+20,class:'schema-svg-key'},flags);tx=9+w+7;}
   svgNode(g,'text',{x:tx,y:y+21,class:'schema-svg-field'},name);
   svgNode(g,'text',{x:a.width-10,y:y+21,'text-anchor':'end',class:'schema-svg-type'},type||'—');
  });
 }
 for(const e of edges){
  const group=svgNode(svg,'g',{class:'schema-connection'});
  // The light halo makes an occasional crossing read as two separate lines.
  svgNode(group,'path',{d:e.path,class:'schema-edge-halo',fill:'none',stroke:'white','stroke-width':5.5,'stroke-linejoin':'round','pointer-events':'none'});
  const path=svgNode(group,'path',{d:e.path,class:'schema-edge',fill:'none',stroke:'var(--schema-arrow)','stroke-width':1.7,'stroke-linejoin':'round','marker-end':'url(#schema-arrow)'});
  svgNode(group,'path',{d:e.path,class:'schema-edge-hit',fill:'none',stroke:'transparent','stroke-width':12,'pointer-events':'stroke'});
  svgNode(group,'title',{},`${e.a.t.name}.${e.fk.column} → ${e.b.t.name}.${e.b.rows[e.target][1]}`);
 }
}
function drawSchema(parent,tables){
 if(!tables||!tables.length)return;
 const outer=add(parent,'details',null,'database-resources');outer.open=false;
 const heading=add(outer,'summary',null,'resource-summary');add(heading,'span','Схема базы данных и исходные данные','resource-title');add(heading,'span',`${tables.length} табл.`,'resource-meta');
 const content=add(outer,'div',null,'resource-content');
 const section=add(content,'details',null,'schema-section resource-panel');section.open=false;
 const schemaHeading=add(section,'summary',null,'resource-summary');add(schemaHeading,'span','Схема базы данных','resource-title');
 const schemaBody=add(section,'div',null,'resource-panel-body');
 const grid=add(schemaBody,'div',null,'schema-grid');
 const layout=schemaLayout(tables),relations=[];
 if(layout.edges.length)drawLinkedSchema(grid,layout);
 else for(const t of tables){
  const card=add(grid,'div',null,'schema-card');add(card,'h3',t.name,'schema-name');
  for(const [,name,type,required,defaultValue,pk] of t.schema.rows){
   const field=add(card,'div',null,'schema-field');
   if(pk)add(field,'span','PK','schema-key');
   if((t.foreign_keys||[]).some(f=>f.column===name))add(field,'span','FK','schema-key');
   add(field,'code',name);add(field,'span',type||'—','schema-type');
  }
 }
 for(const t of tables)for(const f of t.foreign_keys||[])relations.push(`${t.name}.${f.column} → ${f.table}.${f.target||'(PK)'}${f.on_delete==='NO ACTION'?'':' · ON DELETE '+f.on_delete}`);
 if(relations.length){const list=add(schemaBody,'ul',null,'schema-relations');for(const r of relations)add(list,'li',r);}
 const data=add(content,'details',null,'source-data resource-panel');data.open=false;
 const dataHeading=add(data,'summary',null,'resource-summary');add(dataHeading,'span','Исходные данные','resource-title');
 const dataBody=add(data,'div',null,'resource-panel-body');drawTables(dataBody,tables);
}
// A permanent code is a convenience for course credit, not a proof of identity.
function showCompletion(parent,key,id,restore=false){
 if(typeof key!=='string'||!key)return;
 if(restore&&storage('completion:'+id)!==key)return;
 if(!restore)storage('completion:'+id,key);
 parent.replaceChildren();
 const box=add(parent,'section',null,'completion');
 add(box,'h2',restore?'Ранее полученный код подтверждения':'Код подтверждения получен');
 add(box,'p','Скопируйте код и вставьте его в поле ответа соответствующего задания на Stepik.');
 const code=add(box,'div',key,'completion-code');
 const actions=add(box,'div',null,'actions');
 btn(actions,'Скопировать код',async e=>{const b=e.currentTarget;try{await navigator.clipboard.writeText(key);b.textContent='Код скопирован';}catch{window.prompt('Скопируйте код подтверждения',key);}},'primary');
 btn(actions,'Вернуться на Stepik',()=>{if(document.referrer){try{const u=new URL(document.referrer);if(u.protocol==='https:'&&u.hostname==='stepik.org'){location.href=u.href;return;}}catch{}}window.open('https://stepik.org/','_blank','noopener,noreferrer');});
}
function showTask(t,lesson,module){setTheme(t.subject);document.title=`${t.id}. ${t.title} — SQLite на практике`;add(main,'h1',`${t.id}. ${t.title}`);if(t.subject)add(main,'p',t.subject,'subject-chip');const st=add(main,'section',null,'statement');if(t.statement){const lines=t.statement.split('\n');const first=lines[0].trim().replace(/^#{1,6}\s+/,'').replace(/^\*\*|\*\*$/g,'');if(first===t.title)lines.shift();markdown(st,lines.join('\n'));}else{add(st,'p','Полная формулировка отсутствует. Из исходного экспорта сохранились следующие требования:');const ul=add(st,'ul');for(const req of t.requirements)inline(add(ul,'li'),req);}
 if(t.status!=='ready'){add(main,'p','Задание ещё не опубликовано для решения: исходная база, эталон и/или проверяющий код отсутствуют.','notice');return;}
 drawSchema(main,t.initial_tables);
 const editor=add(main,'section',null,'editor-section');const label=add(editor,'label','SQL-запрос','editor-label');label.htmlFor='sql';const frame=add(editor,'div',null,'editor-frame');const input=add(frame,'textarea');input.id='sql';input.spellcheck=false;input.placeholder='-- Напишите SQL-запрос';input.value=storage('draft:'+t.id)||'';const refresh=enhanceEditor(input,frame);input.oninput=()=>{storage('draft:'+t.id,input.value);refresh();};input.onkeydown=e=>{if(e.key==='Tab'){e.preventDefault();input.setRangeText('    ',input.selectionStart,input.selectionEnd,'end');input.dispatchEvent(new Event('input'));}};
 const actions=add(editor,'div',null,'actions'), check=btn(actions,'Проверить решение',()=>operate('check'),'primary'), run=btn(actions,'Выполнить SQL',()=>operate('preview')), reset=btn(actions,'Очистить',()=>{input.value='';refresh();storage('draft:'+t.id,'');output.replaceChildren();}), cancel=btn(actions,'Остановить',()=>{terminate();setBusy(false);output.replaceChildren();add(output,'p','Операция остановлена.','notice');});cancel.disabled=true;cancel.hidden=true;const outputSection=add(main,'section',null,'output-section');add(outputSection,'h2','Результат выполнения');const output=add(outputSection,'div',null,'output-content'),completion=add(main,'div');output.setAttribute('aria-live','polite');completion.setAttribute('aria-live','polite');showCompletion(completion,t.completion_key,t.id,true);let generation=0;const setBusy=b=>{for(const x of [run,check,reset])x.disabled=b;cancel.disabled=!b;cancel.hidden=!b;};
 cancel.onclick=()=>{generation++;terminate();setBusy(false);output.replaceChildren();add(output,'p','Операция остановлена.','notice');};
 async function operate(mode){const reply=input.value;if(!reply.trim()){output.replaceChildren(el('p','Введите SQL-запрос.','notice'));return;}if(reply.length>20000){output.replaceChildren(el('p','Запрос слишком длинный (максимум 20 000 символов).','notice'));return;}const id=++generation,target=output;setBusy(true);target.replaceChildren();const status=add(target,'p','Подготовка…','progress');try{let checker;if(mode==='check'){const r=await fetch(t.checker);if(!r.ok)throw Error('Файл проверки недоступен.');checker=await r.text();}if(id!==generation)return;const result=await request({mode,reply,setup:t.setup,checker},msg=>status.textContent=msg);if(id!==generation)return;target.replaceChildren();if(mode==='check'){add(target,'p',result.message,result.ok?'success':'error');if(result.ok===true){showCompletion(completion,t.completion_key,t.id);storage('solved:'+t.id,'1');}}else{add(target,'p','SQL выполнен. Это не автоматическая проверка решения.','muted');for(const r of result.outputs){add(target,'h3','Результат запроса');table(target,r.columns,r.rows,r.truncated);}add(target,'h3','Состояние базы после выполнения');drawTables(target,result.tables);}}catch(e){if(id===generation)target.replaceChildren(el('p',String(e.message||e),'error'));}finally{if(id===generation)setBusy(false);}}
 add(editor,'p','Каждая попытка выполняется на исходной базе.','muted');
}
function showAdvanced(t){
 setTheme(t.subject);document.title=`${t.id}. ${t.title} — SQLite: углублённый курс`;add(main,'h1',`${t.id}. ${t.title}`);if(t.subject)add(main,'p',t.is_intro?'Вводное задание':t.subject,'subject-chip');
 const st=add(main,'section',null,'statement');
 // The old introductory sentence referred to an inline diagram. The new disclosure has its own label.
 const before=t.statement_layout?.before_schema ?? t.statement;
 const statement=t.statement_layout?before.replace(/^В этой задаче использу(?:ется|ются) следующ(?:ая таблица|ие таблицы) и поля:\s*$/m,'').trim():before;
 markdown(st,statement);if(t.statement_is_brief)add(st,'p','Краткое условие из экспорта. Полная редакция пока недоступна.','muted');
 if(t.statement_layout?.after_schema)markdown(st,t.statement_layout.after_schema);
 drawSchema(main,t.initial_tables);
 const python=t.exercise_type==='python_programming',key='advanced:'+t.id,editor=add(main,'section',null,'editor-section');add(editor,'h2',python?'Python-код':'Заполните пропуски');const inputs=[],refresh=[];
 let saved=[];try{saved=JSON.parse(storage('draft:'+key)||'[]');if(!Array.isArray(saved))saved=[];}catch{}
 function field(label,value,placeholder,height){const id='advanced-input-'+inputs.length,lab=add(editor,'label',label,'advanced-label');lab.htmlFor=id;const frame=add(editor,'div',null,'editor-frame');const input=add(frame,'textarea');input.id=id;input.spellcheck=false;input.placeholder=placeholder;input.value=value;input.style.height=height;const render=enhanceEditor(input,frame,python?'python':'sql');inputs.push(input);refresh.push(render);input.oninput=()=>{render();storage('draft:'+key,JSON.stringify(inputs.map(x=>x.value)));};input.onkeydown=e=>{if(e.key==='Tab'){e.preventDefault();input.setRangeText('    ',input.selectionStart,input.selectionEnd,'end');input.dispatchEvent(new Event('input'));}};}
 if(python){add(editor,'p','Заполните пропуски в готовой программе. Шаблон уже находится в редакторе.','muted');field('Стартовый код',saved[0]??t.template,'','440px');}
 else{add(editor,'p','Введите только содержимое каждого пропуска. Остальной SQL уже подготовлен.','muted');const pre=add(editor,'pre',null,'sql-template');for(const part of t.template.split(/(___\d+___)/g)){if(/^___\d+___$/.test(part))add(pre,'span',part,'template-gap');else pre.append(document.createTextNode(part));}t.placeholder_tokens.forEach((token,i)=>field(`Пропуск ${i+1} · ${token}`,saved[i]??'','-- Введите фрагмент SQL','100px'));}
 let stdin;if(python){const b=add(editor,'details',null,'stdin-block');add(b,'summary','Входные данные для пробного запуска (JSON)');stdin=add(b,'textarea',null,'stdin-editor');stdin.value=t.test_cases[0].stdin;stdin.setAttribute('aria-label','Входные данные JSON');}
 const actions=add(editor,'div',null,'actions'),check=btn(actions,'Проверить решение',()=>operate(true),'primary'),run=btn(actions,python?'Выполнить Python':'Выполнить SQL',()=>operate(false)),reset=btn(actions,python?'Восстановить шаблон':'Очистить',()=>{inputs.forEach((x,i)=>{x.value=python?t.template:'';refresh[i]();});storage('draft:'+key,JSON.stringify(inputs.map(x=>x.value)));output.replaceChildren();}),cancel=btn(actions,'Остановить',()=>{generation++;terminate();setBusy(false);output.replaceChildren(el('p','Операция остановлена.','notice'));});cancel.hidden=true;cancel.disabled=true;
 const out=add(main,'section',null,'output-section');add(out,'h2','Результат выполнения');const output=add(out,'div',null,'output-content'),completion=add(main,'div');output.setAttribute('aria-live','polite');completion.setAttribute('aria-live','polite');showCompletion(completion,t.completion_key,key,true);
 let generation=0;function setBusy(b){for(const x of [check,run,reset])x.disabled=b;cancel.hidden=!b;cancel.disabled=!b;}
 async function operate(isCheck){const reply=inputs.map(x=>x.value).join('\n===\n');if(inputs.some(x=>!x.value.trim())){output.replaceChildren(el('p','Заполните все пропуски.','notice'));return;}if(reply.length>(python?100000:12000)){output.replaceChildren(el('p','Слишком длинный ответ.','notice'));return;}const id=++generation;setBusy(true);output.replaceChildren();const status=add(output,'p','Подготовка…','progress');try{let payload={reply};if(python){payload.mode=isCheck?'python_check':'python_preview';if(isCheck)payload.cases=t.test_cases;else payload.stdin=stdin.value;}else if(isCheck){const r=await fetch(t.checker);if(!r.ok)throw Error('Файл проверки недоступен.');payload.mode='check';payload.checker=await r.text();}else Object.assign(payload,{mode:'fragment_preview',setup:t.setup,template:t.template,tokens:t.placeholder_tokens});if(id!==generation)return;const result=await request(payload,msg=>status.textContent=msg);if(id!==generation)return;output.replaceChildren();if(isCheck){add(output,'p',result.message,result.ok?'success':'error');if(result.ok===true){showCompletion(completion,t.completion_key,key);storage('solved:'+key,'1');}}else if(python){if(result.error)add(output,'p',result.error,'error');else add(output,'p','Пробный запуск завершён. Это не автоматическая проверка.','muted');add(output,'h3','stdout');add(output,'pre',result.stdout||'Нет вывода.','program-output');if(result.stderr){add(output,'h3','stderr');add(output,'pre',result.stderr,'program-output');}}else{add(output,'p','SQL выполнен. Это не автоматическая проверка.','muted');for(const r of result.outputs){add(output,'h3','Результат запроса');table(output,r.columns,r.rows,r.truncated);}if(!t.is_intro){add(output,'h3','Состояние базы после выполнения');drawTables(output,t.display_tables?result.tables.filter(x=>t.display_tables.includes(x.name)):result.tables);}}}catch(e){if(id===generation)output.replaceChildren(el('p',String(e.message||e),'error'));}finally{if(id===generation){setBusy(false);if(python)terminate();}}}
 add(editor,'p',python?'Каждый тест запускает программу с собственными входными данными.':'Каждая попытка выполняется на исходной базе.','muted');
}
function showFinal(f){setTheme();document.title=f.title+' — SQLite на практике';add(main,'h1',f.title);add(main,'p',`${f.questions_count} вопросов · ${f.points_per_question} балл за верный ответ · проходной балл ${f.passing_score} из ${f.max_score}`);const form=add(main,'form');const fields=[];for(const q of f.questions){const group=add(form,'fieldset',null,'question');group.style.border='0';const legend=add(group,'legend');inline(legend,`${q.number}. ${q.question}`);for(const opt of q.options){const label=add(group,'label');const r=add(label,'input');r.type='radio';r.name='q'+q.number;r.value=opt.label;const span=add(label,'span');inline(span,`${opt.label}. ${opt.text}`);}const feedback=add(group,'p');fields.push({q,group,feedback});}const result=add(form,'div'), completion=add(form,'div');showCompletion(completion,f.completion_key,'final',true);btn(form,'Проверить тест',()=>{let points=0;for(const {q,group,feedback} of fields){const answer=group.querySelector('input:checked');const opt=q.options.find(x=>x.label===answer?.value);const ok=opt?.correct===true;if(ok)points+=f.points_per_question;feedback.className=ok?'success':'error';feedback.textContent=(opt?opt.feedback:'Ответ не выбран.')+' '+q.explanation;}result.replaceChildren(el('p',`Результат: ${points} из ${f.max_score}. ${points>=f.passing_score?'Тест пройден.':'Проходной балл не достигнут.'}`,points>=f.passing_score?'success':'notice'));if(points>=f.passing_score)showCompletion(completion,f.completion_key,'final');},'primary');}
function showAdvancedCatalog(course){
 setTheme('Общая тема курса');document.title=course.title+' — SQLite-тренажёр';
 const intro=course.intro, modules=course.modules, lessonCount=modules.reduce((n,m)=>n+m.lessons.length,0), taskCount=modules.reduce((n,m)=>n+m.lessons.reduce((k,l)=>k+l.tasks.length,0),0);
 const hero=add(main,'section',null,'catalog-hero');
 add(hero,'p','Курс 2 · SQL и Python','catalog-kicker');add(hero,'h1',course.title);
 add(hero,'p','Выберите задание из нужного урока. Каждая задача открывается на отдельной странице тренажёра.','catalog-description');
 const meta=add(hero,'div',null,'catalog-stats');
 for(const [n,label] of [[modules.length,'Модули'],[lessonCount,'Уроки'],[taskCount,'Основные задания']]){const item=add(meta,'div',null,'catalog-stat');add(item,'strong',String(n));add(item,'span',label);}
 const back=add(hero,'a','← SQLite на практике (первый курс)','catalog-switch');back.href='?course=basic';
 if(intro){const card=add(main,'section',null,'catalog-intro');const body=add(card,'div',null,'catalog-intro-copy');add(body,'p','Начните здесь','catalog-kicker');add(body,'h2',`${intro.id}. ${intro.title}`);add(body,'p','Научитесь запускать SQL, проверять решение и получать ключ для Stepik.');const link=add(card,'a','Открыть задание →','catalog-intro-link');link.href='?course=advanced&task='+encodeURIComponent(intro.id);}
 const nav=add(main,'nav',null,'catalog-modules');nav.setAttribute('aria-label','Модули и уроки курса');
 for(const m of modules){const card=add(nav,'section',null,'catalog-module');const header=add(card,'div',null,'catalog-module-head');add(header,'p',`Модуль ${m.number}`,'catalog-kicker');add(header,'h2',m.title);
  for(const l of m.lessons){const lesson=add(card,'section',null,'catalog-lesson');add(lesson,'h3',`${l.number}. ${l.title}`,'catalog-lesson-title');const list=add(lesson,'ul',null,'catalog-task-list');
   for(const t of l.tasks){const item=add(list,'li',null,'catalog-task');const ready=t.status==='ready';const link=add(item,ready?'a':'div',null,'catalog-task-link');if(ready)link.href='?course=advanced&task='+encodeURIComponent(t.id);add(link,'span',t.id,'catalog-task-number');const desc=add(link,'span',null,'catalog-task-description');add(desc,'span',t.title,'catalog-task-title');add(desc,'span',t.subject||'','catalog-task-subject');add(link,'span',ready?(t.exercise_type==='python_programming'?'Python':'SQL'):'Недоступно','catalog-task-kind');if(ready){const arrow=add(link,'span','›','catalog-task-arrow');arrow.setAttribute('aria-hidden','true');}}
  }
 }
}
async function start(){try{const params=new URLSearchParams(location.search),advanced=params.get('course')==='advanced',id=params.get('task'),isFinal=params.get('test')==='final';const r=await fetch(advanced?'advanced.json':'course.json');if(!r.ok)throw Error('Не удалось загрузить курс');const course=await r.json();const tasks=course.modules.flatMap(m=>m.lessons.flatMap(l=>l.tasks));if(advanced&&course.intro)tasks.unshift(course.intro);const selected=tasks.find(t=>t.id===id);main.replaceChildren();setTheme();if(isFinal&&course.final)showFinal(course.final);else if(isFinal)add(main,'h1','Итоговый тест отсутствует');else if(selected){if(advanced)showAdvanced(selected);else showTask(selected);}else if(id){add(main,'h1','Задание не найдено');add(main,'p','Проверьте ссылку в уроке Stepik.');}else if(advanced)showAdvancedCatalog(course);else{add(main,'h1',course.title);add(main,'p','Откройте ссылку на конкретное задание из урока Stepik.');const a=add(main,'a',advanced?'Первый курс — SQLite на практике':'Второй курс — углублённый SQL и Python');a.href=advanced?'?course=basic':'?course=advanced';add(main,'h2','Доступные задания для локальной проверки');for(const t of tasks.filter(t=>t.status==='ready')){const link=add(add(main,'p'),'a',`${t.id}. ${t.title}`);link.href=(advanced?'?course=advanced&task=':'?task=')+t.id;}if(course.final){const link=add(main,'a','Итоговое тестирование');link.href='?test=final';}}}catch(e){main.replaceChildren(el('p',String(e.message||e),'error'));}}
start();
