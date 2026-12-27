import { defineConfig } from 'vite'
import { mkdirSync, readFileSync, writeFileSync, copyFileSync } from 'node:fs'

// Keep the Windows app and FastAPI assets intact. Only copy UI files.
const dir = '.preview/static'
mkdirSync(dir, {recursive:true})
for (const file of ['studio.html','studio.js','editor.js','accounts.js','schedule.js','library.js','ui.css','editor.css','schedule.css','z.svg','art.svg']) {
  copyFileSync('static/'+file, dir+'/'+file)
}
const ui=readFileSync('static/main.js','utf8')
const start=ui.indexOf('async function api(')
const end=ui.indexOf('async function saveSettings(')
if(start<0||end<=start) throw Error('Revise a interface da prévia.')
const code=ui.slice(0,start)+readFileSync('lovable-preview.js','utf8')+'\n'+ui.slice(end)
writeFileSync(dir+'/main.js',code.replace("api('/api/session').then(r=>r.active?start():login()).catch(e=>{login();toast(e.message)})","start().catch(e=>toast(e.message))"))
export default defineConfig({
 publicDir: '.preview',
 server: {host:'0.0.0.0',port:8080,allowedHosts:['.lovable.app','.lovableproject.com'],fs:{deny:['.env','.env.*','**/.git/**','**/data/**','**/*.db*','**/*.zip','**/*.pem','**/*.key']}}
})
