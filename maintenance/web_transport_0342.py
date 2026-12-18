"""Use browser Fetch instead of Godot HTTPRequest in Web exports.
Keep native HTTPRequest, server auth, ownership and leases unchanged.
"""
from pathlib import Path
import sys
root=Path(sys.argv[1])
p=root/"entry/online_preview.gd"
s=p.read_text(encoding="utf-8")
a='\tvar request:=HTTPRequest.new()\n\trequest.timeout=15.0'
assert s.count(a)==1
s=s.replace(a,'\tif OS.has_feature("web"):\n\t\treturn await browser_transport(path,body,authorized)\n'+a,1)
a='\tif int(reply[0])!=HTTPRequest.RESULT_SUCCESS:return {"error":"Сеть недоступна. Повтори попытку."}'
assert s.count(a)==1
s=s.replace(a,'\tif int(reply[0])!=HTTPRequest.RESULT_SUCCESS:return {"error":"Ошибка соединения (Godot %d, HTTP %d)." % [int(reply[0]),int(reply[1])]}',1)
js=r'''(() => {
  const service = {
    start(url, key, jwt, payload) {
      const job = {done:false,response:""};
      const controller = new AbortController();
      const timer = setTimeout(()=>controller.abort(), 15000);
      const headers = {"apikey":key,"Content-Type":"application/json"};
      if(jwt) headers.Authorization = "Bearer "+jwt;
      (async()=>{
        try {
          const response = await fetch(url, {method:"POST",headers,body:payload,
            signal:controller.signal,cache:"no-store",credentials:"omit",redirect:"error"});
          const text = await response.text();
          let data;
          try { data=JSON.parse(text); }
          catch(_) {
            job.response=JSON.stringify({error:"Некорректный ответ сервера (HTTP "+response.status+").",status:response.status});
            return;
          }
          if(!response.ok) {
            const detail=(data && typeof data==="object") ? (data.message||data.msg||data.error_description||data.error_code||data.error) : "";
            let error=detail||("HTTP "+response.status);
            if(response.status===409 && String(error).includes("c3_v034_slot")) error="Слот уже занят. Обнови список персонажей.";
            if(response.status===409 && String(error).includes("c3_v034_name")) error="Имя уже занято. Выбери другое.";
            job.response=JSON.stringify({error:String(error),status:response.status});
          } else {
            job.response=JSON.stringify({data});
          }
        } catch(e) {
          job.response=JSON.stringify({error:e.name==="AbortError"?"Сервер не ответил за 15 секунд.":"Браузер не смог получить ответ сервера. Проверь соединение.",status:0});
        } finally {
          clearTimeout(timer);
          job.done=true;
        }
      })();
      return job;
    }
  };
  window.C3V034Transport=service;
})();'''
s+='\nconst WEB_TRANSPORT_JS="""\n'+js+'\n"""\n'
s+='''
func browser_transport(path:String,body:Dictionary,authorized:bool)->Dictionary:
	# Fetch transparently handles compression and reports HTTP failures separately.
	# Pass secrets as arguments, never interpolate them into JavaScript or logs.
	var bridge=JavaScriptBridge.get_interface("C3V034Transport")
	if bridge==null:
		JavaScriptBridge.eval(WEB_TRANSPORT_JS,true)
		bridge=JavaScriptBridge.get_interface("C3V034Transport")
	if bridge==null:return {"error":"Не удалось подключить браузерный сетевой модуль."}
	var job=bridge.start(URL+path,PUBLIC_KEY,token if authorized else "",JSON.stringify(body))
	if job==null:return {"error":"Не удалось начать сетевой запрос."}
	var deadline:=Time.get_ticks_msec()+20000
	while not bool(job.done):
		if Time.get_ticks_msec()>=deadline:
			return {"error":"Браузер не подтвердил ответ сервера.","status":0}
		await get_tree().process_frame
	var result:Variant=JSON.parse_string(str(job.response))
	if not result is Dictionary:return {"error":"Неверный формат ответа браузера."}
	return result
'''
p.write_text(s,encoding="utf-8")
p=root/"entry/lobby.gd";s=p.read_text(encoding="utf-8")
a='var back_btn:=button("Назад",roster)'
assert s.count(a)==1
s=s.replace(a,'var back_btn:=button("Назад",online_refresh_on_return if online_create else roster)',1)
a='''	if result.has("error"):feedback.text=result.error;return
	await online_refresh_on_return()
func online_enter'''
b='''	if result.has("error"):
		var error:String=str(result.error)
		# Never retry a create mutation automatically. Check server slots in case
		# the mutation succeeded but its reply was lost.
		if int(result.get("status",0)) in [0,409]:
			var refreshed:Dictionary=await OnlinePreview.refresh()
			if not refreshed.has("error") and is_inside_tree():
				for item in OnlinePreview.rows:
					if int(item.get("slot",0))==slot+1:
						online_roster()
						feedback.text="Слот уже занят серверным персонажем."
						return
		feedback.text=error
		return
	await online_refresh_on_return()
func online_enter'''
assert s.count(a)==1
s=s.replace(a,b,1)
p.write_text(s,encoding="utf-8")
# Unit-test the exact browser adapter with actual Fetch-shaped responses.
test=root.parent/"test_browser_transport.cjs"
test.write_text("const assert=require('node:assert/strict'); global.window=globalThis;\n"+js+'''
async function request(code,body) {
  global.fetch=async (url,options)=>{
    assert.equal(options.headers.apikey,"public-test-key");
    assert.equal(options.headers.Authorization,"Bearer test-token");
    assert.equal(options.body,'{"test":true}');
    return {ok:code>=200&&code<300,status:code,text:async()=>body};
  };
  const job=C3V034Transport.start("https://example.invalid","public-test-key","test-token",'{"test":true}');
  while(!job.done) await new Promise(r=>setTimeout(r,1));
  return JSON.parse(job.response);
}
(async()=>{
  assert.deepEqual(await request(200,'[{"slot":1}]'),{data:[{slot:1}]});
  assert.deepEqual(await request(200,'true'),{data:true});
  assert.deepEqual(await request(200,'{"access_token":"fake"}'),{data:{access_token:"fake"}});
  assert.equal((await request(409,'{"message":"duplicate c3_v034_slot"}')).status,409);
  assert.match((await request(400,'{"msg":"Invalid login credentials"}')).error,/Invalid login/);
  assert.equal((await request(502,'<html>bad gateway</html>')).status,502);
  global.fetch=async()=>{throw new TypeError("fetch failed");};
  const job=C3V034Transport.start("https://example.invalid","key","","{}");
  while(!job.done) await new Promise(r=>setTimeout(r,1));
  assert.equal(JSON.parse(job.response).status,0);
  console.log("C3 BROWSER TRANSPORT PASS: success, auth error, conflict, invalid response, network error");
})().catch(e=>{console.error(e);process.exit(1)});
''',encoding="utf-8")
print("C3 v0.34.2 browser transport and slot recovery patched")
