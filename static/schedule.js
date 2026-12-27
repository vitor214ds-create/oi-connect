// Scoped handlers so navigating away drops all listeners and draft state.
async function schedulePage(root) {
  const net = {
    Instagram:['https://www.instagram.com/','Em Criar, selecione o arquivo, revise o corte e cole a legenda.'],
    Facebook:['https://www.facebook.com/','Acesse a Página correta, escolha Criar reel e carregue o vídeo.'],
    YouTube:['https://studio.youtube.com/','Escolha Criar → Enviar vídeos. Confirme o público e a privacidade.'],
    TikTok:['https://www.tiktok.com/upload','Envie o arquivo, revise direitos, descrição e privacidade.'],
    Pinterest:['https://www.pinterest.com/pin-creation-tool/','Selecione a pasta e inclua o vídeo, o título e o destino.']
  }
  const labels={manual:'Ação manual',manual_done:'Registro manual',published:'Publicado via API',paused:'Pausado',sending:'Enviando',uncertain:'Conferir na rede',scheduled:'Agendado',failed:'Falhou',canceled:'Cancelado'}
  const demo=page==='create'&&state.previewOnly===true
  const accounts=demo?Object.keys(net).flatMap(platform=>Array.from({length:15},(_,i)=>({
    id:platform+'-'+(i+1),platform,name:'Exemplo '+String(i+1).padStart(2,'0'),remote:platform+'-'+(i+1),active:true
  }))):state.accounts||[], posts=state.posts||[]
  const profile=a=>a.name+' · ID '+a.remote
  const identity=new Map(accounts.map(a=>[a.id,profile(a)]))
  for(const p of posts)if(p.account&&p.profile_id&&!identity.has(p.account))identity.set(p.account,p.profile_name+' · ID '+p.profile_id+' (removida)')
  const acct=id=>identity.get(id)||(id?'Conta removida':'Assistida')
  const postAccount=p=>!p.account&&p.profile_id?p.profile_name+' · ID '+p.profile_id+' · Assistida':acct(p.account)
  const label=t=>t.platform+' · '+acct(t.id)+(t.id?(t.platform==='TikTok'?' · Assistida':' · Automática'):' sem vínculo')
  const zones=Intl.supportedValuesOf?.('timeZone')||['America/Sao_Paulo']
  let zone=zones.includes(state.settings?.timezone)?state.settings.timezone:'America/Sao_Paulo'
  const formatters={}
  const local=t=>(formatters[zone]??=new Intl.DateTimeFormat('sv-SE',{timeZone:zone,year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit'})).format(new Date(t)).replace(' ','T')
  const day=t=>local(t).slice(0,10)
  const show=t=>new Date(t).toLocaleString('pt-BR',{timeZone:zone,dateStyle:'short',timeStyle:'short'})
  const add=(d,n)=>new Date(Date.parse(d)+n*86400000).toISOString().slice(0,10)
  const options=(items,key)=>items.map(x=>`<option ${x===key?'selected':''}>${esc(x)}</option>`).join('')
  const selectZone=`<label>Fuso horário<select name="tz">${options(zones,zone)}</select></label>`
  const safe=fn=>async e=>{try{await fn(e)}catch(err){toast(err.message||'Falha na operação.')}} 
  root.innerHTML='<div class="agenda"></div>'
  const el=root.firstElementChild, $=s=>el.querySelector(s), all=s=>[...el.querySelectorAll(s)]
  const btn=(action,label)=>`<button type="button" data-action="${action}">${label}</button>`
  const fileName=id=>state.jobs.find(j=>j.id===id)?.media_id||id
  if(page==='create'){
    const videos=[...state.jobs.filter(j=>j.status==='ready').map(j=>({...j,ready:true})),...state.media]
    if(!videos.length&&!demo){
      el.innerHTML='<div class="card"><h2>Comece pelo seu primeiro vídeo</h2><p>Importe arquivos autorizados para preparar a agenda.</p><button class="primary">Importar vídeos</button></div>'
      $('button').onclick=()=>go('import')
      return
    }
    const targets=[...Object.keys(net).map(platform=>({platform,id:'',name:'Assistida'})),...accounts.filter(a=>a.active)]
    const today=day(Date.now())
    el.innerHTML=`<form class="card">
    <div id="media-step"><h2>Programar automaticamente</h2>
    <h3>1 · Vídeos e versões</h3>
    <p>Use o estúdio para aplicar um modelo e selecione aqui a exportação pronta.</p>
    <div class="row"><button type="button" id="pick">Selecionar visíveis</button><button type="button" id="clear">Limpar</button><select name="kind"><option value="">Todas as versões</option><option value="original">Originais</option><option value="ready">Exportações</option></select><small id="counter"></small></div>
    <div class="scroller">${videos.map((v,i)=>`<label class="check" data-kind="${v.ready?'ready':'original'}"><input type="checkbox" name="video" value="${i}" ${selected.has(v.id)?'checked':''}><img alt="" loading="lazy" src="/api/media/${fileName(v.id)}/thumb">${esc(v.name)} · ${v.ready?'Exportação '+v.id.slice(0,6):'Original'}</label>`).join('')}</div>
    </div>
    <h3>${demo?'Simule a escolha das contas':'2 · Escolha as contas'}</h3>
    <p>Marque um ou mais perfis. Cada perfil recebe os vídeos selecionados. Na publicação assistida, confira a conta aberta na rede e finalize o envio manualmente.</p>
    <div class="fields"><label>Rede<select id="pick-net"><option value="">Todas as redes</option>${options(Object.keys(net),'')}</select></label>
    <label>Pesquisar perfil<input id="pick-search" type="search" placeholder="Nome ou ID da conta"></label></div>
    <div class="row"><button type="button" id="pick-clear">Limpar destinos</button><a href="#accounts">Gerenciar contas</a></div>
    <div class="scroller" id="destinations">${targets.map((t,i)=>`<div data-choice="${i}">
      <div class="row"><label class="check"><input type="checkbox" name="target" value="${i}">${esc(label(t))}</label><input aria-label="Horários de ${esc(label(t))}" data-slot="${i}" placeholder="Usar horários gerais" hidden></div>
      ${t.platform==='Pinterest'&&t.id?`<label hidden>Pasta de ${esc(profile(t))}<select disabled data-board="${i}" required></select></label>`:''}</div>`).reverse().join('')}</div>
    <p id="no-profile" hidden>Nenhum perfil encontrado.</p>
    <div id="picked" aria-live="polite"></div>
    <div id="timing-step"><h3>3 · Calendário</h3>
    <div class="row">${[0,1,7,15,30].map(n=>`<button type="button" data-days="${n}">${n<2?['Hoje','Amanhã'][n]:n+' dias'}</button>`).join('')}</div>
    <div class="fields"><label>Início<input required type="date" name="start" value="${today}"></label><label>Fim<input required type="date" name="end" value="${add(today,6)}"></label>${selectZone}
    <label>Vídeos por dia por conta<input name="limit" type="number" min="1" max="96" value="10" required></label>
    <label>Distribuição<select name="mode"><option value="sequence">Sequencial sem repetição</option><option value="balanced">Equilibrada</option><option value="history">Desempenho histórico por conta</option><option value="fill">Preencher horários repetindo vídeos</option></select></label>
    <label>Ordem<select name="order"><option>Seleção na lista</option><option>Categoria</option><option>Nome</option></select></label>
    <label>Se houver atraso<select name="late"><option value="hold">Pausar para revisar</option><option value="send">Executar assim que possível</option><option value="next">Próximo quarto de hora livre</option><option value="cancel">Cancelar</option></select></label>
    <label>Tolerância em minutos<input type="number" name="grace" min="1" max="10080" value="60" required></label></div>
    <label>Horários separados por vírgula, até o limite diário<input name="times" value="07:00, 08:30, 10:00, 11:30, 13:00, 14:30, 16:00, 17:30, 19:00, 21:00" required></label>
    <h3>4 · Conteúdo</h3>
    <div class="fields"><label>Título<input name="title" placeholder="Usar nome do vídeo" maxlength="100"></label><label>Marca<input name="brand" maxlength="100"></label></div>
    <label>Legenda<textarea rows="3" name="description" maxlength="5000"></textarea></label>
    <label>Hashtags<input name="tags" maxlength="500"></label>
    <div class="fields">
    <label data-for="YouTube">YouTube · Visibilidade<select name="privacy"><option value="private">Privado</option><option value="unlisted">Não listado</option><option value="public">Público</option></select></label>
    <label data-for="YouTube">Conteúdo para crianças?<select name="children"><option value="">Escolha o público</option><option value="yes">Sim</option><option value="no">Não</option></select></label>
    <label data-for="Pinterest">Link de destino<input type="url" name="link" placeholder="https://"></label>
    <label data-for="Instagram">Instagram · URL pública do mesmo vídeo<input type="url" name="media_url" placeholder="https://"></label></div>
    <button class="primary" type="submit">Validar e visualizar agenda</button></div></form><div id="plan"></div>`
    const f=$('form'), fields=f.elements
    if(demo){
      $('#media-step').innerHTML='<h2>Prévia com 75 perfis fictícios</h2><p>Nenhuma conta está conectada nesta demonstração. Para vincular seus perfis e agendar, use Contas conectadas no aplicativo instalado.</p>'
      $('#timing-step').remove()
      f.onsubmit=e=>e.preventDefault()
    }
    const chosen=()=>all('[name=target]:checked').map(c=>targets[c.value])
    const filter=()=>{
      const net=$('#pick-net').value, term=$('#pick-search').value.trim().toLowerCase()
      for(const row of all('[data-choice]')){
        const t=targets[row.dataset.choice]
        row.hidden=!!net&&net!==t.platform||!label(t).toLowerCase().includes(term)
      }
      $('#no-profile').hidden=!!$('[data-choice]:not([hidden])')
    }
    let revision=0
    const update=()=>{
      revision++
      $('#plan').replaceChildren()
      $('#picked').innerHTML='<strong>'+chosen().length+' destino(s) selecionado(s)</strong>'+chosen().map(t=>`<p>${esc(label(t))} <button type="button" data-remove="${targets.indexOf(t)}">Remover</button></p>`).join('')
      for(const board of all('[data-board]')){
        board.disabled=!$('[name=target][value="'+board.dataset.board+'"]').checked
        board.parentElement.hidden=board.disabled
        board.required=false
      }
      if(!demo)$('#counter').textContent=all('[name=video]:checked').length+' selecionado(s)'
      all('[data-kind]').forEach(l=>l.hidden=!!fields.kind.value&&fields.kind.value!==l.dataset.kind)
      all('[data-slot]').forEach(n=>n.hidden=!n.parentElement.querySelector('input[type=checkbox]').checked)
      all('[data-for]').forEach(l=>{
        l.hidden=!chosen().some(a=>a.id&&a.platform===l.dataset.for)
        l.querySelector('input,select').disabled=l.hidden
      })
    }
    $('#picked').onclick=e=>{
      if(e.target.dataset.remove===undefined)return
      $('[name=target][value="'+e.target.dataset.remove+'"]').checked=false
      update()
    }
    $('#pick-clear').onclick=()=>{all('[name=target]').forEach(c=>c.checked=false);update()}
    f.oninput=e=>e.target.matches('#pick-search,#pick-net')?filter():update()
    f.onchange=safe(async e=>{
      if(e.target.matches('#pick-search,#pick-net'))return filter()
      update()
      if(e.target.name==='tz')zone=e.target.value
      if(e.target.name!=='target'||!e.target.checked)return
      const t=targets[e.target.value], board=$('[data-board="'+e.target.value+'"]')
      if(!board||board.options.length)return
      try{
        const data=demo?{boards:[{id:t.id,name:'Pasta de exemplo'}]}:await api('/api/social/boards/'+t.id)
        board.replaceChildren(new Option('Selecione uma pasta',''),...data.boards.map(b=>new Option(b.name+' · '+b.id,b.id)))
        if(!data.boards.length)toast('Sem pastas em '+profile(t))
      }catch(error){e.target.checked=false;update();throw error}
    })
    $('#pick-search').onkeydown=e=>{if(e.key==='Enter')e.preventDefault()}
    if(demo){update();return}
    $('#pick').onclick=()=>{all('[data-kind]:not([hidden]) input').forEach(i=>i.checked=true);update()}
    $('#clear').onclick=()=>{all('[name=video]').forEach(i=>i.checked=false);update()}
    all('[data-days]').forEach(b=>b.onclick=()=>{
      const n=+b.dataset.days, start=add(day(Date.now()),n===1?1:0)
      fields.start.value=start;fields.end.value=add(start,Math.max(n-1,0));update()
    })
    update()
    f.onsubmit=safe(async e=>{
      e.preventDefault()
      const q=Object.fromEntries(new FormData(f))
      zone=q.tz
      const items=all('[name=video]:checked').map(c=>videos[c.value])
      if(chosen().length>250)return toast('Divida a programação em lotes de até 250 destinos.')
      if(!items.length||!chosen().length)return toast('Selecione vídeos e destinos.')
      if(items.length!==new Set(items.map(v=>fileName(v.id))).size&&!confirm('Você selecionou versões do mesmo vídeo. Incluir todas na agenda?'))return
      if(q.order!=='Seleção na lista'){
        const k=q.order==='Categoria'?'category':'name'
        items.sort((a,b)=>String(a[k]||'').localeCompare(String(b[k]||'')))
      }
      if(!chosen().some(a=>a.id&&a.platform==='Instagram'))q.media_url=''
      if(!chosen().some(a=>a.id&&a.platform==='Pinterest')){q.board='';q.link=''}
      q.ids=items.map(v=>v.id)
      q.names=Object.fromEntries(items.map(v=>[v.id,v.name]))
      q.children=!q.children?null:q.children==='yes'
      for(const board of all('[data-board]:enabled'))if(!board.value){
        $('#pick-net').value='';$('#pick-search').value='';filter();board.focus()
        return toast('Escolha uma pasta para '+profile(targets[board.dataset.board]))
      }
      q.targets=chosen().map(t=>({account:t.id,platform:t.platform,board:$('[data-board="'+targets.indexOf(t)+'"]')?.value||'',times:($('[data-slot="'+targets.indexOf(t)+'"]').value.trim()||q.times).split(/[,;\s]+/).filter(Boolean).slice(0,+q.limit)}))
      const token=++revision
      const r=await api('/api/posts/preview',q)
      if(token!==revision)return
      const rows=r.rows, manual=rows.filter(x=>!x.account||x.platform==='TikTok').length
      const count=Object.keys(net).map(name=>[name,rows.filter(x=>x.platform===name).length]).filter(x=>x[1])
      $('#plan').innerHTML=`<article class="card"><h3>5 · Revisão final</h3><b>${q.ids.length} vídeo(s) · ${rows.length} horários · ${manual} assistidos · ${rows.length-manual} automáticos</b>
      <p>${count.map(x=>x.join(' · ')).join(' / ')} · ${r.conflicts} conflitos pulados · ${r.missing} itens sem vaga · ${Math.max(0,rows.length-new Set(rows.map(x=>x.media_id+x.platform+x.account)).size)} repetições no mesmo destino</p>
      ${(r.notes||[]).map(note=>'<p>'+esc(note)+'</p>').join('')}
      <div class="scroller">${rows.map(x=>`<p>${show(x.due)} · ${x.platform} · ${esc(acct(x.account))} · ${x.account&&x.platform!=='TikTok'?'Automática':'Assistida'}${x.platform==='Pinterest'&&x.account?' · Pasta '+esc(x.board):''} · ${esc(x.title)}</p>`).join('')}</div>
      ${rows.length&&!r.missing?'<label class="check"><input type="checkbox" id="approve"> Tenho os direitos do conteúdo e autorizo os envios automáticos indicados, nos horários e condições revisados.</label><button id="commit" class="primary" disabled>Confirmar programação</button>':'Escolha datas futuras e horários livres.'}</article>`
      $('#plan').scrollIntoView({block:'start'})
      if(!rows.length||r.missing)return
      $('#approve').onchange=()=>$('#commit').disabled=!$('#approve').checked
      $('#commit').onclick=safe(async e=>{
        e.target.disabled=true
        let result
        try{result=await api('/api/posts/commit',{...q,signature:r.signature,consent:true})}
        catch(error){e.target.disabled=false;throw error}
        toast(result.count+' agendamento(s) criado(s)');go('scheduled')
      })
    })
    return
  }
  const calendar=page==='calendar',reports=page==='reports'
  const data=page==='scheduled'?posts.filter(p=>!['published','manual_done','canceled'].includes(p.status)):posts
  el.innerHTML=`<div class="card">
    <div class="row"><button class="primary" id="new">Programar automaticamente</button><button id="csv">Exportar CSV</button></div>
    <div class="fields">
    <label>Plataforma<select id="network"><option value="">Todas</option>${options(Object.keys(net))}</select></label>
    <label>Conta<select id="dest"><option value="">Todas</option>${[...new Set(data.map(p=>p.destination))].map(id=>`<option value="${esc(id)}">${id.startsWith('manual:')?'Assistida · '+esc(id.slice(7)):esc(acct(id))}</option>`).join('')}</select></label>
    <label>Status<select id="status"><option value="">Todos</option>${Object.entries(labels).map(([k,v])=>`<option value="${k}">${v}</option>`).join('')}</select></label>
    <label>Marca<select id="brand"><option value="">Todas</option>${options([...new Set(data.map(p=>p.brand).filter(Boolean))])}</select></label>
    ${selectZone}
    ${calendar?`<label>Exibição<select id="agendaView">${options(['Mês','Semana','Dia','Lista','Linha do tempo'])}</select></label>`:'<label>De<input id="from" type="date"></label><label>Até<input id="to" type="date"></label>'}
    </div>
    ${calendar?'<div class="row"><button id="prev" aria-label="Anterior">‹</button><input id="when" type="date" aria-label="Data"><button id="next" aria-label="Próximo">›</button><button id="today">Hoje</button></div>':''}
    ${reports?'':'<div class="row"><button id="shift">Mover em lote</button><button id="pause">Pausar seleção</button><small>Selecione na lista para alterar em lote.</small></div>'}
    </div><div id="results"></div><dialog aria-label="Detalhes"></dialog>`
  const metrics={}, observed={}
  if(reports){
    for(const row of (await api('/api/social/insights')).items){
      metrics[row.pid]=row.metrics
      observed[row.pid]=row.at
    }
  }
  const fmt=new Intl.NumberFormat('pt-BR',{maximumFractionDigits:2})
  function compareAudience(start,finish){
    const valid=start&&finish&&start<=finish
    const earlier=valid?add(start,-((Date.parse(finish)-Date.parse(start))/86400000+1)):''
    const grouped=new Map()
    for(const p of data){
      if(!metrics[p.id]||!p.actual||!matches(p))continue
      const d=day(p.actual)
      if((finish&&d>finish)||(start&&d<(earlier||start)))continue
      const period=valid&&d<start?1:0
      const hour=local(p.actual).slice(11,13)+'h'
      const content=fileName(p.media_id)
      const name=state.media.find(v=>v.id===content)?.name||p.title
      for(const [metric,value] of Object.entries(metrics[p.id])){
        for(const label of ['Hora · '+hour,'Conteúdo · '+name+' · '+content.slice(0,6)]){
          const key=JSON.stringify([label,p.platform,p.account,metric])
          if(!grouped.has(key))grouped.set(key,{label,network:p.platform+' · '+acct(p.account),metric,totals:[0,0],counts:[0,0]})
          const group=grouped.get(key)
          group.totals[period]+=value;group.counts[period]++
        }
      }
    }
    if(!grouped.size)return '<p>Sem leituras para estas datas de confirmação. Consulte as métricas de uma publicação automática.</p>'
    const html=[...grouped.values()].sort((a,b)=>a.label.localeCompare(b.label)).map(g=>{
      const avg=i=>g.totals[i]/g.counts[i]
      const summary=i=>g.counts[i]?fmt.format(avg(i))+' ('+g.counts[i]+')':'—'
      const delta=g.counts.every(Boolean)?fmt.format(avg(0)-avg(1)):'—'
      return `<tr><th>${esc(g.label)}</th><td>${esc(g.network)}</td><td>${esc(g.metric)}</td><td>${summary(0)}</td>${valid?'<td>'+summary(1)+'</td><td>'+delta+'</td>':''}</tr>`
    }).join('')
    return `<h3>Audiência por data de confirmação</h3>
      <p>Média por publicação e quantidade entre parênteses. Última leitura acumulada de cada publicação. Conteúdos mais antigos tiveram mais tempo de exposição. Ausência de dados aparece como traço.</p>
      <p>${valid?'Comparação com '+earlier+' a '+add(start,-1)+' · diferença absoluta entre as médias.':'Escolha datas de início e fim para comparar com o período anterior.'}</p>
      <div class="scroll-x insight-table"><table><thead><tr><th>Grupo</th><th>Conta</th><th>Métrica</th><th>Seleção</th>${valid?'<th>Anterior</th><th>Diferença</th>':''}</tr></thead><tbody>${html}</tbody></table></div>`
  }
  const matches=p=>(!$('#network').value||$('#network').value===p.platform)&&(!$('#status').value||$('#status').value===p.status)&&(!$('#dest').value||$('#dest').value===p.destination)&&(!$('#brand').value||$('#brand').value===p.brand)
  const panel=$('#results'),dlg=$('dialog')
  let shown=[],visibleCount=60
  const mutable=p=>['scheduled','failed','paused','manual'].includes(p.status)
  const renderCard=(p,compact=false)=>`<div class="publication ${p.platform}" draggable="${mutable(p)}" data-pid="${p.id}">
    ${!compact&&mutable(p)?'<input aria-label="Selecionar" type="checkbox" value="'+p.id+'">':''}
    <button type="button" data-open="${p.id}">
    ${compact?'':'<img loading="lazy" alt="" src="/api/media/'+fileName(p.media_id)+'/thumb">'}
    <span><strong>${compact?local(p.due).slice(11):show(p.due)} · ${p.platform}</strong>
    <span>${esc(p.title)}</span><small>${esc(postAccount(p))} · ${labels[p.status]}</small></span></button></div>`
  function draw(){
    zone=$('[name=tz]').value
    const view=$('#agendaView')?.value||'Lista'
    let start=$('#from')?.value||'', finish=$('#to')?.value||'', offset=0
    if(calendar&&view!=='Lista'){
      start=$('#when').value||day(Date.now())
      if(view==='Mês'){
        start=start.slice(0,8)+'01'
        offset=new Date(start).getUTCDay()
        finish=add(add(start,32).slice(0,8)+'01',-1)
      }else if(view==='Semana'){
        start=add(start,-new Date(start).getUTCDay())
        finish=add(start,6)
      }else finish=add(start,view==='Dia'?0:13)
    }
    shown=data.filter(p=>matches(p)&&(!start||day(p.due)>=start)&&(!finish||day(p.due)<=finish))
    if(reports){
      const totals=(a,s)=>a.filter(p=>p.status===s).length
      const summary=a=>[a.length,...['published','manual_done','failed','uncertain','scheduled'].map(s=>totals(a,s))].map(n=>'<td>'+n+'</td>').join('')
      const group=(name,a)=>'<tr><th>'+name+'</th>'+summary(a)+'</tr>'
      let prior=''
      if(start&&finish&&finish>=start){
        const diff=(Date.parse(finish)-Date.parse(start))/86400000+1
        const prev=add(start,-diff)
        prior=group('Período anterior · '+prev+' a '+add(start,-1),data.filter(p=>day(p.due)>=prev&&day(p.due)<start&&(!$('#network').value||$('#network').value===p.platform)&&(!$('#dest').value||$('#dest').value===p.destination)&&(!$('#status').value||$('#status').value===p.status)&&(!$('#brand').value||$('#brand').value===p.brand)))
      }
      const confirmed=shown.filter(p=>p.status==='published')
      const audience=confirmed.map(p=>`<p>${esc(p.title)} · ${p.platform} · ${show(p.due)} <button data-query="${p.id}">Consultar métricas</button> ${observed[p.id]?'<button data-history="'+p.id+'">Histórico</button> '+show(observed[p.id]*1000)+' · ':''}${metrics[p.id]?Object.entries(metrics[p.id]).map(([k,v])=>esc(k)+' '+v).join(' · ')||'Sem dados disponíveis':''}</p>`).join('')
      panel.innerHTML=`<div class="card"><h3>Operação por data programada</h3><div class="scroll-x"><table><thead><tr><th>Rede ou período</th><th>Total</th><th>Via API</th><th>Manuais concluídos</th><th>Falhas</th><th>Incertos</th><th>Agendados</th></tr></thead>
      <tbody>${group('Seleção',shown)}${prior}${Object.keys(net).map(n=>group(n,shown.filter(p=>p.platform===n))).join('')}</tbody></table></div>${compareAudience(start,finish)}<h3>Coleta sob demanda</h3>${audience||'<p>Sem métricas de audiência sincronizadas. Alcance e engajamento não podem ser estimados.</p>'}</div>`
      return
    }
    if(view==='Lista'||view==='Linha do tempo'||view==='Dia'){
      let last=''
      panel.innerHTML='<p>'+shown.length+' registro(s) · '+esc(zone)+'</p>'+shown.slice(0,visibleCount).map(p=>{
        const key=day(p.due), head=last!==key&&view==='Linha do tempo'?'<h3>'+key.split('-').reverse().join('/')+'</h3>':''
        last=key
        return head+renderCard(p)
      }).join('')+(shown.length>visibleCount?'<button id="more">Mostrar mais</button>':'')+(!shown.length?'<div class="card">Sem publicações para estes filtros.</div>':'')
      if($('#more'))$('#more').onclick=()=>{visibleCount+=100;draw()}
    }else{
      const groups={}
      for(const p of shown)(groups[day(p.due)]??=[]).push(p)
      let html=['Dom','Seg','Ter','Qua','Qui','Sex','Sáb'].map(d=>'<b>'+d+'</b>').join('')+'<div></div>'.repeat(offset)
      for(let d=start;d<=finish;d=add(d,1)){
        const list=groups[d]||[]
        html+=`<section data-day="${d}" class="${d===day(Date.now())?'is-today':''}"><button data-date="${d}">${d.slice(-2)} · ${list.length}</button>${list.slice(0,3).map(p=>renderCard(p,true)).join('')}${list.length>3?'<button data-date="'+d+'">+'+(list.length-3)+' itens</button>':''}</section>`
      }
      panel.innerHTML='<div class="scroll-x"><div class="week-grid">'+html+'</div></div>'
    }
  }
  const mutate=async(ids,action,extra={})=>{
    if(!ids.length)return toast('Selecione publicações na lista.')
    const result=await api('/api/posts/edit',{ids,action,tz:zone,...extra})
    if(dlg.open)dlg.close()
    toast(result.count+' alteração(ões) salva(s)')
    go(page)
  }
  $('#new').onclick=()=>go('create')
  $('#csv').onclick=()=>{
    const columns=['title','due','platform','status','account','description','actual','remote_id','url','attempts','reason','brand']
    const quote=x=>'"'+String(x??'').replace(/^[\s]*[=+@-]/,"'$&").replaceAll('"','""')+'"'
    const keys=[...new Set(shown.flatMap(p=>Object.keys(metrics[p.id]||{})))]
    const csv=['Título;Data UTC;Rede;Status;Conta;Legenda;Conclusão UTC;ID remoto;Link;Tentativas;Detalhes;Marca'+keys.map(k=>';'+quote(k)).join(''),...shown.map(p=>columns.map(k=>quote(k==='status'?labels[p.status]:k==='account'?postAccount(p):p[k])).concat(keys.map(k=>quote(metrics[p.id]?.[k]))).join(';'))].join('\r\n')
    const a=document.createElement('a')
    a.href=URL.createObjectURL(new Blob(['\ufeff'+csv],{type:'text/csv;charset=utf-8'}));a.download='ZFlow-publicacoes.csv';a.click()
    setTimeout(()=>URL.revokeObjectURL(a.href),30000)
  }
  if(calendar){
    const when=$('#when')
    when.value=day(Date.now())
    const step=n=>{
      const view=$('#agendaView').value, base=when.value||day(Date.now())
      when.value=view==='Mês'?add(base.slice(0,8)+'01',n>0?32:-1).slice(0,8)+'01':add(base,n*(view==='Semana'?7:view==='Linha do tempo'?14:1))
      if(view==='Lista')$('#agendaView').value='Dia'
      draw()
    }
    $('#prev').onclick=()=>step(-1);$('#next').onclick=()=>step(1)
    $('#today').onclick=()=>{when.value=day(Date.now());draw()}
  }
  all('.card select,.card input').forEach(i=>i.onchange=()=>{visibleCount=60;draw()})
  draw()
  if(reports){
    panel.onclick=safe(async e=>{
      const history=e.target.dataset.history
      if(history){
        const p=data.find(p=>p.id===history)
        dlg.innerHTML='<button id="done">Fechar</button><h2>'+esc(p.title)+'</h2><div id="samples"></div><button id="older">Mais antigas</button>'
        $('#done').onclick=()=>dlg.close()
        let before=null
        const load=async()=>{
          const result=await api('/api/social/insights/'+history+(before?'?before='+before:''))
          $('#samples').insertAdjacentHTML('beforeend',result.items.map(r=>'<p>'+show(r.at*1000)+' · '+Object.entries(r.metrics).map(([k,v])=>esc(k)+' '+fmt.format(v)).join(' · ')+'</p>').join(''))
          before=result.before
          $('#older').hidden=!before
        }
        $('#older').onclick=safe(load)
        await load()
        dlg.showModal()
        return
      }
      const id=e.target.dataset.query
      if(!id)return
      e.target.disabled=true
      let r
      try{r=await api('/api/social/metrics/'+id,{})}finally{e.target.disabled=false}
      if(!Object.keys(r.metrics).length)return toast('Sem métricas nesta consulta. Leituras anteriores preservadas.')
      metrics[id]=r.metrics
      observed[id]=r.at
      draw()
    })
    return
  }
  const ids=()=>all('#results input:checked').map(i=>i.value)
  $('#shift').onclick=safe(async()=>{
    const n=Number(prompt('Quantos dias deslocar? Valores negativos antecipam. As publicações voltarão a ficar agendadas.','1'))
    if(n&&Number.isInteger(n))await mutate(ids(),'shift',{days:n})
  })
  $('#pause').onclick=safe(()=>mutate(ids(),'pause'))
  panel.ondragstart=e=>{
    const card=e.target.closest('[data-pid]')
    if(card)e.dataTransfer.setData('text/plain',card.dataset.pid)
  }
  panel.ondragover=e=>{if(e.target.closest('[data-day]'))e.preventDefault()}
  panel.ondrop=safe(async e=>{
    e.preventDefault()
    const d=e.target.closest('[data-day]')?.dataset.day,p=data.find(x=>x.id===e.dataTransfer.getData('text/plain'))
    if(p&&d&&confirm('Reagendar para '+d+' mantendo a hora?'))await mutate([p.id],'move',{local:d+local(p.due).slice(10)})
  })
  panel.onclick=safe(async e=>{
    const b=e.target.closest('button')
    if(!b)return
    if(b.dataset.date){$('#agendaView').value='Dia';$('#when').value=b.dataset.date;draw();return}
    const p=data.find(x=>x.id===b.dataset.open)
    if(!p)return
    const path='/api/media/'+p.media_id+'/file'
    const events=await api('/api/posts/'+p.id+'/history')
    const m=mutable(p),dup=m||['published','manual_done'].includes(p.status)
    const url=/^https:\/\//i.test(p.url||'')?`<a href="${esc(p.url)}" target="_blank" rel="noopener noreferrer">Ver publicação</a>`:''
    dlg.innerHTML=`<button data-action="close">Fechar</button><h2>${esc(p.title)}</h2>
      <p>${p.platform} · ${esc(postAccount(p))} · ${labels[p.status]}</p>
      <video controls playsinline preload="metadata" src="${path}"></video>
      <p>${esc(p.description)}</p>
      <p>Previsto · ${show(p.due)}<br>Efetivo · ${p.actual?show(p.actual):'Pendente'}<br>Tentativas · ${p.attempts}<br>${esc(p.reason)} ${esc(p.remote_id||'')} ${url}</p>
      ${m?`<div class="row">${btn('cancel','Cancelar')}${btn('pause','Pausar')}${p.status==='paused'?btn('resume','Retomar'):''}${p.status!=='manual'?btn('assist','Passar para assistida agora'):''}</div>`:''}
      ${dup?`<label>Novo horário · ${esc(zone)}<input type="datetime-local" value="${local(p.due)}"></label><div class="row">${m?btn('move','Reagendar'):''}${btn('duplicate','Duplicar em novo horário')}</div>`:''}
      ${p.status==='manual'?`<h3>Publicação assistida</h3><p>Confira se a conta aberta na rede corresponde ao perfil escolhido. O estúdio não troca a sessão da rede.</p><p>${net[p.platform][1]}</p>
      <div class="row"><a href="${path}?download=true" download>Baixar vídeo</a><a href="${net[p.platform][0]}" target="_blank" rel="noopener noreferrer">Abrir ${p.platform}</a></div>
      <div class="row">${btn('title','Copiar título')}${btn('description','Copiar legenda')}${btn('tags','Copiar hashtags')}</div>`:''}
      ${['manual','uncertain'].includes(p.status)?`<label>Link da publicação conferida<input type="url" placeholder="https://"></label>${btn(p.status==='manual'?'confirm':'reconcile','Registrar confirmação manual')}`:''}
      <h3>Histórico</h3>${events.map(x=>`<p>${show(x.at)} · ${labels[x.status]} · ${esc(x.detail)}</p>`).join('')}`
    dlg.onclose=()=>dlg.replaceChildren()
    dlg.showModal()
    dlg.onclick=safe(async ev=>{
      const a=ev.target.dataset.action
      if(!a)return
      if(a==='close')return dlg.close()
      if(['title','description','tags'].includes(a)){
        if(!p[a])return alert('Este campo está vazio.')
        await navigator.clipboard.writeText(p[a]);ev.target.textContent='Copiado';return
      }
      if(confirm('Confirmar alteração de “'+p.title+'”?')){
        try{await mutate([p.id],a,{local:dlg.querySelector('[type=datetime-local]')?.value||null,url:dlg.querySelector('[type=url]')?.value||''})}
        catch(err){alert(err.message)}
      }
    })
  })
}
