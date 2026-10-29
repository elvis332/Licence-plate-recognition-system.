"use strict";
const $ = id => document.getElementById(id);
let language = "en", csrf = "", vehicleEditing = null;
let vehicles = [], cameraRecords = [], events = [], overview = {};
const dictionary = {
  workspace:["WORKSPACE","工作區"], overview:["Overview","總覽"], cameras:["Cameras","攝影機"],
  vehicles:["Authorized vehicles","授權車輛"], history:["Recognition history","辨識紀錄"],
  observe:["Observation only","僅監測模式"], noControl:["Gate controls disabled","閘門控制已停用"],
  facility:["Facility Management","設施管理"], lpr:["Plate Recognition","車牌辨識"],
  localSystem:["Local system","本地系統"], signOut:["Sign out","登出"],
  accessIntelligence:["PARKING ACCESS INTELLIGENCE","停車場門禁資訊"],
  welcome:["Facility access overview","設施門禁總覽"],
  overviewDesc:["One local system for the basement shutter and front parking entrance.","整合地下室鐵捲門與前方停車場入口的獨立系統。"],
  registerVehicle:["+ Register vehicle","+ 登錄車輛"], pilotTitle:["Safe pilot mode is active.","安全試運轉模式已啟用。"],
  pilotDesc:["The system recognizes plates and checks permission, but never sends gate commands.","系統辨識車牌並檢查授權，但不發送任何閘門控制指令。"],
  activeVehicles:["Active vehicles","有效授權車輛"], registry:["Vehicle registry","車輛登錄"],
  cameraCount:["Enabled cameras","已啟用攝影機"], connectedFeeds:["Camera feeds configured","已設定的攝影機"],
  recognizedToday:["Recognition events · 24h","辨識次數 · 24小時"], liveOnly:["Live camera detections only","僅計算即時攝影機辨識"],
  authorizedToday:["Authorized · 24h","通過授權 · 24小時"], noGate:["Decisions only, no gate output","僅判斷授權，不操作閘門"],
  entrances:["Entrance monitoring","入口監測"], manageCameras:["Manage cameras →","管理攝影機 →"],
  basement:["Basement parking","地下室停車場"], rollingShutter:["Existing rolling shutter","既有鐵捲門"],
  front:["Front parking","前方停車場"], barrierPlanned:["Barrier gate · proposed","柵欄機 · 規劃中"],
  recentActivity:["Recent recognitions","最近辨識紀錄"], allHistory:["View all →","查看全部 →"],
  dateTime:["Date / time","日期／時間"], plate:["License plate","車牌號碼"], location:["Location","位置"],
  decision:["Decision","授權判定"], source:["Source","來源"],
  liveMonitoring:["LIVE MONITORING","即時監測"], camerasDesc:["Connect USB webcams or existing RTSP/HTTP IP cameras to the local server.","將 USB 攝影機或現有 RTSP/HTTP 網路攝影機連接至本地伺服器。"],
  ocrIndicator:["OCR engine","文字辨識引擎"], addCamera:["Add camera","新增攝影機"],
  cameraTip:["Camera sources are accessed from the server computer, not your web browser.","攝影機影像由伺服器電腦擷取，而非使用者瀏覽器。"],
  cameraName:["Camera name","攝影機名稱"], cameraSource:["Camera index or video URL","攝影機編號或影像網址"],
  testRecognition:["Test a license plate image","測試車牌照片辨識"], testTip:["Upload a photograph. Images are processed in memory and not retained.","上傳照片進行測試；僅於記憶體處理，不保存影像。"],
  uploadImage:["Choose a JPEG/PNG/WebP image","選擇 JPEG／PNG／WebP 照片"], recognize:["Recognize image","辨識照片"],
  vehicleDesc:["Register approved plates and the entrances they may use.","登錄核准的車牌及可通行的入口。"],
  owner:["Vehicle / department","車輛／部門"], accessZones:["Access zones","允許區域"],
  expiry:["Valid until (optional)","有效期限（選填）"], active:["Active authorization","啟用授權"],
  saveVehicle:["Save vehicle","儲存車輛"], cancel:["Cancel","取消"], registered:["Registered vehicles","已登錄車輛"],
  state:["State","狀態"], decisionTester:["Authorization check","授權測試"],
  decisionTip:["Check a plate without recording an entry or activating a gate.","可測試車牌授權，不記錄進出或操作閘門。"],
  check:["Check","檢查"], auditLog:["AUDIT LOG","稽核紀錄"],
  eventsDesc:["Recent recognized plates, location, decision, and test/live source.","顯示近期車牌、地點、授權結果與測試／即時來源。"],
  refresh:["Refresh","重新整理"], privacyTitle:["Privacy by default","隱私保護"],
  privacyDesc:["Images are not saved. Recognition records are automatically deleted after the configured retention period (default 30 days).","不儲存影像。辨識紀錄依設定期限自動刪除（預設30天）。"],
  confidence:["OCR confidence","辨識信心值"],
  signIn:["Sign in","登入"], loginDesc:["Access the local parking recognition console.","登入本地停車場車牌辨識管理平台。"],
  password:["Administrator password","管理員密碼"],
  direction:["Direction","進出方向"],
  cameraEngineering:["Set entry/exit direction only after checking the actual field of view. No gate outputs are connected.","確認攝影機實際視角後再設定進出方向。目前沒有連接任何閘門控制輸出。"]
};
const t = key => (dictionary[key] || [key,key])[language === "zh" ? 1 : 0];
const h = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const zoneText = zone => ({B1: "B1 · " + (language === "zh" ? "地下室" : "Basement"), FRONT: language === "zh" ? "前方停車場" : "Front parking", BOTH: language === "zh" ? "兩個入口" : "Both entrances"})[zone] || zone;
const directionText = d => ({ENTRY:language==="zh"?"進場":"Entry", EXIT:language==="zh"?"離場":"Exit", UNSPECIFIED:language==="zh"?"未指定":"Unassigned"})[d]||"—";
const fmtDate = value => { if (!value) return "—"; const d = new Date(value); return isNaN(d.getTime()) ? h(value) : new Intl.DateTimeFormat(language === "zh" ? "zh-TW" : "en-GB",{dateStyle:"medium",timeStyle:"short"}).format(d); };
function notice(message){ const el=$("toast");el.textContent=message;el.classList.remove("hidden");clearTimeout(notice.timer);notice.timer=setTimeout(()=>el.classList.add("hidden"),4500); }
function showLogin(){ $("login-overlay").classList.remove("hidden"); }
async function api(path, options={}){
  const headers = Object.assign({}, options.headers || {});
  if(csrf && options.method && !["GET","HEAD"].includes(options.method)) headers["x-csrf-token"]=csrf;
  const response = await fetch("/api/"+path,{credentials:"same-origin",...options,headers});
  const data=await response.json().catch(()=>({}));
  if(response.status===401 && path!=="login") showLogin();
  if(!response.ok){const detail=typeof data.detail==="string"?data.detail:JSON.stringify(data.detail||data);throw new Error(detail||"Request failed");}
  return data;
}
async function jsonApi(path,method,data){return api(path,{method,headers:{"content-type":"application/json"},body:JSON.stringify(data)});}
function setLanguage(next){
  language=next;document.documentElement.lang=language==="zh"?"zh-Hant":"en";
  $("lang-btn").textContent=language==="zh"?"English":"繁體中文";
  document.querySelectorAll("[data-i18n]").forEach(el=>el.textContent=t(el.dataset.i18n));
  render();
}
function switchTab(tab){
  document.querySelectorAll(".view").forEach(el=>el.classList.toggle("hidden",el.id!=="view-"+tab));
  document.querySelectorAll("[data-tab]").forEach(el=>el.classList.toggle("active",el.dataset.tab===tab));
  window.scrollTo({top:0,behavior:"smooth"});
}
function resultTag(decision){
  const ok=decision==="AUTHORIZED",label=ok?(language==="zh"?"已授權":"Authorized"):(language==="zh"?"未授權":"Denied");
  return '<span class="tag '+(ok?"good":"bad")+'">'+label+'</span>';
}
function renderEvents(items, target, includeConfidence){
  const tbody=$(target);
  if(!items.length){tbody.innerHTML='<tr><td colspan="'+(includeConfidence?7:6)+'" class="empty-cell">'+(language==="zh"?"尚無辨識紀錄":"No recognition records yet")+"</td></tr>";return;}
  tbody.innerHTML=items.map(e=>'<tr><td>'+fmtDate(e.occurred_at)+'</td><td><span class="plate-strong">'+h(e.plate)+'</span></td><td>'+h(zoneText(e.zone))+'</td><td>'+h(directionText(e.direction))+'</td><td>'+resultTag(e.decision)+'</td>'+(includeConfidence?'<td>'+Math.round(e.confidence*100)+'%</td>':'')+'<td><span class="tag neutral">'+(e.source_kind==="TEST"?(language==="zh"?"測試":"TEST"):(language==="zh"?"即時":"LIVE"))+'</span></td></tr>').join("");
}
function renderVehicles(){
  $("vehicle-count").textContent=vehicles.length;
  $("vehicle-rows").innerHTML=vehicles.length?vehicles.map(v=>'<tr><td><span class="plate-strong">'+h(v.plate)+'</span></td><td>'+h(v.owner||"—")+'</td><td>'+h(zoneText(v.zones))+'</td><td>'+h(v.expires_on||"—")+'</td><td><span class="tag '+(v.active?"good":"neutral")+'">'+(v.active?(language==="zh"?"啟用":"Active"):(language==="zh"?"停用":"Inactive"))+'</span></td><td><button class="small-btn" data-action="edit-vehicle" data-id="'+v.id+'">'+(language==="zh"?"編輯":"Edit")+'</button> <button class="danger-btn" data-action="delete-vehicle" data-id="'+v.id+'">'+(language==="zh"?"刪除":"Delete")+'</button></td></tr>').join(""):'<tr><td colspan="6" class="empty-cell">'+(language==="zh"?"尚無登錄車輛":"No registered vehicles")+"</td></tr>";
}
function renderCameras(){
  const container=$("camera-grid");
  if(!cameraRecords.length){container.innerHTML='<div class="panel">'+(language==="zh"?"尚未設定攝影機。請在下方新增 USB 或 IP 攝影機。":"No cameras configured. Add a USB or IP camera below.")+"</div>";return;}
  container.innerHTML=cameraRecords.map(c=>{
    const live=["LIVE","VIDEO_ONLY","OCR_ERROR"].includes(c.status);
    const status={"LIVE":language==="zh"?"即時連線":"Live","VIDEO_ONLY":language==="zh"?"僅影像":"Video only","CONNECTING":language==="zh"?"連線中":"Connecting","RECONNECTING":language==="zh"?"重新連線":"Reconnecting","OFFLINE":language==="zh"?"離線":"Offline","STALE":language==="zh"?"影像停滯":"Stale feed","DISABLED":language==="zh"?"停用":"Disabled","OCR_ERROR":language==="zh"?"辨識錯誤":"OCR error"}[c.status]||c.status;
    return '<article class="camera-card"><div class="camera-video">'+(live?'<img id="cam-image-'+c.id+'" alt="Camera preview" loading="lazy">':'<div class="camera-placeholder"><strong>◉</strong>'+h(status)+'</div>')+'</div><div class="camera-card-footer"><div><h3>'+h(c.name)+'</h3><p>'+h(zoneText(c.zone))+' · '+h(directionText(c.direction))+' · '+h(c.source_label)+' · '+h(status)+(c.frame_width?' · '+c.frame_width+'×'+c.frame_height:'')+(c.reconnect_count?' · '+(language==="zh"?"重連 ":"Reconnects ")+c.reconnect_count:'')+'</p></div><button class="danger-btn" data-action="delete-camera" data-id="'+c.id+'">'+(language==="zh"?"移除":"Remove")+'</button></div></article>';
  }).join("");
  updateFrames();
}
function updateFrames(){for(const c of cameraRecords){const img=$("cam-image-"+c.id);if(img)img.src="/api/cameras/"+c.id+"/frame.jpg?t="+Date.now();}}
function render(){
  $("m-vehicles").textContent=overview.registered_vehicles??"—";
  $("m-cameras").textContent=overview.cameras??"—";
  $("m-events").textContent=overview.events_24h??"—";
  $("m-authorized").textContent=overview.authorized_24h??"—";
  $("ocr-status").textContent=overview.ocr_installed?(language==="zh"?"已安裝，可進行辨識":"Installed — recognition available"):(language==="zh"?"尚未安裝 OCR 套件；目前僅可預覽影像":"OCR not installed — video preview only");
  renderEvents(events.slice(0,6),"recent-events",false);
  renderEvents(events,"all-events",true);
  renderVehicles();renderCameras();
}
async function refresh(){
  if(!csrf)return;
  try{
    [overview,vehicles,cameraRecords,events]=await Promise.all([api("overview"),api("vehicles"),api("cameras"),api("events")]);
    render();
  }catch(err){if(!($("login-overlay").classList.contains("hidden")))return;notice(err.message);}
}
function resetVehicleForm(){
  vehicleEditing=null;$("vehicle-form").reset();$("v-active").checked=true;$("vehicle-cancel").classList.add("hidden");
  $("vehicle-form-title").textContent=t("registerVehicle");
}
$("login-form").addEventListener("submit",async e=>{
  e.preventDefault();$("login-error").textContent="";
  try{const result=await jsonApi("login","POST",{password:$("admin-password").value});csrf=result.csrf;$("admin-password").value="";$("login-overlay").classList.add("hidden");await refresh();}
  catch(err){$("login-error").textContent=err.message;}
});
$("logout-btn").addEventListener("click",async()=>{try{await api("logout",{method:"POST"});}catch{}csrf="";showLogin();});
$("lang-btn").addEventListener("click",()=>setLanguage(language==="en"?"zh":"en"));
document.querySelectorAll("[data-tab]").forEach(btn=>btn.addEventListener("click",()=>switchTab(btn.dataset.tab)));
document.querySelectorAll("[data-go]").forEach(btn=>btn.addEventListener("click",()=>switchTab(btn.dataset.go)));
$("refresh-btn").addEventListener("click",refresh);
$("camera-form").addEventListener("submit",async e=>{
  e.preventDefault();
  try{await jsonApi("cameras","POST",{name:$("camera-name").value,zone:$("camera-zone").value,direction:$("camera-direction").value,source:$("camera-source").value,enabled:true});$("camera-form").reset();await refresh();notice(language==="zh"?"已新增攝影機":"Camera added");}catch(err){notice(err.message);}
});
$("vehicle-form").addEventListener("submit",async e=>{
  e.preventDefault();
  const payload={plate:$("v-plate").value,owner:$("v-owner").value,zones:$("v-zones").value,expires_on:$("v-expires").value||null,active:$("v-active").checked};
  try{await jsonApi(vehicleEditing===null?"vehicles":"vehicles/"+vehicleEditing,vehicleEditing===null?"POST":"PUT",payload);resetVehicleForm();await refresh();notice(language==="zh"?"已儲存車輛":"Vehicle saved");}catch(err){notice(err.message);}
});
$("vehicle-cancel").addEventListener("click",resetVehicleForm);
document.addEventListener("click",async e=>{
  const button=e.target.closest("[data-action]");if(!button)return;
  const id=Number(button.dataset.id),action=button.dataset.action;
  if(action==="edit-vehicle"){
    const v=vehicles.find(item=>item.id===id);if(!v)return;
    vehicleEditing=v.id;$("v-plate").value=v.plate;$("v-owner").value=v.owner;$("v-zones").value=v.zones;
    $("v-expires").value=v.expires_on||"";$("v-active").checked=v.active;$("vehicle-cancel").classList.remove("hidden");
    $("vehicle-form-title").textContent=language==="zh"?"編輯車輛":"Edit vehicle";
    $("vehicle-form").scrollIntoView({behavior:"smooth",block:"center"});return;
  }
  if(!window.confirm(language==="zh"?"確定要刪除嗎？":"Delete this record?"))return;
  try{await api((action==="delete-camera"?"cameras/":"vehicles/")+id,{method:"DELETE"});await refresh();notice(language==="zh"?"已刪除":"Deleted");}catch(err){notice(err.message);}
});
$("preview-form").addEventListener("submit",async e=>{
  e.preventDefault();try{const r=await jsonApi("decisions/preview","POST",{plate:$("preview-plate").value,zone:$("preview-zone").value});$("preview-result").textContent=r.plate+" · "+(r.decision==="AUTHORIZED"?(language==="zh"?"已授權":"AUTHORIZED"):(language==="zh"?"未授權":"DENIED"));}catch(err){notice(err.message);}
});
$("image-form").addEventListener("submit",async e=>{
  e.preventDefault();const file=$("plate-image").files[0];if(!file)return;
  const body=new FormData();body.append("file",file);body.append("zone",$("image-zone").value);
  const output=$("image-result");output.textContent=language==="zh"?"辨識中…":"Recognizing…";
  try{const r=await api("recognition/image",{method:"POST",body});output.textContent=r.matches.length?r.matches.map(m=>m.plate+" · "+m.decision+" · "+Math.round(m.confidence*100)+"%").join(" | "):(language==="zh"?"未偵測到符合格式的車牌":"No supported license plate detected");await refresh();}
  catch(err){output.textContent=err.message;}
});
(async()=>{try{const r=await api("me");csrf=r.csrf;$("login-overlay").classList.add("hidden");$("logout-btn").classList.toggle("hidden",!!r.local_no_auth);await refresh();}catch{showLogin();}})();
setInterval(()=>{if(csrf)refresh();},7000);
setInterval(()=>{if(csrf)updateFrames();},2500);
