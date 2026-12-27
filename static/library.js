// As transferências são sequenciais. A chave identifica a retomada e o servidor
// calcula o SHA-256 completo antes de cadastrar um arquivo na biblioteca.
async function uploadKey(file) {
  const info = new TextEncoder().encode(JSON.stringify([file.name,file.size,file.lastModified,file.webkitRelativePath]))
  const bytes = new Blob([info,file.slice(0,65536),file.slice(-65536)])
  const digest = await crypto.subtle.digest('SHA-256',await bytes.arrayBuffer())
  return Array.from(new Uint8Array(digest),v=>v.toString(16).padStart(2,'0')).join('')
}

async function mediaZip(ids,button) {
  if(!ids.length) return toast('Selecione ao menos um arquivo.')
  const label=button.textContent
  button.disabled=true
  button.textContent='Preparando ZIP…'
  try {
    const r=await api('/api/export',{ids})
    const a=document.createElement('a')
    a.href=r.url
    a.download='Z-Flow.zip'
    a.click()
  } catch(e){toast(e.message)}
  finally {button.disabled=false;button.textContent=label}
}

function libraryFields(data={}) {
  const fields={project:'Pasta ou projeto',category:'Categoria',tags:'Tags',author:'Autor ou créditos',origin:'Link de referência ou origem'}
  return Object.entries(fields).map(([k,label])=>'<label>'+label+'<input maxlength="500" name="'+k+'" value="'+esc(String(data[k]||''))+'"></label>').join('')
}

