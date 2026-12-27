// Autorização no provedor. A resposta da API nunca inclui segredo ou token da conta.
async function accounts(root) {
  const {accounts: rows, providers} = await api('/api/accounts')
  const portal={YouTube:'https://console.cloud.google.com/apis/credentials',Facebook:'https://developers.facebook.com/apps/',Instagram:'https://developers.facebook.com/apps/',TikTok:'https://developers.tiktok.com/apps/',Pinterest:'https://developers.pinterest.com/apps/'}
  const health=state.previewOnly?null:await api('/api/health')
  const details = {
    TikTok: 'Vincule o perfil para escolher a conta na agenda. O envio é assistido e exige conferir o perfil aberto no TikTok.',
    YouTube: 'Canal · upload retomável, privacidade e público infantil. A classificação como Short depende do YouTube.',
    Instagram: 'Perfil profissional vinculado a uma Página · informe o endereço HTTPS público do vídeo ao programar um Reel.',
    Facebook: 'Páginas com permissão para criar conteúdo · Reels.',
    Pinterest: 'Conta com acesso a pastas e criação de Pins de vídeo.'
  }
  const stamp = v => v ? new Date(1000*v).toLocaleString('pt-BR') : 'Não informada'
  const button = (key,id,label) => `<button type="button" data-social="${key}" data-id="${esc(id)}">${label}</button>`
  const cards = Object.entries(providers).map(([p, cfg]) => {
    const linked = rows.filter(a=>a.platform===p)
    return `<article class="card">
      <h3>${p} · ${linked.length} vínculo(s)</h3>
      <small>${!cfg.configured ? 'Aguardando configuração' : linked.length ? 'Autorização registrada' : 'Aguardando autorização'}</small>
      <p>${details[p]}</p>
      ${cfg.missing?.length?`<p>Falta configurar <strong>${esc(cfg.missing.join(', '))}</strong></p>`:''}
      <details><summary>Permissões e configuração</summary>
        ${cfg.callback?`<label>Endereço de retorno<input readonly value="${esc(cfg.callback)}"></label><button type="button" data-copy="${esc(cfg.callback)}">Copiar endereço de retorno</button>`:''}
        <p><a href="${portal[p]}" target="_blank" rel="noopener noreferrer">Abrir portal do desenvolvedor</a></p>
        <p>${esc(cfg.scope).replaceAll(',',', ')}</p>
        <p>Registre o aplicativo no provedor. Use o endereço de retorno aceito por ele. No Windows, abra Configurar redes na pasta ZFlowStudio, salve e reinicie o estúdio. <a href="https://github.com/vitor214ds-create/oi-connect/blob/main/REDES.md" target="_blank" rel="noopener noreferrer">Guia de conexão</a></p>
      </details>
      ${cfg.configured ? button('connect',p,linked.length?'Adicionar ou reconectar conta':'Conectar') : ''}
      ${linked.map(a=>`<section data-profile="${esc(a.name+' '+a.remote)}">
        <hr><h4>${esc(a.name)}</h4><small style="overflow-wrap:anywhere">ID ${esc(a.remote)}</small>
        <p>${!cfg.configured?'Configuração indisponível':a.active?'Autorização registrada · teste antes de publicar':'Autorização expirada'}</p>
        <p>Última verificação · ${stamp(a.synced)}<br>Expiração · ${stamp(a.expires)}</p>
        <details><summary>Escopos do vínculo</summary><p>${esc(a.scope).replaceAll(',',', ')}</p></details>
        ${cfg.configured ? button('check',a.id,'Testar conexão') : ''}
        ${cfg.configured && ['YouTube','Pinterest','TikTok'].includes(p) ? button('renew',a.id,'Renovar') : ''}
        ${cfg.configured && p==='Pinterest' ? button('boards',a.id,'Ver pastas') : ''}
        ${button('disconnect',a.id,'Desconectar')}
        <div aria-live="polite"></div>
      </section>`).join('')}

    </article>`
  })
  root.innerHTML = `<article class="card">${health?
    `<h3>Diagnóstico do estúdio</h3><p>Servidor ${health.server?'ativo':'indisponível'} · Fila ${health.worker?'ativa':'indisponível'} · FFmpeg ${health.ffmpeg?'ativo':'indisponível'}</p>
    <p>${Object.values(providers).filter(a=>a.configured).length} de 5 redes configuradas · ${rows.filter(a=>a.active).length} perfis com autorização registrada e vigente</p>`:
    `<h3>Abra o aplicativo instalado para conectar suas contas</h3><p>Esta prévia não lê credenciais. <a href="http://127.0.0.1:8000/#accounts" target="_blank" rel="noopener noreferrer">Abrir no computador</a> · <a href="https://github.com/vitor214ds-create/oi-connect/raw/refs/heads/main/Instalar_ZFlow.bat">Baixar instalador</a></p>`}</article><p>Autorize o acesso diretamente em cada rede. A publicação assistida continua disponível sem conexão.</p>
    <label>Buscar entre ${rows.length} perfis<input id="search-accounts" type="search" placeholder="Nome ou ID"></label>
    <div class="grid">${cards.join('')}</div>`
  for(const b of root.querySelectorAll('[data-copy]'))b.onclick=async()=>{
    try{await navigator.clipboard.writeText(b.dataset.copy);toast('Endereço copiado.')}
    catch{toast('Copie o endereço no campo acima.')}
  }
  root.querySelector('#search-accounts').oninput=e=>{
    const term=e.target.value.trim().toLowerCase()
    root.querySelectorAll('[data-profile]').forEach(s=>s.hidden=!s.dataset.profile.toLowerCase().includes(term))
  }
  for (const el of root.querySelectorAll('button[data-social]')) {
    el.addEventListener('click', async () => {
      const { social: action, id } = el.dataset
      el.disabled = true
      try {
        if (action==='connect') {
          const {url}=await api('/api/social/connect/'+id,{})
          location.assign(url)
          return
        }
        if (action==='disconnect' && !confirm('Remover o acesso local desta conta? Revogue também a autorização na própria rede. Os agendamentos automáticos precisarão de revisão.')) return
        if (action==='boards') {
          const {boards}=await api('/api/social/boards/'+id)
          el.closest('section').querySelector('[aria-live]').textContent=boards.map(b=>b.name+' · '+b.id).join(' / ') || 'Nenhuma pasta disponível.'
          return
        }
        const path=action==='renew'?'check/'+id+'?renew=true':action+'/'+id
        await api('/api/social/'+path,{})
        toast(action==='disconnect'?'Acesso local removido.':'Identidade confirmada pela rede.')
        await accounts(root)
      } catch (e) { toast(e.message) }
      finally { el.disabled=false }
    })
  }
}

