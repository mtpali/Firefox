"""Offline DOM harness. Only generated sounds and synthetic requests, no DNS or account."""
import os,subprocess,sys
from pathlib import Path
from playwright.sync_api import sync_playwright
sound=subprocess.check_output(['ffmpeg','-v','error','-f','lavfi','-i','sine=frequency=310:duration=2','-f','mp3','pipe:1'])
with sync_playwright() as pw:
 browser=pw.firefox.launch(executable_path=os.getenv('PW_FIREFOX'),headless=True,firefox_user_prefs={'media.autoplay.default':0,'media.cubeb.backend':'dummy','media.volume_scale':'0.0'})
 try:
  ctx=browser.new_context(service_workers='block')
  def route(r):
   if r.request.resource_type=='document':
    return r.fulfill(status=200,content_type='text/html',body='<html><body><audio id="test"></audio></body></html>')
   return r.fulfill(status=200,headers={'Access-Control-Allow-Origin':'*'},content_type='audio/mpeg',body=sound)
  ctx.route('**/*',route)
  ctx.add_init_script('window.events=[];window.browser={runtime:{sendNativeMessage:async(port,msg)=>{if(!msg.check)events.push(msg);return true}}};\n'+(Path(sys.argv[1]) if len(sys.argv)>1 else Path(os.environ["FENIX_TREE"])/"mobile/android/fenix/app/src/main/assets/extensions/blackmedia/playing.js").read_text())
  p=ctx.new_page()
  p.set_default_timeout(7000)
  for mode,origin,src in [
    ('direct','media.example.org','https://media.example.org/music.mp3?track=2'),
    ('blob','www.youtube.com','https://r1.googlevideo.com/videoplayback?mime=audio%2Fwebm&itag=251'),
    ('blob','soundcloud.com','https://cf-hls-media.sndcdn.com/media/test/playlist.m3u8?x=3'),
    ('blocked','other.example.org','https://anothersite.example.org/one.mp3')]:
   p.goto('https://'+origin+'/fixture')
   p.evaluate('''async ([type,url]) => {
     const a = document.querySelector("audio");
     a.addEventListener("playing", e=>window.trusted=e.isTrusted);
     a.src = type==="direct"? url : URL.createObjectURL(await (await fetch(url)).blob());
     await a.play();
   }''',[mode,src])
   p.wait_for_function('window.trusted===true',timeout=3500)
   if mode=='blocked':
    p.wait_for_timeout(2400)
    assert p.evaluate('events.length')==0
   else:
    p.wait_for_function('events.length>0',timeout=3200)
    assert p.evaluate('events[0].url')==src and p.evaluate('events[0].audio')
   print('Offline browser event passed',mode,origin)
 finally:
  browser.close()
