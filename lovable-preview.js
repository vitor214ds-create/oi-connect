// Somente no build do Lovable. Nenhum token ou arquivo vai para um servidor.
const localView={previewOnly:true,media:[],jobs:[],accounts:[],posts:[],events:[],email:'Prévia',paused:false,settings:{diskAlert:false},free:0,used:0,worker:false,limit:2147483648}
async function api(url,body){
 if(url==='/api/access')return {}
 if(url==='/api/session')return {active:true}
 if(url==='/api/state')return localView
 if(url==='/api/settings'){
   Object.assign(localView.settings,body)
   return localView.settings
 }
 if(url==='/api/social/insights')return {items:[]}
 if(url==='/api/accounts')return {accounts:[],providers:Object.fromEntries(['Instagram','Facebook','YouTube','Pinterest','TikTok'].map(k=>[k,{configured:false,scope:'Consulte o guia de redes no aplicativo local.'}]))}
 throw Error('Esta ação requer o Z Flow Studio aberto no computador.')
}
function adaptPreview(){
 const root=document.querySelector('#workspace')
 if(!root||root.dataset.preview)return
 root.dataset.preview='1'
 const helper=document.createElement('p')
 helper.textContent='Os ajustes desta prévia duram até recarregar a página. Nenhum vídeo será enviado ou publicado.'
 if(['settings','editor','templates','brand','ai','rules','import'].includes(page))root.prepend(helper)
 root.querySelector('#logout')?.remove()
 for(const el of root.querySelectorAll('input[type=file],#imp-pick,#imp-dir,#imp-send,#imp-rights,#allfiles,[data-action=pause],[name=notifications],option[value=local]')){
   el.disabled=true;el.title='Disponível no aplicativo local'
 }
 if(page==='storage')root.innerHTML='<div class="card"><h2>Armazenamento privado</h2><p>O uso e o espaço livre do disco aparecem apenas no computador que executa o estúdio.</p></div>'
}
new MutationObserver(adaptPreview).observe(app,{childList:true,subtree:true})
