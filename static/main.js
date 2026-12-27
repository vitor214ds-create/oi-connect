'use strict'
let state,page,uploading=false,version=0,timer
const $=s=>document.querySelector(s),app=$('#app'),selected=new Set()
const esc=v=>String(v??'').replace(/[&<>"']/g,k=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[k]))
const size=n=>n<1048576?(n/1024).toFixed(1)+' KB':n<1073741824?(n/1048576).toFixed(1)+' MB':(n/1073741824).toFixed(2)+' GB'
const stamp=t=>new Date(t).toLocaleString('pt-BR',{dateStyle:'short',timeStyle:'short',timeZone:state.settings.timezone||'America/Sao_Paulo'})
const pages={home:'Visão geral',import:'Importar vídeos',library:'Biblioteca',editor:'Estúdio de edição',templates:'Modelos visuais',brand:'Kit de marca',create:'Criar publicação',calendar:'Calendário',scheduled:'Agendamentos',queue:'Fila de processamento',posts:'Publicações',accounts:'Contas conectadas',ai:'Inteligência artificial',reports:'Relatórios',rules:'Automações',storage:'Armazenamento',history:'Histórico',settings:'Configurações'}
const symbols=['M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z','M4 15v5h16v-5 M12 16V3 M6 9l6-6 6 6','M3 6h18v15H3z M6 3h12 M10 10l5 3-5 3z','M4 5h16 M4 12h16 M4 19h16 M9 3v4 M15 10v4 M8 17v4','M3 4h18v16H3z M3 10h18 M11 10v10','M12 3l3 6 6 1-4.5 4.5 1 6-5.5-3-5.5 3 1-6L3 10l6-1z','M3 3h18v18H3z M6 12h12 M12 6v12','M3 5h18v16H3z M3 10h18 M8 3v4 M16 3v4 M7 14h2 M13 14h2','M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0 M12 7v5l3 2','M3 6h18 M3 12h10 M3 18h10 M17 10l5 4-5 4z','M2 10L22 3l-7 19-4-8z M11 14L22 3','M8 14l8-8 M14 4a4 4 0 0 1 6 6l-4 4 M10 20a4 4 0 0 1-6-6l4-4','M10 3l2 7 7 2-7 2-2 7-2-7-6-2 6-2z M19 2v6 M16 5h6','M3 3v18h18 M8 16v-4 M13 16V6 M18 16V9','M14 2L4 14h7l-1 8 10-12h-7z','M6 4h12l4 10v6H2v-6z M2 14h20 M6 17h3','M4 4v6h6 M4 10a9 9 0 1 1 1 7 M12 7v6l4 2','M5 20v-2a7 6 0 0 1 14 0v2z M16 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0']
const icon=k=>`<svg class="icon" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round" stroke-linecap="round"><path d="${symbols[Object.keys(pages).indexOf(k)]||symbols[0]}"/></svg>`
const brand='<div class="brand"><img alt="" src="/static/z.svg"><div>Z Flow <span>Studio</span></div></div>'
const link=(p,t,cls='')=>`<a class="btn ${cls}" href="#${p}">${icon(p)}${t||pages[p]}</a>`
const empty=(k,t,s,a='')=>`<div class="empty">${icon(k)}<h3>${t}</h3><p>${s}</p>${a}</div>`
function toast(s){const t=$('#toast');t.textContent=s;t.hidden=false;clearTimeout(timer);timer=setTimeout(()=>t.hidden=true,5500)}
window.addEventListener('unhandledrejection',e=>toast(e.reason?.message||'Confira os dados.'))
async function api(url,body){
 const opts=body===undefined?{}:body instanceof FormData?{method:'POST',body}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}
 let r
 try{r=await fetch(url,opts)}catch{throw Error('Conexão interrompida. Verifique o servidor.')}
 const d=await r.json().catch(()=>({}))
 if(!r.ok){if(r.status===401&&state){state=null;login()}throw Error(d.detail||'Não foi possível concluir a operação.')}
 return d
}
async function saveSettings(patch){state.settings=await api('/api/settings',patch)}
let accessOptions={}
function login(mode='login'){
 selected.clear();document.body.classList.remove('open')
 const title={login:'Boas-vindas de volta',register:'Crie seu espaço',recover:'Recupere seu acesso'}[mode]
 app.innerHTML=`<div class="login"><div class="showcase"><img src="/static/art.svg" alt=""><h2>Da edição à publicação.</h2><p>Organize os vídeos e programe sua semana em um só lugar.</p></div><section>${brand}<h1>${title}</h1><p>Seus arquivos ficam no computador do servidor.</p><form><label>E-mail<input type="email" required autocomplete="email" placeholder="voce@exemplo.com" name="email"></label>${mode==='recover'?'<label>Código de recuperação<input name="code" required></label>':''}<label>${mode==='recover'?'Nova senha':'Senha'}<input type="password" required minlength="10" maxlength="256" placeholder="Pelo menos 10 caracteres" autocomplete="${mode==='login'?'current':'new'}-password" name="password"></label><button class="primary">${mode==='login'?'Entrar no estúdio':mode==='register'?'Criar conta':'Alterar senha'} →</button></form><footer>${mode==='login'?'<button class="ghost" data-auth="register">Criar conta</button><button class="ghost" data-auth="recover">Esqueci a senha</button>':'<button class="ghost" data-auth="login">Voltar ao login</button>'}</footer></section></div>`
 if(mode==='login'&&accessOptions.google)$('form').insertAdjacentHTML('afterend','<a class="btn" href="/api/login/google/start">Entrar com Google</a>')
 if(mode==='register'&&accessOptions.invite)$('form button').insertAdjacentHTML('beforebegin','<label>Convite do estúdio<input name="invite" required type="password" autocomplete="off"></label>')
 app.querySelectorAll('[data-auth]').forEach(b=>b.onclick=()=>login(b.dataset.auth))
 $('form').onsubmit=async e=>{
  e.preventDefault()
  const r=await api('/api/auth/'+mode,Object.fromEntries(new FormData(e.target)))
  if(!r.recovery)return start()
  const s=$('.login section');s.innerHTML=brand+'<h2>Guarde o código de recuperação</h2><p>Ele só aparece uma vez. Guarde em local privado para redefinir a senha.</p><div class="card">'+esc(r.recovery)+'</div><br><button class="primary">Já guardei o código</button>';s.querySelector('button').onclick=start
 }
}
function go(p){if(uploading)return toast('Aguarde a importação.');if(location.hash==='#'+p)return navigate();location.hash=p}
async function start(){
 state=await api('/api/state')
 const groups={home:'Espaço de trabalho',create:'Publicação',ai:'Ferramentas',storage:'Sistema'}
 app.innerHTML=`<div id="cover"></div><aside id="nav">${brand}${Object.entries(pages).map(([k,n])=>(groups[k]?'<b>'+groups[k]+'</b>':'')+`<a href="#${k}">${icon(k)}${n}</a>`).join('')}</aside><div class="shell"><header class="topbar between"><div class="row"><button id="menu" aria-label="Menu">☰</button><small id="health"></small></div><div class="row"><a href="#history" id="notice">Avisos</a><a href="#settings" class="btn avatar" aria-label="Minha conta">${esc(state.email[0].toUpperCase())}</a></div></header><main></main></div>`
 $('#menu').onclick=$('#cover').onclick=()=>document.body.classList.toggle('open')
 $('#nav').onclick=()=>document.body.classList.remove('open')
 await navigate()
}
function notices(){
 const a=state.posts.filter(p=>['manual','failed','uncertain','paused'].includes(p.status)).map(p=>[p.platform+' · '+p.title,'posts'])
 if(!state.worker)a.push(['Worker inativo. Inicie o processamento.','queue'])
 if(state.free<2**31&&state.settings.diskAlert!==false)a.push(['Pouco espaço disponível','storage'])
 if(state.settings.calendarAlert!==false&&!state.posts.some(p=>p.status==='scheduled'&&Date.parse(p.due)>Date.now()+6*86400000))a.push(['Programe conteúdo para a próxima semana.','create'])
 for(const c of state.accounts)if(!c.active)a.push([c.platform+' · Confira a autorização.','accounts'])
 return a
}
function health(){
 $('#health').innerHTML=`<span class="dot ${state.worker?'':'off'}"></span>${state.worker?'Worker ativo':'Worker inativo'}`
 $('#notice').textContent='Avisos · '+notices().length
}
async function navigate(){
 if(!state)return
 const v=++version, next=await api('/api/state')
 if(v!==version)return
 state=next;page=Object.hasOwn(pages,location.hash.slice(1))?location.hash.slice(1):'home'
 document.title=pages[page]+' · Z Flow Studio'
 document.querySelectorAll('#nav a').forEach(a=>a.classList.toggle('active',a.hash==='#'+page))
 health()
 $('main').innerHTML=`<div class="between"><h1>${pages[page]}</h1>${page==='home'?link('create','Programar automaticamente','primary'):''}</div><div id="workspace" style="margin-top:24px"></div>`
 window.scrollTo(0,0)
 const fn={home:dashboard,import:imports,library,queue,editor,brand:editor,templates:editor,accounts,create:schedulePage,calendar:schedulePage,scheduled:schedulePage,posts:schedulePage,reports:schedulePage,settings:prefs,rules:prefs,storage:logs,history:logs,ai:assistantPage}[page]
 await fn($('#workspace'))
}
window.addEventListener('hashchange',navigate)
document.addEventListener('click',e=>{if(uploading&&e.target.closest('a[href^="#"]')){e.preventDefault();toast('Aguarde o envio terminar.')}})
window.addEventListener('beforeunload',e=>{if(uploading){e.preventDefault();e.returnValue=true}})
function dashboard(root){
 const {posts,media,jobs,accounts}=state
 const day=t=>new Date(t).toLocaleDateString('sv-SE',{timeZone:state.settings.timezone||'America/Sao_Paulo'})
 const today=day(Date.now()),planned=posts.filter(p=>p.status==='scheduled'),done=posts.filter(p=>p.status==='published'),ready=jobs.filter(j=>j.status==='ready'),goal=Number(state.settings.goal)||10
 const count=n=>posts.filter(p=>p.status!=='canceled'&&day(p.due)>=today&&day(p.due)<day(Date.now()+n*86400000)).length
 const metrics=[['library','Vídeos',media.length,media.filter(m=>!ready.some(j=>j.media_id===m.id)).length+' sem exportação'],['queue','Exportações',ready.length,jobs.filter(j=>j.status==='queued').length+' na fila'],['calendar','Para hoje',count(1),count(7)+' em 7 dias'],['posts','Publicados via API',done.length,posts.filter(p=>['uncertain','failed'].includes(p.status)).length+' com erro ou dúvida']]
 root.innerHTML=`<div class="stack">${!media.length?`<section class="hero card"><img src="/static/art.svg" alt=""><div><span class="overline">Seu primeiro projeto</span><h2>Comece com um vídeo</h2><p>Importe, personalize e prepare publicações para cinco redes.</p><div class="row">${link('import',null,'primary')}${link('brand')}</div></div></section>`:`<div class="row">${link('import',null,'primary')}${link('library','Editar em lote')}${link('accounts','Conectar conta')}</div>`}
 <section class="metrics">${metrics.map(([k,t,n,d])=>`<a href="#${k}" class="card"><div class="between"><small>${t}</small>${icon(k)}</div><strong>${n}</strong><small>${d}</small></a>`).join('')}</section>
 <section class="split"><div class="card"><div class="between"><h2>Próximas publicações</h2><a href="#calendar">Calendário →</a></div>${planned.slice(0,6).map(p=>`<div class="between listline"><div><b>${esc(p.title)}</b><br><small>${esc(p.platform)}</small></div>${stamp(p.due)}</div>`).join('')||empty('calendar','Agenda livre','Escolha os vídeos e distribua seus horários.',link('create','Programar semana'))}<small>${count(30)} publicações previstas em 30 dias</small></div>
 <div class="card"><div class="between"><h2>Metas de hoje</h2><a href="#settings">Ajustar</a></div><p>Confirmações via API por rede</p>${['Instagram','Facebook','YouTube','TikTok','Pinterest'].map(p=>{let n=done.filter(i=>i.platform===p&&day(i.actual)===today).length;return `<div class="between"><span>${p}</span><small>${n} de ${goal}</small></div><progress value="${n}" max="${goal}"></progress>`}).join('')}</div></section>
 <section class="card"><h2>Atividade de publicação</h2><div class="row"><select id="period" style="width:auto"><option value="7">Últimos 7 dias</option><option value="1">Hoje</option><option value="30">Últimos 30 dias</option><option value="90">Últimos 90 dias</option><option value="0">Personalizado</option></select><div id="custom" class="row" hidden><label>De<input type="date" value="${today}" id="from"></label><label>Até<input type="date" value="${today}" id="to"></label></div></div><div id="chart"></div></section>
 <div class="between"><a href="#storage">${size(state.used)} utilizados</a><a href="#accounts">${accounts.filter(a=>a.active).length} contas ativas</a><a href="#history">${notices().length} avisos</a></div></div>`
 function chart(){
  const n=+$('#period').value;$('#custom').hidden=!!n
  let end=Date.parse(n?today:$('#to').value),start=n?end-(n-1)*86400000:Date.parse($('#from').value)
  let vals={}
  for(const p of done){let d=day(p.actual);if(Date.parse(d)>=start&&Date.parse(d)<=end)vals[d]=(vals[d]||0)+1}
  $('#chart').innerHTML=Object.keys(vals).sort().map(d=>`<p>${d} · ${vals[d]}<progress max="${Math.max(...Object.values(vals))}" value="${vals[d]}"></progress></p>`).join('')||'<p>Sem confirmações da API neste período.</p>'
 }
 root.querySelectorAll('input,select').forEach(i=>i.onchange=chart);chart()
}
function prefs(root){
 const s=state.settings,settings=page==='settings'
 const toggles=settings?{notifications:'Notificações no navegador enquanto o painel estiver aberto'}:{autoRender:'Ao importar, renderizar com o último modelo salvo',diskAlert:'Alertar quando houver menos de 2 GB livres',calendarAlert:'Avisar se a agenda não alcançar a próxima semana'}
 root.innerHTML=`<form class="card stack"><h2>${settings?esc(state.email):'Regras do estúdio'}</h2>${settings?`<label>Fuso horário<select name="timezone">${(Intl.supportedValuesOf?.('timeZone')||['America/Sao_Paulo']).map(z=>`<option ${z===(s.timezone||'America/Sao_Paulo')?'selected':''}>${z}</option>`).join('')}</select></label><label>Meta diária por rede<input type="number" name="goal" min="1" max="1000" value="${Number(s.goal)||10}"></label>`:'<p>O modelo é aplicado às novas importações autorizadas. A publicação exige aprovação separada.</p>'}
 ${Object.entries(toggles).map(([k,t])=>`<label><input type="checkbox" name="${k}" ${(s[k]??k.endsWith('Alert'))?'checked':''}> ${t}</label>`).join('')}<div class="row"><button class="primary">Salvar alterações</button>${settings?'<button type="button" id="logout">Sair da conta</button>':link('history')}</div></form>`
 if(settings)$('#logout').onclick=async()=>{await api('/api/auth/logout',{});state=null;location.hash='';login()}
 root.querySelector('form').onsubmit=async e=>{
  e.preventDefault()
  const f=new FormData(e.target),patch=Object.fromEntries(f)
  for(const k in toggles)patch[k]=f.has(k)
  if(patch.notifications&&(!('Notification' in window)||await Notification.requestPermission()!=='granted'))patch.notifications=false
  await saveSettings(patch);toast('Preferências salvas.');health()
 }
}
function logs(root){
 if(page==='storage'){
 root.innerHTML=`<div class="stack"><div class="grid">${[['Arquivos da conta',state.used],['Originais',state.media.reduce((n,m)=>n+m.size,0)],['Disco livre',state.free]].map(([k,n])=>`<div class="card"><p>${k}</p><h2>${size(n)}</h2></div>`).join('')}</div><section class="card"><h2>Arquivos privados</h2><p>Prévias expiram após uma hora e envios incompletos após três dias com o worker ativo.</p><button id="allfiles">Baixar originais</button><p>Para incluir banco, agenda e modelos, feche o estúdio e execute python backup.py create copia.zip na pasta de instalação. Guarde a chave das redes separadamente.</p></section></div>`
 $('#allfiles').onclick=e=>mediaZip(state.media.map(m=>m.id),e.currentTarget);return
 }
 root.innerHTML=`<div class="stack"><div class="card"><h2>Avisos</h2>${notices().map(([a,p])=>`<a class="between listline" href="#${p}">${esc(a)} →</a>`).join('')||'<p>Nenhuma pendência.</p>'}</div><section class="card"><h2>Últimas atividades</h2>${state.events.map(e=>`<div class="between listline"><span>${esc(e.message)}</span><small>${stamp(e.created*1000)}</small></div>`).join('')}</section></div>`
}
function assistantPage(root){
 root.innerHTML=`<div class="split"><form class="card stack"><h2>Assistente de conteúdo</h2><label>Fonte<textarea rows="7" name="text" required maxlength="12000" placeholder="Transcrição ou fatos principais">${esc(state.settings.editor?.srt||'')}</textarea></label><label>Rede<select name="platform">${['Instagram','Facebook','YouTube','TikTok','Pinterest'].map(p=>'<option>'+p+'</option>').join('')}</select></label><label>Tom<select name="style">${['Educativo','Curiosidade','Humor','Informativo','Conversacional','Comercial','Emocional','Direto'].map(p=>'<option>'+p+'</option>').join('')}</select></label><label>Método<select name="provider"><option value="rules">Rascunho por regras, sem IA</option><option value="local">IA local · Ollama configurado</option></select></label><button class="primary">Preparar rascunho</button></form><div class="card stack"><label>Texto para revisão<textarea id="draft" rows="16">${esc(state.settings.draft)}</textarea></label><small>Confira os fatos e os créditos antes de publicar.</small><div class="row"><button id="save">Salvar rascunho</button><button id="copy">Copiar</button></div></div></div>`
 $('#save').onclick=async()=>{await saveSettings({draft:$('#draft').value});toast('Rascunho salvo.')}
 $('#copy').onclick=async()=>{await navigator.clipboard.writeText($('#draft').value);toast('Texto copiado.')}
 root.querySelector('form').onsubmit=async e=>{
  e.preventDefault();const b=Object.fromEntries(new FormData(e.target))
  if(b.provider==='local')return $('#draft').value=(await api('/api/draft',b)).text
  const t=b.text.replace(/^\s*(?:\d+|\d\d:\d\d:.*-->.*)$/gm,'').trim()
  const h=['Veja este exemplo.','Você já reparou nisso?','Quem mais se identifica?','O ponto principal é este.','Vamos falar sobre isso?','Isso faz sentido para você?','O que essa história desperta em você?','Veja o essencial.'][e.target.elements.style.selectedIndex]
  $('#draft').value=[t.slice(0,75),h,t.slice(0,450),['Salve para rever depois.','Compartilhe com quem gosta do assunto.','Inscreva-se para acompanhar.','Conte nos comentários.','Salve na sua pasta.'][e.target.elements.platform.selectedIndex],(t.match(/\p{L}{5,}/gu)||[]).slice(0,4).map(w=>'#'+w).join(' ')].join('\n\n')
 }
}
let polling=false
setInterval(async()=>{
 if(polling||!state||uploading)return
 polling=true
 try{
  const before=state,v=version,next=await api('/api/state')
  if(!state||version!==v)return
  const old=new Map(before.posts.map(p=>[p.id,p.status]))
  const pending=next.posts.filter(p=>['manual','failed','uncertain','published'].includes(p.status)&&old.get(p.id)!==p.status)
  state=next;health()
  const msg=pending.length?pending.length+' atualizações em Publicações':next.events[0]?.created!==before.events[0]?.created?next.events[0]?.message:null
  if(msg){toast(msg);if(state.settings.notifications&&'Notification'in window&&Notification.permission==='granted')new Notification('Z Flow Studio',{body:msg})}
  if(page==='history'&&msg)logs($('#workspace'))
 }catch{if($('#health'))$('#health').textContent='Servidor desconectado'}
 finally{polling=false}
},4000)
Promise.all([api('/api/session'),api('/api/access')]).then(([session,options])=>{
 accessOptions=options
 return session.active?start():login()
}).catch(e=>{login();toast(e.message)})
