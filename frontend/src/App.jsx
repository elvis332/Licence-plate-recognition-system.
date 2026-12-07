import React, { useCallback, useEffect, useMemo, useState } from 'react'
import {
  Activity, ArrowDownLeft, ArrowRight, ArrowUpRight, Bell, Building2, Camera,
  Check, CheckCircle2, ChevronDown, ChevronRight, CircleAlert, Clock3,
  Database, Eye, FileText, HardDrive, History, Info, LayoutDashboard,
  LockKeyhole, LogOut, MapPin, Menu, MonitorDot, MoreHorizontal,
  Plus, Radio, RefreshCw, Search, Server, Settings2, ShieldCheck,
  ShieldX, SlidersHorizontal, Trash2, UploadCloud, VideoOff, X, CarFront,
  Pencil, KeyRound, ScanLine, Network
} from 'lucide-react'

const text = {
  app:['Parking Access Intelligence','停車場智慧門禁管理'],
  facility:['FACILITY ENGINEERING','設施工程管理'],
  workspace:['WORKSPACE','管理中心'],
  overview:['Overview','總覽'], cameras:['Cameras','攝影機'],
  vehicles:['Authorized Vehicles','授權車輛'], activity:['Access Events','通行紀錄'],
  system:['System Health','系統狀態'],
  site:['Yilan Facility','宜蘭廠區'],
  siteDesc:['Sander Electronic · Facility Engineering','三得電子 · 設施工程'],
  command:['Access Control Center','出入口監控中心'],
  subtitle:['Live facility visibility, license plate intelligence and vehicle authorization.','即時掌握車輛辨識、攝影機狀態與停車場通行授權。'],
  mode:['OBSERVATION MODE','僅監測模式'], gatesOff:['Physical gate controls are disabled.','實體閘門控制尚未啟用。'],
  registry:['Active vehicles','有效授權車輛'], feeds:['Healthy camera feeds','正常攝影機'],
  scans:['Live recognitions / 24h','即時辨識 / 24小時'], denied:['Denied / 24h','未授權 / 24小時'],
  local:['LOCAL PILOT','本地測試'], noHardware:['No gate connection','尚未連接閘門'],
  entrances:['Entrance overview','出入口總覽'], entranceDesc:['Two separate access points under one facility.','兩個獨立入口，統一監控管理。'],
  b1:['B1 · Basement','B1 · 地下室'], front:['Front parking','前方停車場'],
  shutter:['Existing rolling shutter','既有鐵捲門'], barrier:['Barrier gate proposed','規劃新增柵欄機'],
  disconnected:['Not connected','未連接'], observe:['Monitoring only','僅監測'],
  recent:['Recent recognition events','最近車牌辨識紀錄'], recentHint:['Actual recorded events. No sample or simulated metrics.','顯示實際紀錄，不使用模擬數據。'],
  viewAll:['View all events','查看全部紀錄'], plate:['License plate','車牌號碼'], area:['Location','位置'],
  time:['Date / time','日期／時間'], direction:['Direction','進出方向'], decision:['Decision','授權判定'],
  source:['Source','資料來源'], confidence:['Confidence','辨識信心度'], unauthorized:['Denied','未授權'],
  authorized:['Authorized','已授權'], unknown:['Unknown','未知'], live:['Live','即時'], test:['Test','測試'],
  entry:['Entry','進場'], exit:['Exit','離場'], unassigned:['Unassigned','未指定'],
  noEvents:['No recognition events yet','尚無辨識紀錄'],
  noEventsDesc:['Connect a camera or test a plate photograph to begin.','請連接攝影機或上傳車牌照片進行測試。'],
  noCameras:['No cameras configured','尚未設定攝影機'], noCamerasDesc:['Add an existing IP camera or a USB camera connected to this computer.','新增既有網路攝影機或連接至電腦的 USB 攝影機。'],
  noVehicles:['No vehicles registered','尚未登錄車輛'], noVehiclesDesc:['Register plates to enable authorization checks.','登錄車牌後即可進行授權判定。'],
  addCamera:['Add camera','新增攝影機'], addVehicle:['Register vehicle','登錄車輛'],
  cameraDesc:['Live preview, direction assignment and connection diagnostics.','即時畫面、進出方向設定與連線診斷。'],
  vehicleDesc:['Maintain the allowlist and access permissions for each entrance.','維護車牌白名單及各入口通行權限。'],
  activityDesc:['Review genuine observations and explicit image-test records.','查看實際辨識及標記清楚的照片測試紀錄。'],
  systemDesc:['Camera telemetry, service readiness and hardware integration status.','攝影機診斷、服務狀態及設備整合進度。'],
  cameraName:['Camera name','攝影機名稱'], cameraSource:['USB index or camera URL','USB 編號或攝影機網址'],
  cameraHelp:['Examples: 0 or rtsp://camera-address/stream','範例：0 或 rtsp://攝影機位址/stream'],
  cameraDirection:['Camera direction','攝影機進出方向'], chooseSite:['Access point','出入口'],
  add:['Add camera','新增攝影機'], cancel:['Cancel','取消'], save:['Save vehicle','儲存車輛'],
  active:['Active','啟用'], inactive:['Inactive','停用'], name:['Vehicle / department','車輛／部門'],
  zones:['Permitted entrances','允許入口'], both:['Both entrances','兩個入口'], b1only:['B1 only','僅 B1'],
  frontonly:['Front parking only','僅前方停車場'], expiration:['Valid until','授權有效期限'],
  optional:['Optional','選填'], deactivate:['Active authorization','啟用授權'],
  edit:['Edit','編輯'], remove:['Remove','移除'], confirmDelete:['Delete this record?','確定刪除此紀錄嗎？'],
  search:['Search license plates or departments','搜尋車牌或部門'], all:['All','全部'],
  checking:['Checking…','檢查中…'], testImage:['Test plate recognition','車牌辨識測試'],
  testImageDesc:['Upload a vehicle photo to evaluate OCR. Images are not stored.','上傳車牌照片測試 OCR，系統不儲存照片。'],
  chooseImage:['Choose photo','選擇照片'], runOCR:['Analyze image','辨識照片'],
  matches:['Recognized plates','辨識結果'], noMatch:['No supported plate detected','未偵測到支援格式的車牌'],
  status:['Status','狀態'], resolution:['Resolution','解析度'], reconnects:['Reconnects','重新連線次數'],
  lastFrame:['Last frame','最後畫面'], frameAge:['Receive age (not end-to-end)','接收時間差（非端到端延遲）'], captureFPS:['Capture FPS','擷取 FPS'], ocrMS:['OCR time','辨識耗時'], ocrOutcome:['OCR result','辨識結果'], ocrMatches:['Detected plates (confidence)','辨識車牌（信心值）'], ocrExpired:['Expired results','逾時結果'], recordMS:['First detection to commit','首次辨識至寫入'], dbMS:['DB commit time','資料庫寫入耗時'], previewAge:['Preview receive age','預覽接收時間差'], enabled:['Enabled','啟用'],
  cameraOffline:['Awaiting camera connection','等待攝影機連線'], refresh:['Refresh','重新整理'],
  systemReady:['Access application','門禁管理系統'], operational:['Service responding','服務正常'],
  ocrStatus:['OCR availability','辨識引擎狀態'], installed:['Installed','已安裝'], notInstalled:['Not installed','尚未安裝'],
  ocrReady:['Inference verified','推論已驗證'], ocrNotTested:['Not yet tested','尚未測試'], ocrFailed:['Inference error','推論錯誤'],
  integration:['Physical integration','實體設備整合'], notInstalledHardware:['Not installed','尚未安裝'],
  safeDesign:['Safety boundary','安全邊界'], safeDesc:['This software evaluates access rights only. Controllers, barriers, shutter relays, safety beams and manual overrides have no software connections in this release.','本版本僅判斷通行授權。尚未連接控制器、柵欄、鐵捲門繼電器、安全光柵或手動控制。'],
  signIn:['Administrator sign in','管理員登入'], password:['Administrator password','管理員密碼'],
  signOut:['Sign out','登出'], signInBtn:['Sign in','登入'],
  tryAgain:['Try again','重試'], unauthorizedHint:['This is an informational access decision, not an opening command.','授權結果僅供參考，不會發出開門指令。'],
  originalLogo:['SANDER','三得電子'], noFeed:['Waiting for live video','等待即時影像'], latest:['Latest activity','最新活動'],
  liveCam:['Video preview','即時預覽'], camerasConfigured:['Camera inventory','攝影機清單'],
  noPrivate:['Local-only pilot · Not for public network exposure','僅供本機測試 · 不可直接對外公開'],
  nav:['Navigation','導覽']
}
const navItems = [
  ['overview',LayoutDashboard,'overview'],
  ['cameras',Camera,'cameras'],
  ['vehicles',CarFront,'vehicles'],
  ['activity',History,'activity'],
  ['system',Settings2,'system'],
]
const t = (key,lang) => text[key]?.[lang === 'zh' ? 1 : 0] ?? key
const dateDisplay = (iso,lang) => {
  if(!iso)return '—'
  const d=new Date(iso)
  if(Number.isNaN(d.valueOf())) return iso
  return new Intl.DateTimeFormat(lang==='zh'?'zh-TW':'en-GB',{
    timeZone:'Asia/Taipei', year:'numeric', month:'2-digit', day:'2-digit',
    hour:'2-digit',minute:'2-digit',second:'2-digit',hour12:false
  }).format(d)
}
const zoneLabel = (z,lang) => z==='B1' ? t('b1',lang) : z==='FRONT' ? t('front',lang) : t('both',lang)
const dirLabel = (d,lang) => t(d==='ENTRY'?'entry':d==='EXIT'?'exit':'unassigned',lang)
const statusColors = {LIVE:'good',VIDEO_ONLY:'warn',STALE:'warn',CONNECTING:'warn',RECONNECTING:'warn',OCR_ERROR:'bad',OFFLINE:'bad',DISABLED:'muted'}