function imports(root) {
  const find=id=>root.querySelector('#imp-'+id)
  root.innerHTML='<div class="stack"><section class="card stack">'+
    '<div class="dropzone" id="imp-zone">'+icon("import")+'<h2>Arraste seus vídeos para cá</h2>'+
    '<p>MP4, MOV, WebM, MKV, AVI ou M4V · até '+size(state.limit)+' por vídeo</p>'+
    '<div class="row" style="justify-content:center"><button id="imp-pick" class="primary">Escolher vídeos</button><button id="imp-dir">Selecionar pasta</button></div></div>'+
    '<input hidden type="file" id="imp-files" multiple accept=".mp4,.mov,.webm,.mkv,.avi,.m4v">'+
    '<input hidden type="file" id="imp-folder" multiple webkitdirectory>'+
    '<form class="grid" id="imp-meta">'+libraryFields()+'</form>'+
    '<small>O link registra a origem. Para usar um vídeo de rede social ou do Drive, selecione o arquivo autorizado.</small>'+
    '<label><input type="checkbox" id="imp-rights"> Tenho autorização para usar os vídeos selecionados.</label>'+
    '<div class="between"><strong id="imp-count">Nenhum arquivo selecionado</strong><div class="row">'+
    '<button id="imp-clear" disabled>Limpar</button><button id="imp-send" class="primary" disabled>Importar vídeos</button>'+
    '<button id="imp-stop" hidden>Pausar envio</button></div></div>'+
    '<small>Se a conexão cair, selecione os mesmos arquivos para retomar os envios interrompidos.</small>'+
    '<div id="imp-items" class="stack" aria-live="polite"></div></section>'+
    '<div class="row">'+link('library','Abrir biblioteca')+link('editor','Editar seleção')+'</div></div>'
  const references=document.createElement('details')
  references.className='card'
  references.innerHTML='<summary>Links de referência</summary><p>Guarde links para consultar depois, sem baixar conteúdo de terceiros.</p><form class="row"><label>Endereço HTTPS<input type="url" maxlength="500" placeholder="https://…" required></label><button>Guardar link</button></form><div class="stack"></div>'
  root.firstElementChild.append(references)
  const refInput=references.querySelector('input')
  const links=()=>Array.isArray(state.settings.references)?state.settings.references:[]
  function showLinks(){
    const list=references.querySelector('.stack')
    list.replaceChildren()
    links().forEach((url,index)=>{
      if(typeof url!=='string'||!url.startsWith('https://'))return
      const row=document.createElement('div')
      row.className='row'
      const a=document.createElement('a')
      a.href=url;a.target='_blank';a.rel='noopener noreferrer';a.textContent=url
      const use=document.createElement('button')
      use.textContent='Usar como origem'
      use.onclick=()=>{find('meta').elements.origin.value=url;toast('Origem preenchida.')}
      const remove=document.createElement('button')
      remove.textContent='Remover'
      remove.onclick=async()=>{await saveSettings({references:links().filter((_,i)=>i!==index)});showLinks()}
      row.append(a,use,remove);list.append(row)
    })
  }
  references.querySelector('form').onsubmit=async e=>{
    e.preventDefault()
    const url=new URL(refInput.value)
    if(url.protocol!=='https:'||url.username||url.password)return toast('Use um link HTTPS sem credenciais.')
    await saveSettings({references:[...new Set([url.href,...links()])]})
    refInput.value='';showLinks()
  }
  showLinks()
  find('meta').onsubmit=e=>e.preventDefault()
  const files=new Map()
  let stop=false
  const zone=find('zone')
  const pending=()=>[...files.values()].filter(item=>!item.done)
  function update(){
    const list=pending()
    find('count').textContent=list.length+' pendente(s) · '+size(list.reduce((n,i)=>n+i.file.size,0))
    find('send').disabled=uploading||!list.length||!find('rights').checked
    find('clear').disabled=uploading||!files.size
    find('stop').hidden=!uploading
    for(const id of ['pick','dir','rights']) find(id).disabled=uploading
    find('meta').querySelectorAll('input').forEach(el=>el.disabled=uploading)
  }
  function add(list){
    if(uploading)return
    let skipped=0
    for (const file of list) {
      if(!/\.(mp4|mov|avi|webm|mkv|m4v)$/i.test(file.name)||!file.size||file.size>state.limit){
        skipped++
        continue
      }
      const k=JSON.stringify([file.webkitRelativePath||file.name,file.size,file.lastModified])
      if(files.has(k))continue
      const el=document.createElement('div')
      el.className='card'
      el.innerHTML='<div class="between"><strong>'+esc(file.name)+'</strong><button type="button">Remover</button></div><progress value="0" max="100"></progress> <small>'+size(file.size)+'</small>'
      find('items').append(el)
      const item={file,progress:el.querySelector('progress'),label:el.querySelector('small'),done:false}
      el.querySelector('button').onclick=()=>{if(!uploading){files.delete(k);el.remove();update()}}
      files.set(k,item)
    }
    if(skipped)toast(skipped+' arquivo(s) ignorado(s) por formato ou tamanho.')
    update()
  }
  if(!('webkitdirectory' in find('folder')))find('dir').hidden=true
  for(const [button,input] of [['pick','files'],['dir','folder']]){
    find(button).onclick=()=>find(input).click()
    find(input).onchange=e=>{add(e.target.files);e.target.value=''}
  }
  zone.ondragover=e=>{e.preventDefault();zone.classList.add('chosen')}
  zone.ondragleave=()=>zone.classList.remove('chosen')
  zone.ondrop=e=>{e.preventDefault();zone.classList.remove('chosen');add(e.dataTransfer.files)}
  find('rights').onchange=update
  find('clear').onclick=()=>{files.clear();find('items').replaceChildren();update()}
  find('stop').onclick=()=>{stop=true;find('stop').disabled=true}
  find('send').onclick=async()=>{
    if(uploading||!find('rights').checked)return
    const meta=Object.fromEntries(new FormData(find('meta')))
    stop=false;uploading=true;find('stop').disabled=false;update()
    let ok=0,failed=0,duplicates=0
    try {
      for(const item of pending()){
        if(stop||!state)break
        const {file,label,progress}=item
        try {
          label.textContent='Verificando envio anterior…'
          const key=await uploadKey(file)
          const url='/api/upload/'+key
          let pos=(await api(url)).offset
          let errors=0
          while(pos<file.size&&!stop){
            const body=new FormData()
            body.append('file',file.slice(pos,pos+8*1024*1024),file.name)
            try{
              const r=await api(url+'?offset='+pos+'&total='+file.size,body)
              pos=r.offset
              errors=0
            }catch(e){
              if(!state||++errors>2)throw e
              label.textContent='Reconectando…'
              await new Promise(resolve=>setTimeout(resolve,800*errors))
              pos=(await api(url)).offset
            }
            progress.value=100*pos/file.size
            label.textContent=size(pos)+' de '+size(file.size)
          }
          if(stop){label.textContent='Pausado · pronto para retomar';break}
          label.textContent='Conferindo vídeo e gerando miniatura…'
          const r=await api('/api/finish/'+key,{...meta,name:file.name,size:file.size,authorized:true})
          selected.add(r.id)
          item.done=true;progress.value=100
          if(r.duplicate){duplicates++;label.textContent='Já existe · original preservado'}
          else {ok++;label.textContent='Importado'}
        } catch(e) {failed++;label.textContent=e.message||'Falha de envio. Tente novamente.'}
      }
      if(state)state=await api('/api/state')
      toast(ok+' importado(s) · '+duplicates+' repetido(s) · '+failed+' falha(s)'+(stop?' · pausado':''))
    }catch(e){toast(e.message)}
    finally{uploading=false;update()}
  }
}

