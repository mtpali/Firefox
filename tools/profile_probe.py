"""Serve one local, synthetic storage test. No access logs or file serving."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HOST = "127.0.0.1"
PORT = 18764
PAGE = """<!DOCTYPE html>
<html lang="fa" dir="rtl">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>آزمون پروفایل Firefox Black</title>
<style>
body{background:#000;color:#eee;font:17px/1.8 sans-serif;max-width:620px;margin:auto;padding:16px}
h1{font-size:23px} button{color:white;background:#35333c;border:1px solid #bbb;border-radius:9px;padding:12px;font-size:16px}
output{color:#9cf;display:block;margin:18px 0;overflow-wrap:anywhere} li{margin:4px 0}
</style>
<h1>آزمون محلی پروفایل مرورگر</h1>
<p>در تب معمولی پروفایل اول، A را ثبت کنید. در پروفایل تازه همین آدرس را باز کنید. هر سه ردیف باید خالی باشند. B را ثبت کنید. بعد از برگشت به پروفایل اول و تازه‌سازی، هر سه ردیف باید A باشند.</p>
<div><button id="a">ثبت A</button> <button id="b">ثبت B</button>
<button id="reload">تازه‌سازی</button> <button id="reset">پاک کردن تست</button></div>
<output dir="ltr" id="report" aria-live="polite">…</output>
<small>این صفحه فقط مقدارهای ساختگی A و B را در همین مبدأ ذخیره می‌کند. برای پاک کردن تست در هر پروفایل جداگانه اقدام کنید.</small>
<script>
const key = 'black4_synthetic_marker';
const report = document.getElementById('report');
async function database(value) {
  const db = await new Promise((resolve, reject) => {
    const open = indexedDB.open(key, 1);
    open.onupgradeneeded = () => open.result.createObjectStore('test');
    open.onsuccess = () => resolve(open.result);
    open.onerror = () => reject(open.error);
  });
  try {
    return await new Promise((resolve, reject) => {
      const tx = db.transaction('test', value === undefined ? 'readonly' : 'readwrite');
      const store = tx.objectStore('test');
      if (value === null) store.delete(key);
      else if (value !== undefined) store.put(value, key);
      const read = store.get(key);
      tx.oncomplete = () => resolve(read.result);
      tx.onabort = () => reject(tx.error);
    });
  } finally { db.close(); }
}
function display(value) {
  if (value === 'A' || value === 'B') return value;
  return value == null ? 'خالی' : 'ناشناخته';
}
async function run(value) {
  const buttons = document.querySelectorAll('button');
  buttons.forEach(b => b.disabled = true);
  report.textContent = '…';
  const rows = [];
  try {
    if (value !== undefined) {
      document.cookie = key + '=' + (value || '') + '; Path=/; SameSite=Strict; Max-Age=' + (value ? 86400 : 0);
    }
    rows.push(['Cookie', display(document.cookie.split(/; */).find(x => x.startsWith(key + '='))?.slice(key.length+1))]);
  } catch { rows.push(['Cookie','خطا']); }
  try {
    if (value === null) localStorage.removeItem(key);
    else if (value !== undefined) localStorage.setItem(key,value);
    rows.push(['localStorage',display(localStorage.getItem(key))]);
  } catch { rows.push(['localStorage','خطا']); }
  try { rows.push(['IndexedDB',display(await database(value))]); }
  catch { rows.push(['IndexedDB','خطا']); }
  rows.push(['Time zone',Intl.DateTimeFormat().resolvedOptions().timeZone],['User agent',navigator.userAgent]);
  report.replaceChildren(...rows.map(([name,val]) => {
    const line = document.createElement('div');
    line.textContent = name + ' = ' + val;
    return line;
  }));
  buttons.forEach(b => b.disabled = false);
}
document.getElementById('a').onclick = () => run('A');
document.getElementById('b').onclick = () => run('B');
document.getElementById('reset').onclick = () => run(null);
document.getElementById('reload').onclick = () => location.reload();
run();
</script></html>""".encode()


class Probe(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.headers.get("Host") != f"{HOST}:{PORT}" or self.path != "/":
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(PAGE)))
        self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(PAGE)


if __name__ == "__main__":
    with ThreadingHTTPServer((HOST, PORT), Probe) as server:
        print(f"http://{HOST}:{PORT}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
