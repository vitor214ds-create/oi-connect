'use strict'
const el=id=>document.getElementById(id), video=document.querySelector('video'), canvas=document.querySelector('canvas'), ctx=canvas.getContext('2d')
const statusText=t=>el('status').textContent=t
let avatar, audio, output, recorder, stream, busy=false, cancelled=false, frame
function draw(){
  ctx.fillStyle=el('bg').value
  ctx.fillRect(0,0,1080,1920)
  ctx.fillStyle='#8756ef'
  ctx.beginPath();ctx.arc(118,181,62,0,Math.PI*2);ctx.fill()
  if(avatar){ctx.save();ctx.clip();const s=Math.min(avatar.width,avatar.height);ctx.drawImage(avatar,(avatar.width-s)/2,(avatar.height-s)/2,s,s,56,119,124,124);ctx.restore()}
  ctx.fillStyle='#fff';ctx.shadowColor='#000';ctx.shadowBlur=10
  ctx.font='bold 54px sans-serif';ctx.fillText(el('profile').value,210,180,790)
  ctx.font='38px sans-serif';ctx.fillText(el('credit').value,210,236,790)
  ctx.font='bold 56px sans-serif'
  let lines=['']
  for(const word of el('title').value.trim().split(/\s+/)){
    const current=lines.at(-1)
    if(current && ctx.measureText(current+' '+word).width>952 && lines.length<3) lines.push(word)
    else lines[lines.length-1]=(current+' '+word).trim()
  }
  lines.forEach((line,i)=>ctx.fillText(line,60,340+i*68,958))
  ctx.shadowBlur=0
  const y=el('title').value.trim()?390+(lines.length-1)*68:300,h=1750-y
  if(video.readyState>=2){
    const ratio=(el('fit').value==='cover'?Math.max:Math.min)(1080/video.videoWidth,h/video.videoHeight)
    const w=video.videoWidth*ratio,v=video.videoHeight*ratio
    ctx.save();ctx.beginPath();ctx.rect(0,y,1080,h);ctx.clip()
    ctx.drawImage(video,(1080-w)/2,y+(h-v)/2,w,v);ctx.restore()
  }
}
function resetLink(){
  if(!el('save').hidden) URL.revokeObjectURL(el('save').href)
  el('save').hidden=true
}
document.querySelector('section').oninput=()=>{resetLink();draw()}
el('logo').onchange=async()=>{
  const file=el('logo').files[0]
  avatar?.close();avatar=null
  try{if(file)avatar=await createImageBitmap(file)}catch{statusText('Imagem incompatível. Escolha outra foto.')}
  draw()
}
el('file').onchange=()=>{
  if(video.src)URL.revokeObjectURL(video.src)
  el('play').disabled=el('render').disabled=true
  const file=el('file').files[0]
  if(file) video.src=URL.createObjectURL(file)
  else {video.removeAttribute('src');video.load();draw()}
}
video.onloadeddata=()=>{
  if(!video.videoWidth||!Number.isFinite(video.duration))return statusText('Escolha um vídeo com duração definida.')
  el('start').value=0;el('end').value=video.duration
  el('play').disabled=el('render').disabled=false
  statusText('Confira o corte e mantenha a aba aberta durante a exportação em tempo real.')
  draw()
}
video.onerror=()=>{if(busy)finish(true);statusText('Falha ao ler o vídeo. Tente outro arquivo.')}
video.onseeked=draw
el('start').onchange=()=>{if(video.readyState)video.currentTime=+el('start').value}
function unlock(){
  stream?.getTracks().forEach(t=>t.stop());stream=null
  recorder=null;busy=false;el('play').textContent='Prévia'
  document.querySelectorAll('input,textarea,select,#render').forEach(e=>e.disabled=false)
}
function finish(abort=false){
  if(!busy)return
  cancelAnimationFrame(frame);video.pause();cancelled=abort
  statusText(abort?'Operação interrompida.':'Prévia concluída.')
  if(recorder?.state==='recording')recorder.stop()
  else unlock()
}
video.onended=()=>finish()
document.onvisibilitychange=()=>{if(document.hidden&&busy)finish(true)}
async function run(exporting){
  if(busy)return finish(true)
  const a=+el('start').value,b=+el('end').value
  if(!(a>=0&&a<b&&b<=video.duration+0.001))return statusText('Confira o início e o fim do corte.')
  if(exporting&&!el('rights').checked)return statusText('Confirme a autorização de uso antes de exportar.')
  busy=true;cancelled=false;resetLink()
  document.querySelectorAll('input,textarea,select,#render').forEach(e=>e.disabled=true)
  el('play').textContent='Parar'
  try{
    if(exporting){
      const mime=['video/mp4;codecs=avc1.42E028,mp4a.40.2','video/webm;codecs=vp8,opus','video/webm'].find(t=>MediaRecorder.isTypeSupported(t))
      if(!mime)throw Error()
      if(!audio){
        audio=new AudioContext()
        const source=audio.createMediaElementSource(video)
        output=audio.createMediaStreamDestination()
        source.connect(output);source.connect(audio.destination)
      }
      await audio.resume()
      if(!busy)return
      stream=canvas.captureStream(30)
      stream.addTrack(output.stream.getAudioTracks()[0].clone())
      recorder=new MediaRecorder(stream,{mimeType:mime,videoBitsPerSecond:6000000})
      const chunks=[]
      recorder.ondataavailable=e=>{if(e.data.size)chunks.push(e.data)}
      recorder.onerror=()=>{cancelled=true;video.pause();cancelAnimationFrame(frame);statusText('Falha na gravação. Tente o aplicativo instalado.')}
      recorder.onstop=()=>{
        if(!cancelled&&chunks.length){
          const link=el('save'), ext=mime.includes('mp4')?'mp4':'webm'
          link.href=URL.createObjectURL(new Blob(chunks,{type:mime.split(';')[0]}))
          link.download='ZFlow.'+ext;link.hidden=false;link.textContent='Baixar '+ext.toUpperCase()
          statusText('Exportação concluída. Confira o vídeo antes de compartilhar.')
        }else if(!cancelled)statusText('Nenhum quadro gravado. Tente o aplicativo instalado.')
        unlock()
      }
    }
    video.currentTime=a
    await video.play()
    if(!busy)return
    draw();recorder?.start(1000)
    function tick(){
      draw()
      if(video.currentTime>=b)return finish()
      statusText((exporting?'Exportando ':'Reproduzindo ')+Math.max(0,Math.floor(100*(video.currentTime-a)/(b-a)))+'%')
      frame=requestAnimationFrame(tick)
    }
    tick()
  }catch{finish(true);statusText('Recurso indisponível. Tente outro navegador ou o aplicativo instalado.')}
}
el('play').onclick=()=>run(false)
el('render').onclick=()=>run(true)
draw()