function library(root){
  if(!state.media.length){
    root.innerHTML=empty('library','Sua biblioteca está vazia','Importe um vídeo para começar.',link('import','Importar vídeos','primary'))
    return
  }
  const q=id=>root.querySelector('#lib-'+id)
  const originals=new Set(state.media.map(m=>m.id))
  for(const id of selected) if(!originals.has(id))selected.delete(id)
  const visibleIds=()=>state.media.filter(m=>selected.has(m.id)).map(m=>m.id)
  const categories=[...new Set(state.media.map(m=>m.category).filter(Boolean))].sort()
  const projects=[...new Set(state.media.map(m=>m.project).filter(Boolean))].sort()
  const options=list=>list.map(v=>'<option>'+esc(v)+'</option>').join('')
  root.innerHTML='<div class="stack"><div class="card stack">'+
    '<div class="grid"><label>Pesquisar<input type="search" id="lib-query" placeholder="Nome, autor ou tags"></label>'+
    '<label>Coleção<select id="lib-filter"><option value="active">Ativos</option><option value="fav">Favoritos</option><option value="archived">Arquivados</option><option value="duplicate">Repetidos</option><option value="ready">Exportados</option><option value="pending">Sem exportação</option><option value="all">Todos</option></select></label>'+
    '<label>Pasta<select id="lib-project"><option value="">Todas</option>'+options(projects)+'</select></label>'+
    '<label>Categoria<select id="lib-category"><option value="">Todas</option>'+options(categories)+'</select></label>'+
    '<label>Orientação<select id="lib-format"><option value="">Todas</option>'+options(['Vertical','Horizontal','Quadrado'])+'</select></label>'+
    '<label>Ordenar<select id="lib-sort"><option value="new">Recentes</option><option value="name">Nome</option><option value="size">Maior tamanho</option><option value="duration">Maior duração</option></select></label></div>'+
    '<div class="between"><strong id="lib-total"></strong><div class="row"><button id="lib-view">Modo lista</button><button id="lib-all">Selecionar resultados</button><button id="lib-clear">Limpar seleção</button>'+link('import','Importar','primary')+'</div></div>'+
    '<div class="row" id="lib-tools"><button id="lib-edit" class="primary">Editar seleção</button><button id="lib-create">Programar</button><button id="lib-zip">Baixar ZIP</button><button id="lib-archive">Arquivar</button><button id="lib-unarchive">Restaurar</button></div></div>'+
    '<div class="grid files" id="lib-list"></div></div>'
  const ready=new Set(state.jobs.filter(j=>j.status==='ready').map(j=>j.media_id))
  let results=[]
  function counts(){
    const count=visibleIds().length
    q('total').textContent=results.length+' vídeo(s) · '+count+' selecionado(s) ao todo'
    q('tools').querySelectorAll('button').forEach(el=>el.disabled=!count)
  }
  function draw(){
    const query=q('query').value.trim().toLocaleLowerCase('pt-BR')
    const filter=q('filter').value
    const sort=q('sort').value
    results=state.media.filter(m=>{
      if(![m.name,m.tags,m.category,m.author,m.project,m.origin].join(' ').toLocaleLowerCase('pt-BR').includes(query))return false
      if(q('category').value&&m.category!==q('category').value)return false
      if(q('project').value&&m.project!==q('project').value)return false
      if(q('format').value&&m.orientation!==q('format').value)return false
      return {active:!m.archived,archived:m.archived,fav:m.favorite,duplicate:m.duplicate,ready:ready.has(m.id),pending:!ready.has(m.id),all:true}[filter]
    })
    if(sort==='name')results.sort((a,b)=>a.name.localeCompare(b.name,'pt-BR'))
    else if(sort!=='new')results.sort((a,b)=>b[sort]-a[sort])
    q('list').innerHTML=results.map((m,i)=>{
      const url='/api/media/'+m.id
      return '<article class="card stack '+(selected.has(m.id)?'chosen':'')+'" data-index="'+i+'">'+
        '<div class="between"><label><input type="checkbox" '+(selected.has(m.id)?'checked':'')+'> Selecionar</label>'+
        '<button class="ghost" data-do="fav" aria-label="Favoritar" aria-pressed="'+!!m.favorite+'">'+(m.favorite?'★':'☆')+'</button></div>'+
        '<video class="thumb" controls playsinline preload="none" poster="'+url+'/thumb" src="'+url+'/file"></video>'+
        '<div><h3>'+esc(m.name)+'</h3><small>'+m.width+' × '+m.height+' · '+m.duration.toFixed(1)+' s · '+size(m.size)+' · '+(ready.has(m.id)?'Exportado':'Original')+'</small></div>'+
        '<div class="row"><button data-do="edit">Editar</button><a class="btn" href="'+url+'/file?download=true">Baixar</a></div>'+
        '<details><summary>Detalhes e organização</summary><p>'+esc(m.codec||'')+' · '+m.fps+' fps · '+esc(m.aspect||'')+' · '+(m.audio?esc(m.audio_codec||'Com áudio'):'Sem áudio')+' · '+Math.round(m.bitrate/1000)+' kb/s · '+m.rotation+'°<br>'+stamp(m.created*1000)+'</p>'+
        '<form class="stack">'+libraryFields(m)+'<label><input name="authorized" type="checkbox" '+(m.authorized?'checked':'')+'> Uso autorizado</label><button>Salvar informações</button></form></details></article>'
    }).join('')||'<p>Nenhum vídeo corresponde aos filtros.</p>'
    counts()
  }
  async function patch(ids,body){
    try{
      await api('/api/metadata',{ids,...body})
      for(const m of state.media)if(ids.includes(m.id))Object.assign(m,body)
      toast(body.authorized===false?'Uso retirado. Agendamentos pendentes foram pausados.':'Biblioteca atualizada.')
      draw()
    }catch(e){toast(e.message)}
  }
  q('list').onchange=e=>{
    if(!e.target.matches('input[type="checkbox"]:not([name])'))return
    const card=e.target.closest('article')
    const m=results[+card.dataset.index]
    if(e.target.checked)selected.add(m.id);else selected.delete(m.id)
    card.classList.toggle('chosen',e.target.checked);counts()
  }
  q('list').onclick=e=>{
    const b=e.target.closest('[data-do]')
    if(!b)return
    const m=results[+b.closest('article').dataset.index]
    if(b.dataset.do==='fav')patch([m.id],{favorite:!m.favorite})
    else {selected.clear();selected.add(m.id);go('editor')}
  }
  q('list').onsubmit=e=>{
    e.preventDefault()
    const m=results[+e.target.closest('article').dataset.index]
    const b=Object.fromEntries(new FormData(e.target))
    patch([m.id],{...b,authorized:!!b.authorized})
  }
  for(const k of ['filter','category','project','format','sort']) q(k).onchange=draw
  q('query').oninput=draw
  q('view').onclick=e=>{
    const compact=q('list').classList.contains('files')
    q('list').className=compact?'stack compact':'grid files'
    e.currentTarget.textContent=compact?'Modo grade':'Modo lista'
  }
  q('all').onclick=()=>{results.forEach(m=>selected.add(m.id));draw()}
  q('clear').onclick=()=>{selected.clear();draw()}
  q('edit').onclick=()=>go('editor')
  q('create').onclick=()=>go('create')
  q('zip').onclick=e=>mediaZip(visibleIds(),e.currentTarget)
  q('archive').onclick=()=>patch(visibleIds(),{archived:true})
  q('unarchive').onclick=()=>patch(visibleIds(),{archived:false})
  draw()
}