async function request(path,{method='GET',body,csrf='',isForm=false,signal}={}){
  const headers={}
  if(method!=='GET'&&csrf)headers['x-csrf-token']=csrf
  if(body&&!isForm)headers['Content-Type']='application/json'
  const response=await fetch('/api/'+path,{
    method,credentials:'same-origin',headers,signal,cache:'no-store',
    ...(body?{body:isForm?body:JSON.stringify(body)}:{})
  })
  let data
  try{data=await response.json()}catch{data={}}
  if(!response.ok)throw Object.assign(new Error(typeof data.detail==='string'?data.detail:'Request failed'),{status:response.status})
  return data
}
function Brand({compact=false,lang}){
  const [missing,setMissing]=useState(false)
  return <div className={'brand '+(compact?'brand-compact':'')}>
    {!missing?<img className="brand-logo" src="/sander-logo.png" alt="Sander Electronic" onError={()=>setMissing(true)}/>:<strong className="brand-wordmark">SANDER</strong>}
    {!compact&&<span className="brand-subline">{t('facility',lang)}</span>}
  </div>
}
function Tag({children,tone='muted',icon:Icon}){
  return <span className={'tag tag-'+tone}>{Icon&&<Icon size={13} strokeWidth={2.2}/>} {children}</span>
}
function Empty({icon:Icon,title,description,action}){
  return <div className="empty"><span className="empty-symbol"><Icon size={27}/></span><h3>{title}</h3><p>{description}</p>{action}</div>
}
function Stat({icon:Icon,label,value,detail,tone='blue'}){
  return <article className="stat-card">
    <div className="stat-card-top"><span>{label}</span><span className={'stat-icon tone-'+tone}><Icon size={19}/></span></div>
    <div className="stat-value">{value??'—'}</div>
    <div className="stat-footer">{detail}</div>
  </article>
}
function EventTable({events,lang,emptyDetail}){
  return <div className="table-scroll"><table className="data-table">
    <thead><tr><th>{t('time',lang)}</th><th>{t('plate',lang)}</th><th>{t('area',lang)}</th><th>{t('direction',lang)}</th><th>{t('decision',lang)}</th><th>{t('source',lang)}</th><th>{t('confidence',lang)}</th></tr></thead>
    <tbody>{events.length?events.map(e=><tr key={e.id}>
      <td className="nowrap text-sub">{dateDisplay(e.occurred_at,lang)}</td><td><span className="plate-chip">{e.plate}</span></td>
      <td className="nowrap">{zoneLabel(e.zone,lang)}</td>
      <td><span className="with-icon">{e.direction==='ENTRY'?<ArrowDownLeft size={14}/>:e.direction==='EXIT'?<ArrowUpRight size={14}/>:<MoreHorizontal size={14}/>} {dirLabel(e.direction,lang)}</span></td>
      <td><Tag tone={e.decision==='AUTHORIZED'?'good':'bad'} icon={e.decision==='AUTHORIZED'?CheckCircle2:ShieldX}>{t(e.decision==='AUTHORIZED'?'authorized':'unauthorized',lang)}</Tag></td>
      <td><Tag tone={e.source_kind==='TEST'?'warn':'muted'}>{t(e.source_kind==='TEST'?'test':'live',lang)}</Tag></td>
      <td>{Math.round((e.confidence||0)*100)}%</td>
    </tr>):<tr><td colSpan="7"><Empty icon={History} title={t('noEvents',lang)} description={emptyDetail||t('noEventsDesc',lang)}/></td></tr>}</tbody>
  </table></div>
}
function CameraCard({camera,lang,onDelete}){
  const [image,setImage]=useState(null)
  const status=camera.status||'OFFLINE'
  const live=['LIVE','VIDEO_ONLY','OCR_ERROR'].includes(status)
  useEffect(()=>{
    let active=true, timer, controller, current=null
    setImage(null)
    if(!live)return
    async function refresh(){
      controller=new AbortController()
      const timeout=setTimeout(()=>controller.abort(),2500)
      try{
        const response=await fetch('/api/cameras/'+camera.id+'/frame.jpg',{cache:'no-store',signal:controller.signal,credentials:'same-origin'})
        if(!response.ok)throw new Error('preview unavailable')
        const blob=await response.blob()
        if(!active)return
        const next=URL.createObjectURL(blob)
        const previous=current
        current=next
        setImage(next)
        if(previous)URL.revokeObjectURL(previous)
      }catch{
        if(active){
          setImage(null)
          if(current)URL.revokeObjectURL(current)
          current=null
        }
      }finally{
        clearTimeout(timeout)
        if(active)timer=setTimeout(refresh,200)
      }
    }
    refresh()
    return ()=>{
      active=false
      clearTimeout(timer)
      controller?.abort()
      if(current)URL.revokeObjectURL(current)
    }
  },[camera.id,live])
  return <article className="camera-card">
    <div className="feed">
      <div className="feed-top"><Tag tone={statusColors[status]||'muted'} icon={Radio}>{status.replaceAll('_',' ')}</Tag><span className="feed-code">{camera.zone}</span></div>
      {live&&image?<img alt={'Live preview: '+camera.name} src={image}/>:<div className="feed-empty"><VideoOff size={34}/><span>{t('noFeed',lang)}</span><small>{camera.last_error_code||status}</small></div>}
      <div className="feed-overlay"><ScanLine size={15}/> {t('liveCam',lang)}</div>
    </div>
    <div className="camera-body">
      <div className="camera-title"><div><h3>{camera.name}</h3><p>{zoneLabel(camera.zone,lang)} · {dirLabel(camera.direction,lang)}</p></div><button className="icon-button danger-hover" onClick={()=>onDelete(camera)} title={t('remove',lang)}><Trash2 size={16}/></button></div>
      <div className="cam-meta"><span><MonitorDot size={14}/> {camera.frame_width&&camera.frame_height?camera.frame_width+' × '+camera.frame_height:'—'}</span><span><RefreshCw size={14}/> {camera.reconnect_count||0} {t('reconnects',lang).toLowerCase()}</span></div>
      <div className="cam-address">{camera.source_label||'—'}</div>
    </div>
  </article>
}
function Dialog({title,onClose,children,desc}){
  useEffect(()=>{
    function esc(e){if(e.key==='Escape')onClose()}
    document.addEventListener('keydown',esc)
    return()=>document.removeEventListener('keydown',esc)
  },[onClose])
  return <div className="modal-shade" onMouseDown={e=>{if(e.target===e.currentTarget)onClose()}}><section className="modal" role="dialog" aria-modal="true" aria-label={title}>
    <header className="modal-heading"><div><h2>{title}</h2>{desc&&<p>{desc}</p>}</div><button className="icon-button" onClick={onClose} aria-label="Close"><X size={20}/></button></header>
    {children}
  </section></div>
}
const initialVehicle={plate:'',owner:'',zones:'BOTH',active:true,expires_on:''}
const initialCamera={name:'',zone:'B1',direction:'UNSPECIFIED',source:'',enabled:true}
export default function App(){
  const [lang,setLang]=useState(()=>localStorage.getItem('sander-lpr-lang')==='zh'?'zh':'en')
  const [page,setPage]=useState('overview')
  const [mobileNav,setMobileNav]=useState(false)
  const [session,setSession]=useState(null)
  const [password,setPassword]=useState('')
  const [loginError,setLoginError]=useState('')
  const [data,setData]=useState({overview:{},vehicles:[],cameras:[],events:[],accessPoints:[]})
  const [lastUpdate,setLastUpdate]=useState(null)
  const [eventFeedError,setEventFeedError]=useState(false)
  const [error,setError]=useState('')
  const [modal,setModal]=useState(null)
  const [form,setForm]=useState(initialVehicle)
  const [camForm,setCamForm]=useState(initialCamera)
  const [search,setSearch]=useState('')
  const [busy,setBusy]=useState(false)
  const [imageZone,setImageZone]=useState('B1')
  const [file,setFile]=useState(null)
  const [ocrResult,setOcrResult]=useState(null)
  const csrf=session?.csrf||''
  function switchLang(){const next=lang==='en'?'zh':'en';setLang(next);localStorage.setItem('sander-lpr-lang',next)}
  const load=useCallback(async()=>{
    if(!session)return
    try{
      const [overview,vehicles,cameras,accessPoints]=await Promise.all([
        request('overview'),request('vehicles'),request('cameras'),request('access-points')
      ])
      setData(prev=>({...prev,overview,vehicles,cameras,accessPoints}));setLastUpdate(new Date());setError('')
    }catch(e){setError(e.message);if(e.status===401||e.status===403)setSession(null)}
  },[session])
  useEffect(()=>{request('me').then(setSession).catch(e=>{setSession(null);setLoginError('')})},[])
  useEffect(()=>{if(!session)return;load();const timer=setInterval(load,10000);return()=>clearInterval(timer)},[load,session])
  // Fast event refresh is separate from the heavier inventory/overview refresh.
  // At most one event request in flight; abort on timeout, page change or logout.
  useEffect(()=>{
    if(!session){setData(prev=>({...prev,events:[]}));setEventFeedError(false);return}
    if(!['overview','activity'].includes(page))return
    let active=true, timer, controller
    async function refreshEvents(){
      controller=new AbortController()
      const timeout=setTimeout(()=>controller.abort(),2000)
      try{
        const events=await request('events/live?limit=200',{signal:controller.signal})
        if(active){setData(prev=>({...prev,events}));setEventFeedError(false)}
      }catch(e){
        if(active){
          setEventFeedError(true)
          if(e.status===401||e.status===403)setSession(null)
        }
      }finally{
        clearTimeout(timeout)
        if(active)timer=setTimeout(refreshEvents,250)
      }
    }
    refreshEvents()
    return ()=>{active=false;clearTimeout(timer);controller?.abort()}
  },[session,page])
  const authorized=useMemo(()=>data.vehicles.filter(v=>v.active),[data.vehicles])
  const filteredVehicles=useMemo(()=>data.vehicles.filter(v=>[v.plate,v.owner].some(x=>String(x||'').toLowerCase().includes(search.toLowerCase()))),[data.vehicles,search])
  const liveCameras=data.cameras.filter(c=>['LIVE','VIDEO_ONLY'].includes(c.status)).length
  const submitVehicle=async e=>{
    e.preventDefault();setBusy(true)
    try{
      await request(modal?.id?'vehicles/'+modal.id:'vehicles',{method:modal?.id?'PUT':'POST',csrf,body:{...form,expires_on:form.expires_on||null}})
      setModal(null);setForm(initialVehicle);await load()
    }catch(e){setError(e.message)}finally{setBusy(false)}
  }
  const submitCamera=async e=>{
    e.preventDefault();setBusy(true)
    try{await request('cameras',{method:'POST',csrf,body:camForm});setModal(null);setCamForm(initialCamera);await load()}
    catch(e){setError(e.message)}finally{setBusy(false)}
  }
  const delVehicle=async vehicle=>{
    if(!window.confirm(t('confirmDelete',lang)))return
    try{await request('vehicles/'+vehicle.id,{method:'DELETE',csrf});await load()}catch(e){setError(e.message)}
  }
  const delCamera=async camera=>{
    if(!window.confirm(t('confirmDelete',lang)))return
    try{await request('cameras/'+camera.id,{method:'DELETE',csrf});await load()}catch(e){setError(e.message)}
  }
  const tryImage=async e=>{
    e.preventDefault();if(!file)return;setBusy(true);setOcrResult(null)
    try{
      const body=new FormData();body.append('file',file);body.append('zone',imageZone)
      const result=await request('recognition/image',{method:'POST',csrf,body,isForm:true})
      setOcrResult(result);await load()
    }catch(e){setError(e.message)}finally{setBusy(false)}
  }
  const login=async e=>{
    e.preventDefault();setBusy(true);setLoginError('')
    try{setSession(await request('login',{method:'POST',body:{password}}));setPassword('')}
    catch(e){setLoginError(e.message)}finally{setBusy(false)}
  }
  const logout=async()=>{try{await request('logout',{method:'POST',csrf})}catch{}setSession(null)}
  const navigate=target=>{setPage(target);setMobileNav(false)}
  if(!session)return <div className="auth-screen"><div className="auth-card"><Brand lang={lang}/><div className="auth-hero"><ShieldCheck size={27}/></div><h1>{t('signIn',lang)}</h1><p>{t('app',lang)}</p><form onSubmit={login}><label>{t('password',lang)}<input type="password" autoFocus required value={password} onChange={e=>setPassword(e.target.value)}/></label><button type="submit" disabled={busy} className="button primary full">{t('signInBtn',lang)} <ArrowRight size={17}/></button>{loginError&&<p className="field-error">{loginError}</p>}</form></div></div>
  const {overview,events,cameras,accessPoints}=data
  return <div className="app">
    {mobileNav&&<div className="nav-backdrop" onClick={()=>setMobileNav(false)}/>}
    <aside className={'sidebar '+(mobileNav?'sidebar-open':'')}>
      <div className="sidebar-brand"><Brand lang={lang}/></div>
      <div className="sidebar-site"><span className="site-icon"><Building2 size={19}/></span><div><strong>{t('site',lang)}</strong><small>{t('siteDesc',lang)}</small></div><ChevronDown size={15}/></div>
      <p className="nav-label">{t('workspace',lang)}</p>
      <nav aria-label={t('nav',lang)}>{navItems.map(([key,Icon,label])=><button key={key} className={'nav-link '+(page===key?'active':'')} onClick={()=>navigate(key)}><Icon size={19} strokeWidth={page===key?2.3:1.8}/><span>{t(label,lang)}</span>{page===key&&<span className="nav-selected"/>}</button>)}</nav>
      <div className="sidebar-spacer"/>
      <div className="sidebar-safety"><div className="safety-head"><ShieldCheck size={17}/>{t('mode',lang)}</div><p>{t('gatesOff',lang)}</p><span className="safety-code"><span className="led orange"/> {t('noHardware',lang)}</span></div>
      <div className="sidebar-bottom"><span>FACILITY SYSTEMS <b> / 03</b></span><span>v0.3</span></div>
    </aside>
    <div className="main-shell">
      <header className="topbar"><div className="breadcrumbs"><button className="icon-button mobile-menu" onClick={()=>setMobileNav(v=>!v)}><Menu size={20}/></button><span className="breadcrumb-parent">{t('site',lang)}</span><ChevronRight size={15}/><strong>{t(page,lang)}</strong></div>
        <div className="header-actions"><span className="header-time"><Clock3 size={14}/>{lastUpdate?dateDisplay(lastUpdate.toISOString(),lang):'—'}</span><button className="head-button" title={t('refresh',lang)} onClick={load}><RefreshCw size={17}/></button><button className="lang-button" onClick={switchLang}><span>文/A</span>{lang==='en'?'繁體中文':'English'}</button>{!session.local_no_auth&&<button className="head-button" title={t('signOut',lang)} onClick={logout}><LogOut size={17}/></button>}</div>
      </header>
      <main className="content">
        {error&&<div className="error-banner"><CircleAlert size={17}/><span>{error}</span><button className="icon-button" onClick={()=>setError('')}><X size={16}/></button></div>}
        <div className="page-title"><div><div className="overline"><span className="overline-bar"/>{t('facility',lang)}<span className="overline-separator">/</span>{t(page,lang).toUpperCase()}</div><h1>{page==='overview'?t('command',lang):t(page,lang)}</h1><p>{t(page==='overview'?'subtitle':page==='cameras'?'cameraDesc':page==='vehicles'?'vehicleDesc':page==='activity'?'activityDesc':'systemDesc',lang)}</p></div><div className="page-actions">{page==='vehicles'?<button className="button primary" onClick={()=>{setForm(initialVehicle);setModal({type:'vehicle'})}}><Plus size={17}/>{t('addVehicle',lang)}</button>:page==='cameras'?<button className="button primary" onClick={()=>{setCamForm(initialCamera);setModal({type:'camera'})}}><Plus size={17}/>{t('addCamera',lang)}</button>:<span className="mode-pill"><span className="led orange"/> {t('mode',lang)}</span>}</div></div>
        {page==='overview'&&<>
          <div className="hero-banner">
            <div className="hero-content"><div className="hero-kicker"><ShieldCheck size={15}/>{t('mode',lang)}</div><h2>{t('app',lang)}</h2><p>{t('gatesOff',lang)}</p><div className="hero-pills"><span><MonitorDot size={14}/>{t('local',lang)}</span><span><LockKeyhole size={14}/>{t('noHardware',lang)}</span></div></div>
            <div className="hero-graphic" aria-hidden="true"><div className="graphic-scan"><ScanLine size={120} strokeWidth={.8}/><div className="graphic-plate">ABC - 1234</div></div></div>
          </div>
          <div className="metric-grid">
            <Stat icon={CarFront} label={t('registry',lang)} value={overview.registered_vehicles??0} detail={t('active',lang)} tone="blue"/>
            <Stat icon={Camera} label={t('feeds',lang)} value={overview.healthy_cameras??liveCameras} detail={String(cameras.length)+' '+t('camerasConfigured',lang).toLowerCase()} tone="purple"/>
            <Stat icon={ScanLine} label={t('scans',lang)} value={overview.events_24h??0} detail={t('latest',lang)} tone="cyan"/>
            <Stat icon={ShieldX} label={t('denied',lang)} value={overview.denied_24h??0} detail={t('unauthorizedHint',lang)} tone="orange"/>
          </div>
          <div className="section-heading"><div><h2>{t('entrances',lang)}</h2><p>{t('entranceDesc',lang)}</p></div><button className="text-button" onClick={()=>navigate('cameras')}>{t('cameras',lang)} <ArrowRight size={16}/></button></div>
          <div className="gate-grid">{['B1','FRONT'].map((z,i)=><article className="gate-card" key={z}>
            <div className={'gate-visual '+(i?'front-visual':'basement-visual')}><div className="gate-icon"><Building2 size={32}/></div><span className="gate-number">0{i+1}</span><span className="gate-path"/><div className="gate-car"><CarFront size={42}/></div></div>
            <div className="gate-detail"><div><p className="gate-small">{t(i?'front':'b1',lang).toUpperCase()}</p><h3>{t(i?'barrier':'shutter',lang)}</h3></div><Tag tone="warn" icon={LockKeyhole}>{t('disconnected',lang)}</Tag></div>
            <div className="gate-meta"><span><Camera size={14}/>{cameras.filter(c=>c.zone===z).length} {t('cameras',lang)}</span><span><ShieldCheck size={14}/>{t('observe',lang)}</span></div>
          </article>)}</div>
          <section className="panel recent-panel"><div className="panel-header"><div><h2>{t('recent',lang)}</h2><p>{t('recentHint',lang)}</p></div><button className="text-button" onClick={()=>navigate('activity')}>{t('viewAll',lang)} <ArrowRight size={15}/></button></div>{eventFeedError&&<p role="status">{lang==='en'?'Live event feed delayed':'即時通行紀錄延遲'}</p>}<EventTable events={events.slice(0,6)} lang={lang}/></section>
        </>}
        {page==='cameras'&&<>
          <div className="section-heading tight"><div><h2>{t('camerasConfigured',lang)}</h2><p>{cameras.length} {t('cameras',lang).toLowerCase()} · {liveCameras} {t('operational',lang).toLowerCase()}</p></div><Tag tone="warn" icon={Info}>{t('observe',lang)}</Tag></div>
          {cameras.length?<div className="camera-grid">{cameras.map(camera=><CameraCard key={camera.id} camera={camera} lang={lang} onDelete={delCamera}/>)}</div>:<section className="panel"><Empty icon={Camera} title={t('noCameras',lang)} description={t('noCamerasDesc',lang)} action={<button className="button primary" onClick={()=>{setCamForm(initialCamera);setModal({type:'camera'})}}><Plus size={17}/>{t('addCamera',lang)}</button>}/></section>}
          <section className="panel upload-panel"><div className="panel-header"><div><h2>{t('testImage',lang)}</h2><p>{t('testImageDesc',lang)}</p></div><Tag tone={overview.ocr_status==='OK'?'good':'warn'} icon={Activity}>{t(overview.ocr_status==='OK'?'ocrReady':overview.ocr_status==='ERROR'?'ocrFailed':overview.ocr_installed?'ocrNotTested':'notInstalled',lang)} OCR</Tag></div>
            <form onSubmit={tryImage} className="upload-form"><label className="upload-drop"><UploadCloud size={27}/><strong>{file?file.name:t('chooseImage',lang)}</strong><small>JPEG / PNG / WebP · 6 MB max</small><input type="file" accept="image/jpeg,image/png,image/webp" onChange={e=>setFile(e.target.files[0]||null)}/></label><label className="field"><span>{t('chooseSite',lang)}</span><select value={imageZone} onChange={e=>setImageZone(e.target.value)}><option value="B1">{t('b1',lang)}</option><option value="FRONT">{t('front',lang)}</option></select></label><button disabled={!file||busy} type="submit" className="button primary"><ScanLine size={17}/>{t('runOCR',lang)}</button></form>
            {ocrResult&&<div className="ocr-result"><strong>{t('matches',lang)}</strong>{ocrResult.matches.length?<div className="match-list">{ocrResult.matches.map(m=><div key={m.id}><span className="plate-chip">{m.plate}</span><Tag tone={m.decision==='AUTHORIZED'?'good':'bad'}>{t(m.decision==='AUTHORIZED'?'authorized':'unauthorized',lang)}</Tag><span>{Math.round(m.confidence*100)}%</span></div>)}</div>:<p>{t('noMatch',lang)}</p>}</div>}
          </section>
        </>}
        {page==='vehicles'&&<>
          <section className="panel table-panel"><div className="panel-header vehicle-toolbar"><div><h2>{t('vehicles',lang)}</h2><p>{data.vehicles.length} {t('vehicles',lang).toLowerCase()} · {authorized.length} {t('active',lang).toLowerCase()}</p></div><label className="search-field"><Search size={17}/><input aria-label={t('search',lang)} placeholder={t('search',lang)} value={search} onChange={e=>setSearch(e.target.value)}/></label></div>
            {filteredVehicles.length?<div className="table-scroll"><table className="data-table vehicles-table"><thead><tr><th>{t('plate',lang)}</th><th>{t('name',lang)}</th><th>{t('zones',lang)}</th><th>{t('expiration',lang)}</th><th>{t('status',lang)}</th><th/></tr></thead><tbody>{filteredVehicles.map(v=><tr key={v.id}><td><span className="plate-chip">{v.plate}</span></td><td>{v.owner||'—'}</td><td>{zoneLabel(v.zones,lang)}</td><td className="nowrap">{v.expires_on||'—'}</td><td><Tag tone={v.active?'good':'muted'}>{t(v.active?'active':'inactive',lang)}</Tag></td><td><div className="table-actions"><button className="icon-button" title={t('edit',lang)} onClick={()=>{setForm({...v,expires_on:v.expires_on||''});setModal({type:'vehicle',id:v.id})}}><Pencil size={16}/></button><button className="icon-button danger-hover" title={t('remove',lang)} onClick={()=>delVehicle(v)}><Trash2 size={16}/></button></div></td></tr>)}</tbody></table></div>:<Empty icon={CarFront} title={t('noVehicles',lang)} description={t('noVehiclesDesc',lang)} action={<button className="button primary" onClick={()=>{setForm(initialVehicle);setModal({type:'vehicle'})}}><Plus size={17}/>{t('addVehicle',lang)}</button>}/>}</section>
        </>}
        {page==='activity'&&<section className="panel recent-panel"><div className="panel-header"><div><h2>{t('activity',lang)}</h2><p>{t('activityDesc',lang)} · {events.length}</p></div><button className="button secondary small" onClick={load}><RefreshCw size={15}/>{t('refresh',lang)}</button></div>{eventFeedError&&<p role="status">{lang==='en'?'Live event feed delayed':'即時通行紀錄延遲'}</p>}<EventTable events={events} lang={lang}/></section>}
        {page==='system'&&<>
          <div className="system-grid"><section className="panel system-card"><span className="system-icon tone-blue"><Server size={22}/></span><h3>{t('systemReady',lang)}</h3><Tag tone="good" icon={CheckCircle2}>{t('operational',lang)}</Tag><p>{t('local',lang)} · FastAPI</p></section>
            <section className="panel system-card"><span className="system-icon tone-purple"><ScanLine size={22}/></span><h3>{t('ocrStatus',lang)}</h3><Tag tone={overview.ocr_status==='OK'?'good':'warn'} icon={overview.ocr_status==='OK'?CheckCircle2:CircleAlert}>{t(overview.ocr_status==='OK'?'ocrReady':overview.ocr_status==='ERROR'?'ocrFailed':overview.ocr_installed?'ocrNotTested':'notInstalled',lang)}</Tag><p>RapidOCR / ONNX Runtime</p></section>
            <section className="panel system-card"><span className="system-icon tone-orange"><LockKeyhole size={22}/></span><h3>{t('integration',lang)}</h3><Tag tone="warn">{t('disconnected',lang)}</Tag><p>{t('noHardware',lang)}</p></section></div>
          <section className="panel"><div className="panel-header"><div><h2>{t('camerasConfigured',lang)}</h2><p>{t('systemDesc',lang)}</p></div><button onClick={load} className="button secondary small"><RefreshCw size={15}/>{t('refresh',lang)}</button></div>
            <div className="table-scroll"><table className="data-table"><thead><tr><th>{t('cameraName',lang)}</th><th>{t('status',lang)}</th><th>{t('resolution',lang)}</th><th>{t('frameAge',lang)}</th><th>{t('captureFPS',lang)}</th><th>{t('ocrMS',lang)}</th><th>{t('ocrOutcome',lang)}</th><th>{t('ocrMatches',lang)}</th><th>{t('ocrExpired',lang)}</th><th>{t('recordMS',lang)}</th><th>{t('dbMS',lang)}</th><th>{t('previewAge',lang)}</th><th>{t('reconnects',lang)}</th><th>{t('lastFrame',lang)}</th></tr></thead><tbody>{cameras.length?cameras.map(c=><tr key={c.id}><td>{c.name}</td><td><Tag tone={statusColors[c.status]||'muted'}>{c.status||'—'}</Tag></td><td>{c.frame_width?c.frame_width+'×'+c.frame_height:'—'}</td><td>{c.frame_age_seconds!=null?c.frame_age_seconds+'s':'—'}</td><td>{c.capture_fps??'—'}</td><td>{c.ocr_inference_ms!=null?c.ocr_inference_ms+' ms':'—'}</td><td>{c.ocr_outcome||'—'}</td><td>{c.ocr_matches?.length?c.ocr_matches.map(m=>m.plate+' ('+Math.round(m.confidence*100)+'%)').join(', '):'—'}</td><td>{c.ocr_expired_results??0}</td><td>{c.last_record_ms!=null?c.last_record_ms+' ms':'—'}</td><td>{c.last_db_write_ms!=null?c.last_db_write_ms+' ms':'—'}</td><td>{c.preview_age_seconds!=null?c.preview_age_seconds+'s':'—'}</td><td>{c.reconnect_count||0}</td><td>{dateDisplay(c.last_seen,lang)}</td></tr>):<tr><td colSpan="14"><Empty icon={Camera} title={t('noCameras',lang)} description={t('noCamerasDesc',lang)}/></td></tr>}</tbody></table></div>
          </section>
          <section className="panel"><div className="panel-header"><div><h2>{t('integration',lang)}</h2><p>{t('safeDesc',lang)}</p></div></div><div className="access-rows">{(accessPoints||[]).map(p=><div key={p.zone}><span className="access-zone">{p.zone}</span><div><strong>{p.name}</strong><small>{p.equipment?.replaceAll('_',' ')}</small></div><Tag tone="warn" icon={LockKeyhole}>{t('disconnected',lang)}</Tag></div>)}</div></section>
          <div className="system-warning"><Info size={19}/><div><strong>{t('safeDesign',lang)}</strong><p>{t('safeDesc',lang)}</p></div></div>
        </>}
      </main>
      <footer><span>© SANDER ELECTRONIC · FACILITY ENGINEERING</span><span>{t('noPrivate',lang)} · v0.3</span></footer>
    </div>
    {modal?.type==='vehicle'&&<Dialog onClose={()=>setModal(null)} title={t(modal.id?'edit':'addVehicle',lang)} desc={t('vehicleDesc',lang)}>
      <form className="modal-form" onSubmit={submitVehicle}>
        <label className="field"><span>{t('plate',lang)} *</span><input required maxLength={16} value={form.plate} onChange={e=>setForm({...form,plate:e.target.value})} placeholder="ABC-1234"/></label>
        <label className="field"><span>{t('name',lang)}</span><input maxLength={120} value={form.owner} onChange={e=>setForm({...form,owner:e.target.value})}/></label>
        <label className="field"><span>{t('zones',lang)}</span><select value={form.zones} onChange={e=>setForm({...form,zones:e.target.value})}><option value="BOTH">{t('both',lang)}</option><option value="B1">{t('b1only',lang)}</option><option value="FRONT">{t('frontonly',lang)}</option></select></label>
        <label className="field"><span>{t('expiration',lang)} ({t('optional',lang)})</span><input type="date" value={form.expires_on} onChange={e=>setForm({...form,expires_on:e.target.value})}/></label>
        <label className="check-field"><input type="checkbox" checked={form.active} onChange={e=>setForm({...form,active:e.target.checked})}/>{t('deactivate',lang)}</label>
        <div className="modal-actions"><button type="button" className="button secondary" onClick={()=>setModal(null)}>{t('cancel',lang)}</button><button type="submit" disabled={busy} className="button primary"><Check size={17}/>{t('save',lang)}</button></div>
      </form></Dialog>}
    {modal?.type==='camera'&&<Dialog onClose={()=>setModal(null)} title={t('addCamera',lang)} desc={t('cameraDesc',lang)}>
      <form onSubmit={submitCamera} className="modal-form">
        <label className="field"><span>{t('cameraName',lang)} *</span><input required maxLength={100} placeholder="B1 Entrance Camera" value={camForm.name} onChange={e=>setCamForm({...camForm,name:e.target.value})}/></label>
        <label className="field"><span>{t('chooseSite',lang)}</span><select value={camForm.zone} onChange={e=>setCamForm({...camForm,zone:e.target.value})}><option value="B1">{t('b1',lang)}</option><option value="FRONT">{t('front',lang)}</option></select></label>
        <label className="field"><span>{t('cameraDirection',lang)}</span><select value={camForm.direction} onChange={e=>setCamForm({...camForm,direction:e.target.value})}><option value="UNSPECIFIED">{t('unassigned',lang)}</option><option value="ENTRY">{t('entry',lang)}</option><option value="EXIT">{t('exit',lang)}</option></select></label>
        <label className="field"><span>{t('cameraSource',lang)} *</span><input required maxLength={2048} placeholder="0 or rtsp://192.168.1.50/stream" value={camForm.source} onChange={e=>setCamForm({...camForm,source:e.target.value})}/><small>{t('cameraHelp',lang)}</small></label>
        <div className="modal-actions"><button type="button" className="button secondary" onClick={()=>setModal(null)}>{t('cancel',lang)}</button><button disabled={busy} type="submit" className="button primary"><Plus size={17}/>{t('add',lang)}</button></div>
      </form></Dialog>}
  </div>
}