function socialReports(root) {
  const rows = state.posts.filter(p=>p.status==='published' && p.remote_id && p.account).reverse()
  const panel=document.createElement('section')
  panel.className='card'
  root.append(panel)
  panel.innerHTML='<h3>Métricas das redes</h3>'
  if (!rows.length) {
    panel.insertAdjacentHTML('beforeend','<p>Ainda não há publicações automáticas confirmadas para consultar.</p>')
    return
  }
  panel.insertAdjacentHTML('beforeend',`
    <label>Publicação<select>${rows.map((p,i)=>`<option value="${i}">${esc(p.platform)} · ${esc(p.title)} · ${new Date(p.actual).toLocaleDateString('pt-BR')}</option>`).join('')}</select></label>
    <button type="button">Consultar na rede</button>
    <p aria-live="polite">Somente métricas liberadas pela conta serão exibidas.</p><div></div>`)
  const button=panel.querySelector('button'), status=panel.querySelector('p')
  const results=new Map()
  button.onclick=async()=>{
    const p=rows[Number(panel.querySelector('select').value)]
    button.disabled=true
    status.textContent='Consultando…'
    try {
      const result=await api('/api/social/metrics/'+p.id,{})
      results.set(p.id,result)
      status.textContent='Contagens acumuladas no momento da consulta.'
      panel.querySelector('div').innerHTML=rows.filter(item=>results.has(item.id)).map(item=>{
        const {metrics,at}=results.get(item.id)
        const summary=Object.entries(metrics).map(([k,v])=>esc(k)+' · '+esc(v.toLocaleString('pt-BR'))).join(' / ')
        return `<article><h4>${esc(item.platform)} · ${esc(item.title)}</h4><small>${new Date(at*1000).toLocaleString('pt-BR')}</small><p>${summary||'Métricas não disponibilizadas pela plataforma.'}</p></article>`
      }).join('')
    } catch(e) { status.textContent=e.message }
    finally { button.disabled=false }
  }
}