function queue(root){
  const names={queued:'Aguardando',running:'Renderizando',failed:'Falhou',ready:'Concluído',canceled:'Cancelado'}
  const action=(key,label)=>'<button data-action="'+key+'">'+label+'</button>'
  const ready=state.jobs.filter(j=>j.status==='ready')
  root.innerHTML='<div class="stack"><div class="card between"><div><h2>'+state.jobs.length+' tarefa(s) · '+ready.length+' pronta(s)</h2><small>'+
    (state.paused?'Novas tarefas pausadas. A atual pode terminar.':state.worker?'Processamento em segundo plano ativo.':'Inicie o worker para processar a fila.')+
    '</small></div><div class="row">'+(state.paused?action('resume','Retomar fila'):action('pause','Pausar fila'))+action('refresh','Atualizar')+
    (ready.length?action('zip','Baixar prontas em ZIP'):'')+'</div></div>'+
    (state.jobs.map(j=>{
      const active=['queued','running'].includes(j.status)
      const elapsed=j.started&&j.status!=='queued'?Math.max(0,Math.round((j.finished||Date.now()/1000)-j.started)):0
      const eta=j.status==='running'&&j.progress>0?Math.ceil(elapsed*(100-j.progress)/j.progress):0
      return '<article class="card between" data-job="'+j.id+'"><div class="row"><img alt="" loading="lazy" width="84" height="76" style="object-fit:cover;border-radius:10px" src="/api/media/'+j.media_id+'/thumb"><div>'+
        '<h3>'+esc(j.name)+'</h3><small>'+names[j.status]+' · '+j.attempts+' tentativa(s) · prioridade '+j.priority+' · '+elapsed+' s'+(eta?' · cerca de '+eta+' s restantes':'')+'</small><br>'+
        '<progress max="100" value="'+j.progress+'"></progress> '+Math.round(j.progress)+'%'+
        (j.error?'<p role="alert">'+esc(j.error)+'</p>':'')+'</div></div><div class="row">'+
        (j.status==='queued'?action('priority','Priorizar'):'')+
        (active?action('cancel','Cancelar'):j.status==='ready'?'<a class="btn primary" href="/api/media/'+j.id+'/file?download=true">Baixar MP4</a>'+action('schedule','Programar'):action('retry','Reprocessar'))+
        '</div></article>'
    }).join('')||empty('queue','Fila vazia','Escolha um vídeo e exporte pelo estúdio.',link('library','Abrir biblioteca')))+'</div>'
  if(state.jobs.some(j=>j.status==='queued'||j.status==='running')){
    const anchor=root.firstElementChild
    async function poll(){
      if(!anchor.isConnected||page!=='queue'||!state)return
      if(anchor.querySelector('button:disabled')||document.hidden){setTimeout(poll,3000);return}
      try {
        const next=await api('/api/state')
        if(!anchor.isConnected||page!=='queue'||!state)return
        if(anchor.querySelector('button:disabled')){setTimeout(poll,3000);return}
        const focus=document.activeElement
        const button=anchor.contains(focus)?focus.dataset.action:null
        const id=focus.closest('[data-job]')?.dataset.job
        state=next
        queue(root)
        if(button)root.querySelector((id?'[data-job="'+id+'"] ':'')+'[data-action="'+button+'"]')?.focus({preventScroll:true})
      }catch(e){if(anchor.isConnected){toast(e.message);setTimeout(poll,9000)}}
    }
    setTimeout(poll,3000)
  }
  root.querySelectorAll('[data-action]').forEach(el=>el.onclick=async()=>{
    const key=el.dataset.action
    const id=el.closest('[data-job]')?.dataset.job
    if(key==='refresh')return navigate()
    if(key==='schedule'){selected.clear();selected.add(id);go('create');return}
    if(key==='zip')return mediaZip(ready.map(j=>j.id),el)
    el.disabled=true
    try{await api('/api/queue',{action:key,id});await navigate()}
    catch(e){toast(e.message);el.disabled=false}
  })
}
