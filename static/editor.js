// Os modelos são cópias. A fila recebe todos os parâmetros da versão escolhida.
async function editor(root) {
  const q = selector => root.querySelector(selector)
  const by = id => q('#ze-'+id)
  const media = state.media
  const defaults = {
    width:1080,height:1920,mode:'fit',margin:48,radius:24,avatar:88,header:0,gap:20,
    bg:'#10151f',fg:'#ffffff',muted:'#94a3b8',accent:'#7657ff',font:'sans',
    profile:true,pinText:false,background:'',name:'',handle:'',headline:'',footer:'',logo:'',nameSize:38,userSize:29,
    titleSize:40,footerSize:34,zoom:1,x:50,y:50,blur:24,border:0,shadow:0,start:0,end:0,
    rotation:0,volume:100,speed:1,srt:'',subSize:60,subOffset:16,subColor:'#ffffff',
    words:6,outline:3,subShadow:1,karaoke:false,fade:false,box:false,
    description:'',cta:'',link:'',template:'Perfil escuro'
  }
  const presets = [
    ['Perfil claro',{bg:'#ffffff',fg:'#152038',muted:'#52617a'}],
    ['Perfil escuro',{}],
    ['Minimalista',{margin:88,radius:0,bg:'#e8e5de',fg:'#26221c',font:'serif',muted:'#645c54'}],
    ['Fundo desfocado',{mode:'blur',profile:false,margin:0,radius:0}],
    ['Manchete',{titleSize:82,margin:58,bg:'#232c7e',header:380,profile:false}],
    ['Notícias',{accent:'#f33145',border:8,radius:0,bg:'#101e42',titleSize:65,header:312}],
    ['Curiosidades',{mode:'gradient',accent:'#43237e',fg:'#fdf073',titleSize:64,radius:48}],
    ['Entretenimento',{mode:'gradient',accent:'#cc195f',bg:'#400670',border:6,radius:70,titleSize:56}],
    ['Educativo',{bg:'#ecfff6',fg:'#073b38',muted:'#147970',accent:'#008d74',font:'mono',shadow:16}],
    ['Produtos e afiliados',{bg:'#fff1e4',fg:'#342218',muted:'#846248',accent:'#fa7126',shadow:35,margin:70}],
    ['Comentário autoral',{font:'serif',titleSize:65,margin:80,bg:'#201c1c',fg:'#fff9ed',header:390}],
    ['Vertical limpo',{profile:false,margin:0,radius:0,mode:'fill',headline:'',footer:''}]
  ]
  let config = {...defaults,...state.settings.editor}
  let kits = [...(state.settings.brands||[])]
  let saved = [...(state.settings.templates||[])]
  const ids = media.filter(m=>selected.has(m.id)).map(m=>m.id)
  if (!ids.length && media.length) ids.push(media[0].id)
  let current = ids[0]
  let mode = page==='templates'?'templates':page==='brand'?'brand':'compose'
  let preset = String([...presets.map(([name])=>name),...saved.map(s=>s.name)].indexOf(config.template))
  if(preset==='-1') preset='1'
  let kit = ''
  let dirty = false
  let batch = ids.length>1
  const button = (id,label,primary=false) => '<button type="button" id="ze-'+id+'"'+(primary?' class="ze-primary"':'')+'>'+label+'</button>'
  const option = (value,label,active) => '<option value="'+esc(String(value))+'"'+(String(active)===String(value)?' selected':'')+'>'+esc(String(label))+'</option>'
  function field(k,label,type='text',attrs='') {
    const head = '<label>'+label
    const input = ' data-key="'+k+'" id="ze-'+k+'" '
    if (Array.isArray(type)) return head+'<select'+input+'>'+type.map(([v,t])=>option(v,t,config[k])).join('')+'</select></label>'
    if (type==='area') return head+'<textarea'+input+attrs+'>'+esc(config[k]||'')+'</textarea></label>'
    if (type==='check') return '<label class="ze-check"><input type="checkbox"'+input+(config[k]?'checked':'')+'>'+label+'</label>'
    return head+'<input type="'+type+'"'+input+'value="'+esc(String(config[k]??''))+'" '+attrs+'></label>'
  }
  const num = (k,label,min,max,step=1) => field(k,label,'number','min="'+min+'" max="'+max+'" step="'+step+'" required')
  const line = (...children) => '<div class="ze-row">'+children.join('')+'</div>'
  const group = (title,html,open=false) => '<details'+(open?' open':'')+'><summary>'+title+'</summary><section>'+html+'</section></details>'
  const brandKeys = ['profile','name','handle','avatar','logo','bg','fg','muted','accent','font','description','cta','link','footer','nameSize','userSize','gap']
  const brand = () => Object.fromEntries(brandKeys.map(k=>[k,config[k]]))
  function panel() {
    const entries = presets.concat(saved.map(s=>[s.name,s.config]))
    const custom = Number(preset)>=presets.length
    const templates = group('Modelos visuais',
      '<label>Acervo<select id="ze-preset">'+entries.map(([name],i)=>option(i,(i<presets.length?'':'Meu · ')+name,preset)).join('')+'</select></label>'+
      line(button('apply','Aplicar modelo'),button('duplicate','Salvar cópia'))+
      (custom?line(button('update','Salvar edição'),button('rename','Renomear'),button('remove','Excluir')):'')+
      '<small>Personalize o texto e a marca abaixo. Para conferir a composição com seu vídeo, gere uma prévia.</small>',mode==='templates'||mode==='compose')
    const identity = group('Kit de marca',
      (kits.length?'<label>Marcas<select id="ze-kit">'+option('','Selecione',kit)+kits.map((s,i)=>option(i,s.name,kit)).join('')+'</select></label>':'')+
      field('profile','Exibir perfil','check')+line(field('name','Nome de exibição','text','maxlength="70"'),field('handle','@usuário','text','maxlength="60"'))+
      '<label>Foto ou logo circular<input id="ze-logo" type="file" accept="image/jpeg,image/png,image/webp"></label>'+
      (config.logo?line('<img class="ze-avatar" alt="Logo aplicada" src="/api/logo/'+encodeURIComponent(config.logo)+'">',button('clearLogo','Remover logo desta edição')):'')+
      line(field('bg','Fundo','color'),field('fg','Texto','color'),field('muted','Usuário','color'),field('accent','Destaque','color'))+
      field('font','Tipografia',[['sans','Sem serifa'],['serif','Serifada'],['mono','Monoespaçada']])+
      line(num('avatar','Logo',8,240),num('nameSize','Nome',8,90),num('userSize','Usuário',8,70))+
      field('description','Descrição da marca')+line(field('cta','Chamada para ação'),field('link','Link'))+
      line(button('saveKit','Salvar marca'),kit!==''?button('deleteKit','Excluir kit'):''),
      mode==='brand')
    const compose = group('Composição',
      field('headline','Texto superior','area','maxlength="180" placeholder="Inclua um comentário autoral"')+
      field('footer','Rodapé ou créditos','text','maxlength="100"')+
      field('pinText','Fixar textos nas bordas da tela','check')+
      line(num('titleSize','Título',8,96),num('footerSize','Rodapé',8,72),num('gap','Espaço',0,100))+
      '<label>Formato<select id="ze-format">'+['1080x1920','720x1280','1080x1080','1080x1350','1920x1080','Personalizado'].map(v=>option(v,v.replace('x',' × '),config.width+'x'+config.height)).join('')+'</select></label>'+
      line(num('width','Largura',128,3840,2),num('height','Altura',128,3840,2))+
      field('mode','Enquadramento',[['fit','Ajustar sem cortes'],['fill','Preencher com recorte'],['blur','Fundo desfocado'],['gradient','Fundo em degradê'],['smart','Recorte por contraste'],['image','Imagem personalizada']])+
      '<label>Imagem de fundo<input id="ze-background" type="file" accept="image/jpeg,image/png,image/webp"></label>'+
      (config.background?button('clearBg','Remover imagem desta edição'):'')+
      '<small>O recorte por contraste estima o foco pelo primeiro quadro. Confira se os rostos e textos continuam visíveis.</small>'+
      line(num('margin','Margens',0,300),num('radius','Cantos',0,200),num('header','Cabeçalho',0,900))+
      line(num('border','Moldura',0,40),num('shadow','Sombra',0,70),num('blur','Desfoque',1,100))+
      '<small>Medidas de estilo proporcionais ao lado menor de 1.080 px.</small>',mode==='compose')
    const trim = group('Corte, posição e áudio',
      line(num('start','Início (s)',0,86400,.01),num('end','Fim (s) · 0 = total',0,86400,.01))+
      line(num('speed','Velocidade ×',.5,2,.05),num('volume','Volume %',0,300))+
      line(num('zoom','Zoom ×',.25,4,.05),num('x','Posição X %',0,100),num('y','Posição Y %',0,100))+
      field('rotation','Giro horário',[0,90,180,270].map(v=>[v,v+'°'])))
    const subs = group('Legendas',
      '<label>Importar SRT ou WebVTT<input id="ze-load" type="file" accept=".srt,.vtt"></label>'+
      line('<label>Idioma<select id="ze-language"><option value="pt">Português</option><option value="auto">Automático</option></select></label>',button('transcribe','Transcrever'))+
      '<small>Transcrição requer o modelo local Whisper. Revise os horários no tempo do original.</small>'+
      field('srt','Revisar legendas','area','rows="7" maxlength="250000" placeholder="1&#10;00:00:00,000 --> 00:00:02,000&#10;Primeira fala"')+
      line(button('srtFile','Baixar SRT'),button('vttFile','Baixar VTT'))+
      line(field('subColor','Texto','color'),num('subSize','Tamanho',12,160),num('subOffset','Base %',0,90))+
      line(num('outline','Contorno',0,12),num('subShadow','Sombra',0,10),num('words','Palavras / linha',1,30))+
      field('box','Fundo sólido','check')+field('fade','Transição suave','check')+
      field('karaoke','Realce por palavra com tempo estimado','check'))
    return (mode==='brand'?identity+templates:templates+identity)+compose+trim+subs
  }
  function read() {
    root.querySelectorAll('[data-key]').forEach(el=>{
      const k=el.dataset.key
      config[k]=el.type==='checkbox'?el.checked:typeof defaults[k]==='number'?Number(el.value):el.value
    })
  }
  function bind(id,fn,event='click') {
    const el=by(id)
    if (!el) return
    el.addEventListener(event,async()=>{
      read()
      if(event==='click' && !by('form').reportValidity()) return
      el.disabled=true
      try {await fn(el)} catch(e){toast(e.message||'Não foi possível concluir.')} finally {el.disabled=false}
    })
  }
  function changed() {
    dirty=true
    if(by('status')) by('status').textContent='Alterações pendentes · gere outra prévia.'
  }
  function exportSub(vtt) {
    const parts=config.srt.trim().replace(/\r/g,'').split(/\n\s*\n/)
    const cues=[]
    for (const p of parts) {
      const lines=p.split('\n')
      const i=lines.findIndex(l=>l.includes('-->'))
      if(i===-1) continue
      const times=lines[i].match(/(?:\d+:)?\d{2}:\d{2}[.,]\d{3}/g)
      if(times?.length!==2) throw Error('Revise os tempos da legenda.')
      cues.push((vtt?'':(cues.length+1)+'\n')+times.map(t=>(t.split(':').length===2?'00:':'')+t.replace(/[.,]/,vtt?'.':',')).join(' --> ')+'\n'+lines.slice(i+1).join('\n'))
    }
    if(!cues.length) throw Error('Insira ao menos uma legenda com horário.')
    const a=document.createElement('a')
    a.href=URL.createObjectURL(new Blob([(vtt?'WEBVTT\n\n':'')+cues.join('\n\n')+'\n'],{type:'text/plain;charset=utf-8'}))
    a.download='legendas.'+(vtt?'vtt':'srt')
    a.click()
    setTimeout(()=>URL.revokeObjectURL(a.href),1000)
  }
  function draw() {
    root.innerHTML='<div class="ze"><div class="ze-view">'+(current?
      '<label>Vídeo de referência<select id="ze-current">'+media.map(m=>option(m.id,m.name,current)).join('')+'</select></label>'+
      '<div class="ze-stage"><video id="ze-video" controls playsinline preload="metadata" poster="/api/media/'+esc(current)+'/thumb" src="/api/media/'+esc(current)+'/file"></video></div>'+
      '<small id="ze-status">Original · '+esc(config.template||'Personalizado')+'</small>'+
      line(button('original','Original'),button('guides','Guias'),button('preview','Gerar prévia'))+
      '<small>Prévia dos primeiros 6 s do corte. As guias são aproximadas e não aparecem na exportação.</small>'+
      '<label class="ze-check"><input id="ze-batch" type="checkbox" '+(batch?'checked':'')+'>Aplicar à seleção da biblioteca ('+ids.length+')</label>'+
      button('export','Exportar MP4',true):
      '<h3>Veja o resultado com seu vídeo</h3><p>Você pode preparar marcas e modelos antes da primeira importação.</p>'+button('library','Abrir biblioteca'))+
      button('draft','Salvar ajustes')+'</div><form id="ze-form">'+panel()+'</form></div>'
    if(!['1080x1920','720x1280','1080x1080','1080x1350','1920x1080'].includes(config.width+'x'+config.height)) by('format').value='Personalizado'
    by('form').onsubmit=e=>e.preventDefault()
    by('form').addEventListener('input',changed)
    if(current) {
      const fit = () => {
        const v = by('video')
        if(v?.videoWidth && v.videoHeight){
          const w = Math.min(v.clientWidth, v.clientHeight*v.videoWidth/v.videoHeight)
          const h = Math.min(v.clientHeight, v.clientWidth*v.videoHeight/v.videoWidth)
          v.parentNode.style.setProperty('--ze-x', (v.clientWidth-w)/2+'px')
          v.parentNode.style.setProperty('--ze-y', (v.clientHeight-h)/2+'px')
        }
      }
      by('video').addEventListener('loadedmetadata',fit)
      new ResizeObserver(fit).observe(by('video'))
    }
    bind('batch',el=>{batch=el.checked},'change')
    bind('library',()=>go('library'))
    bind('current',el=>{current=el.value;if(!ids.includes(current))batch=false;draw()},'change')
    bind('preset',el=>{preset=el.value;mode='templates';draw()},'change')
    bind('kit',el=>{kit=el.value;if(kit!=='')Object.assign(config,kits[+kit].config);mode='brand';draw()},'change')
    bind('apply',()=>{
      const i=Number(preset)
      if(i<presets.length) {
        const [name,look]=presets[i]
        const keep=['name','handle','logo','description','cta','link','headline','footer','srt','start','end','volume','speed']
        config={...defaults,...Object.fromEntries(keep.map(k=>[k,config[k]])),...look,template:name}
      } else config={...defaults,...saved[i-presets.length].config}
      draw();toast('Modelo aplicado. Gere uma prévia para conferir.')
    })
    bind('saveKit',async()=>{
      const name=prompt('Nome do kit de marca',kits[kit]?.name||config.name)?.trim()
      if(!name)return
      const updated=kits.filter(s=>s.name!==name).concat({name,config:brand()})
      if(updated.length===kits.length&&!confirm('Atualizar esta marca?')) return
      await saveSettings({brands:updated,editor:config})
      kits=updated;kit=String(kits.length-1);mode='brand';draw();toast('Marca salva.')
    })
    bind('deleteKit',async()=>{
      if(!confirm('Excluir este kit? As exportações existentes serão mantidas.')) return
      const updated=kits.filter((_,i)=>i!==+kit)
      await saveSettings({brands:updated});kits=updated;kit='';mode='brand';draw()
    })
    for(const action of ['duplicate','update','rename','remove']) bind(action,async()=>{
      const i=+preset-presets.length
      const updated=saved.slice()
      if(action==='remove') {
        if(!confirm('Excluir o modelo salvo?')) return
        updated.splice(i,1);preset='1'
      } else {
        const name=action==='update'?saved[i].name:prompt('Nome do modelo',action==='rename'?saved[i].name:'')?.trim()
        if(!name)return
        const entry={name,config:{...(action==='rename'?saved[i].config:config),template:name,srt:'',start:0,end:0}}
        if(action==='duplicate'){updated.push(entry);preset=String(presets.length+updated.length-1)}
        else updated[i]=entry
      }
      await saveSettings({templates:updated});saved=updated;mode='templates';draw();toast('Acervo atualizado. Modelos não guardam cortes nem falas.')
    })
    bind('draft',async()=>{await saveSettings({editor:config});dirty=false;toast('Ajustes salvos.')})
    for(const k of ['width','height']) bind(k,()=>{by('format').value='Personalizado'},'change')
    bind('format',el=>{
      if(el.value!=='Personalizado') [by('width').value,by('height').value]=el.value.split('x')
      changed()
    },'change')
    bind('logo',async el=>{
      if(!el.files[0])return
      const data=new FormData();data.append('file',el.files[0])
      config.logo=(await api('/api/logo',data)).logo;config.profile=true;mode='brand';draw();toast('Logo aplicada.')
    },'change')
    bind('background',async el=>{
      if(!el.files[0])return
      const form=new FormData();form.append('file',el.files[0])
      config.background=(await api('/api/logo',form)).logo;config.mode='image';mode='compose';draw();toast('Imagem aplicada.')
    },'change')
    bind('clearBg',()=>{config.background='';config.mode='fit';mode='compose';draw()})
    bind('clearLogo',()=>{config.logo='';mode='brand';draw()})
    bind('load',async el=>{
      if(!el.files[0])return
      if(el.files[0].size>250000) throw Error('Arquivo acima de 250 KB.')
      by('srt').value=await el.files[0].text();changed()
    },'change')
    bind('srtFile',()=>exportSub(false));bind('vttFile',()=>exportSub(true))
    bind('transcribe',async el=>{
      if(!current) throw Error('Selecione um vídeo antes de transcrever.')
      if(config.srt && !confirm('Substituir o texto atual?')) return
      el.textContent='Transcrevendo…'
      try {by('srt').value=(await api('/api/transcribe',{id:current,language:by('language').value})).srt;changed()}
      finally {el.textContent='Transcrever'}
    })
    bind('original',()=>{by('video').src='/api/media/'+current+'/file';by('status').textContent='Original'})
    bind('guides',el=>{el.setAttribute('aria-pressed',q('.ze-stage').classList.toggle('ze-grid'))})
    bind('preview',async el=>{
      const view=by('video')
      const status=by('status')
      dirty=false
      el.textContent='Gerando…';status.textContent='Preparando a composição…'
      try {
        const {url}=await api('/api/preview',{id:current,config})
        view.src=url;view.removeAttribute('poster')
        status.textContent=dirty?'Prévia anterior · há mudanças pendentes.':'Prévia renderizada · '+config.width+' × '+config.height
        view.play().catch(()=>{})
      } catch(e){status.textContent='Prévia indisponível.';throw e}
      finally {el.textContent='Gerar prévia'}
    })
    bind('export',async()=>{
      const chosen=by('batch').checked?ids:[current]
      if(chosen.length>1&&!confirm('Aplicar todos os ajustes, inclusive a mesma legenda e os cortes, a '+chosen.length+' vídeos?'))return
      await api('/api/render',{ids:chosen,config})
      toast('Solicitação enviada à fila.');go('queue')
    })
  }
  draw()
}
