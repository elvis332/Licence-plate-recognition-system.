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
  accounts:['Accounts & audit','帳號與稽核'], username:['Username','使用者名稱'],
  role:['Role','權限角色'], adminRole:['Administrator','管理員'],
  operatorRole:['Operator','操作員'], viewerRole:['Viewer','唯讀人員'],
  newAccount:['Create account','新增帳號'], saveAccount:['Save account','儲存帳號'],
  accountHelp:['Named accounts are required before server deployment. Local pilot actions are recorded as LOCAL_PILOT.','正式部署前須啟用具名帳號。本機測試操作記錄為 LOCAL_PILOT。'],
  auditTitle:['Recent audit records','最近稽核紀錄'], actor:['Actor','操作人員'],
  action:['Action','操作'], target:['Target','目標'], outcome:['HTTP status','HTTP 狀態'],
  accountPassword:['Password (12+ characters)','密碼（至少12字元）'],
  keepPassword:['Leave blank to retain the current password','留空保留原密碼'],
  fromDate:['From date','開始日期'], toDate:['To date','結束日期'],
  filter:['Apply filters','套用篩選'], clearFilters:['Clear','清除'],
  exportExcel:['Export Excel','匯出 Excel'], previous:['Previous','上一頁'],
  next:['Next','下一頁'], records:['records','筆紀錄'], readOnly:['Read only','唯讀'],
  historyHint:['Retained observations, not confirmed vehicle passages. Dates use Taiwan time.','保留的辨識紀錄，並非已確認通行；日期採台灣時間。'],
  exportLimit:['Narrow filters to export at most 10,000 records.','請縮小篩選範圍，每次最多匯出 10,000 筆紀錄。'],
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
  editCamera:['Edit camera','編輯攝影機'],
  sourceKeep:['Leave blank to keep the existing camera stream and credentials.','留空表示保留目前的串流網址及登入憑證。'],
  roiTitle:['Recognition area · % of full frame','辨識範圍 · 佔畫面百分比'],
  roiHelp:['OCR examines only the outlined area. Keep 0 / 0 / 100 / 100 to scan the whole view.','OCR 僅分析框選範圍；設定 0 / 0 / 100 / 100 可辨識完整畫面。'],
  roiLeft:['Left %','左側 %'], roiTop:['Top %','上方 %'],
  roiWidth:['Width %','寬度 %'], roiHeight:['Height %','高度 %'],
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
  lastFrame:['Last frame','最後畫面'], frameAge:['Frame age','影像延遲'], enabled:['Enabled','啟用'],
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
  ['accounts',KeyRound,'accounts'],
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

async function request(path,{method='GET',body,csrf='',isForm=false}={}){
  const headers={}
  if(method!=='GET'&&csrf)headers['x-csrf-token']=csrf
  if(body&&!isForm)headers['Content-Type']='application/json'
  const response=await fetch('/api/'+path,{
    method,credentials:'same-origin',headers,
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
function CameraCard({camera,lang,onDelete,onEdit,tick,canManage}){
  const [broken,setBroken]=useState(false)
  const status=camera.status||'OFFLINE', live=['LIVE','VIDEO_ONLY','OCR_ERROR','EVENT_ERROR'].includes(status)
  useEffect(()=>setBroken(false),[tick,camera.id])
  return <article className="camera-card">
    <div className="feed">
      <div className="feed-top"><Tag tone={statusColors[status]||'muted'} icon={Radio}>{status.replaceAll('_',' ')}</Tag><span className="feed-code">{camera.zone}</span></div>
      {live&&!broken?<img alt={'Live preview: '+camera.name} src={'/api/cameras/'+camera.id+'/frame.jpg?t='+tick} onError={()=>setBroken(true)}/>:<div className="feed-empty"><VideoOff size={34}/><span>{t('noFeed',lang)}</span><small>{camera.last_error_code||status}</small></div>}
      {live&&!broken&&camera.frame_width>0&&camera.frame_height>0&&
        (camera.roi_left!==0 || camera.roi_top!==0 || camera.roi_width!==100 || camera.roi_height!==100)&&
        <svg className="feed-roi-svg" viewBox={'0 0 '+camera.frame_width+' '+camera.frame_height} preserveAspectRatio="xMidYMid meet" aria-label={t('roiTitle',lang)}>
          <rect x={camera.frame_width*(camera.roi_left??0)/100} y={camera.frame_height*(camera.roi_top??0)/100}
            width={camera.frame_width*(camera.roi_width??100)/100} height={camera.frame_height*(camera.roi_height??100)/100}
            fill="none" stroke="#67e9cb" strokeWidth="2" vectorEffect="non-scaling-stroke"/>
        </svg>}
      <div className="feed-overlay"><ScanLine size={15}/> {t('liveCam',lang)}</div>
    </div>
    <div className="camera-body">
      <div className="camera-title"><div><h3>{camera.name}</h3><p>{zoneLabel(camera.zone,lang)} · {dirLabel(camera.direction,lang)}</p></div>{canManage&&<div className="table-actions"><button className="icon-button" onClick={()=>onEdit(camera)} title={t('editCamera',lang)} aria-label={t('editCamera',lang)}><Pencil size={16}/></button><button className="icon-button danger-hover" onClick={()=>onDelete(camera)} title={t('remove',lang)} aria-label={t('remove',lang)}><Trash2 size={16}/></button></div>}</div>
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
const emptyFilters={plate:'',zone:'',direction:'',decision:'',source_kind:'',start:'',end:''}
function HistoryPanel({lang,canExport}){
  const [draft,setDraft]=useState(emptyFilters)
  const [filters,setFilters]=useState(emptyFilters)
  const [offset,setOffset]=useState(0)
  const [result,setResult]=useState({items:[],total:0,limit:50})
  const [error,setError]=useState('')
  const [busy,setBusy]=useState(false)
  const [reload,setReload]=useState(0)
  const params=useMemo(()=>new URLSearchParams(Object.entries(filters).filter(([,v])=>v)),[filters])
  useEffect(()=>{
    let current=true
    setBusy(true);setError('')
    request('history?'+new URLSearchParams([...params,['limit','50'],['offset',String(offset)]])).then(r=>{if(current)setResult(r)}).catch(e=>{if(current){setError(e.message);setResult({items:[],total:0,limit:50})}}).finally(()=>{if(current)setBusy(false)})
    return()=>{current=false}
  },[params,offset,reload])
  const apply=e=>{e.preventDefault();setOffset(0);setFilters({...draft})}
  const clear=()=>{setDraft(emptyFilters);setFilters({...emptyFilters});setOffset(0)}
  const download=async()=>{
    try{
      setError('')
      const response=await fetch('/api/history/export.xlsx?'+params,{credentials:'same-origin'})
      if(!response.ok){const data=await response.json();throw Error(typeof data.detail==='string'?data.detail:'Export failed')}
      const url=URL.createObjectURL(await response.blob())
      const a=document.createElement('a');a.href=url;a.download='sander-lpr-events.xlsx';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)
    }catch(e){setError(e.message)}
  }
  const options=(key,values)=> <label className="field"><span>{t(key==='zone'?'area':key==='source_kind'?'source':key,lang)}</span><select value={draft[key]} onChange={e=>setDraft({...draft,[key]:e.target.value})}><option value="">{t('all',lang)}</option>{values.map(([v,label])=><option value={v} key={v}>{t(label,lang)}</option>)}</select></label>
  return <section className="panel recent-panel"><div className="panel-header"><div><h2>{t('activity',lang)}</h2><p>{t('historyHint',lang)}</p></div><button className="button secondary small" onClick={()=>setReload(v=>v+1)}><RefreshCw size={15}/>{t('refresh',lang)}</button></div>
    <form className="history-filters" onSubmit={apply}>
      <label className="field"><span>{t('plate',lang)}</span><input maxLength={16} value={draft.plate} onChange={e=>setDraft({...draft,plate:e.target.value})} placeholder="ABC-1234"/></label>
      {options('zone',[['B1','b1'],['FRONT','front']])}
      {options('direction',[['ENTRY','entry'],['EXIT','exit'],['UNSPECIFIED','unassigned']])}
      {options('decision',[['AUTHORIZED','authorized'],['DENIED','unauthorized']])}
      {options('source_kind',[['CAMERA','live'],['TEST','test']])}
      <label className="field"><span>{t('fromDate',lang)}</span><input type="date" value={draft.start} onChange={e=>setDraft({...draft,start:e.target.value})}/></label>
      <label className="field"><span>{t('toDate',lang)}</span><input type="date" value={draft.end} onChange={e=>setDraft({...draft,end:e.target.value})}/></label>
      <div className="table-actions"><button className="button primary" type="submit"><Search size={15}/>{t('filter',lang)}</button><button type="button" className="button secondary" onClick={clear}>{t('clearFilters',lang)}</button></div>
    </form>
    {error&&<div className="error-banner">{error}</div>}
    <div className="history-summary"><strong>{busy?t('checking',lang):result.total+' '+t('records',lang)}</strong>{canExport&&<button className="button secondary small" disabled={busy||result.total===0||result.total>10000} onClick={download}><FileText size={16}/>{t('exportExcel',lang)}</button>}</div>
    {result.total>10000&&<p className="history-summary">{t('exportLimit',lang)}</p>}
    <EventTable events={result.items} lang={lang} emptyDetail={t('historyHint',lang)}/>
    <div className="history-summary"><button className="button secondary small" disabled={busy||offset===0} onClick={()=>setOffset(v=>Math.max(0,v-50))}>{t('previous',lang)}</button><span>{result.total?offset+1:0}–{Math.min(offset+result.items.length,result.total)} / {result.total}</span><button className="button secondary small" disabled={busy||offset+50>=result.total} onClick={()=>setOffset(v=>v+50)}>{t('next',lang)}</button></div>
  </section>
}
function AccountsPanel({lang,session}){
  const [users,setUsers]=useState([])
  const [audit,setAudit]=useState([])
  const [edit,setEdit]=useState(null)
  const [error,setError]=useState('')
  const [busy,setBusy]=useState(false)
  const roles=[['ADMIN','adminRole'],['OPERATOR','operatorRole'],['VIEWER','viewerRole']]
  const refresh=useCallback(async()=>{
    try{const [u,a]=await Promise.all([request('users'),request('audit?limit=100')]);setUsers(u);setAudit(a)}
    catch(e){setError(e.message)}
  },[])
  useEffect(()=>{refresh()},[refresh])
  const save=async e=>{
    e.preventDefault();setBusy(true);setError('')
    try{
      const body=edit.id?{role:edit.role,active:edit.active,password:edit.password||null}:{username:edit.username,role:edit.role,password:edit.password}
      await request(edit.id?'users/'+edit.id:'users',{method:edit.id?'PUT':'POST',csrf:session.csrf,body})
      setEdit(null);await refresh()
    }catch(e){setError(e.message)}finally{setBusy(false)}
  }
  return <>
    {error&&<div className="error-banner">{error}</div>}
    <section className="panel"><div className="panel-header"><div><h2>{t('accounts',lang)}</h2><p>{t('accountHelp',lang)}</p></div><button className="button primary" onClick={()=>setEdit({username:'',password:'',role:users.length?'VIEWER':'ADMIN',active:true})}><Plus size={16}/>{t('newAccount',lang)}</button></div>
    <div className="table-scroll"><table className="data-table"><thead><tr><th>{t('username',lang)}</th><th>{t('role',lang)}</th><th>{t('status',lang)}</th><th>{t('time',lang)}</th><th/></tr></thead><tbody>{users.map(u=><tr key={u.id}><td>{u.username}</td><td>{t(roles.find(([r])=>r===u.role)?.[1]||u.role,lang)}</td><td><Tag tone={u.active?'good':'muted'}>{t(u.active?'active':'inactive',lang)}</Tag></td><td>{dateDisplay(u.created_at,lang)}</td><td><button className="icon-button" onClick={()=>setEdit({...u,password:''})} title={t('edit',lang)}><Pencil size={16}/></button></td></tr>)}</tbody></table></div></section>
    <section className="panel upload-panel"><div className="panel-header"><h2>{t('auditTitle',lang)}</h2><button className="button secondary small" onClick={refresh}>{t('refresh',lang)}</button></div><div className="table-scroll"><table className="data-table"><thead><tr><th>{t('time',lang)}</th><th>{t('actor',lang)}</th><th>{t('action',lang)}</th><th>{t('target',lang)}</th><th>{t('outcome',lang)}</th></tr></thead><tbody>{audit.map(a=><tr key={a.id}><td>{dateDisplay(a.occurred_at,lang)}</td><td>{a.actor}</td><td>{a.action}</td><td>{a.target}</td><td>{a.status}</td></tr>)}</tbody></table></div></section>
    {edit&&<Dialog title={t(edit.id?'edit':'newAccount',lang)} onClose={()=>setEdit(null)}><form className="modal-form" onSubmit={save}>
    <label className="field"><span>{t('username',lang)}</span><input required disabled={!!edit.id} minLength={3} maxLength={64} pattern="[a-zA-Z0-9_.\-]+" value={edit.username} onChange={e=>setEdit({...edit,username:e.target.value})}/></label>
    <label className="field"><span>{t('accountPassword',lang)}</span><input type="password" autoComplete="new-password" required={!edit.id} minLength={12} maxLength={256} value={edit.password} onChange={e=>setEdit({...edit,password:e.target.value})}/>{edit.id&&<small>{t('keepPassword',lang)}</small>}</label>
    <label className="field"><span>{t('role',lang)}</span><select value={edit.role} onChange={e=>setEdit({...edit,role:e.target.value})}>{roles.map(([r,k])=><option key={r} value={r}>{t(k,lang)}</option>)}</select></label>
    {edit.id&&<label className="check-field"><input type="checkbox" checked={edit.active} onChange={e=>setEdit({...edit,active:e.target.checked})}/>{t('active',lang)}</label>}
    {error&&<p className="field-error">{error}</p>}
    <div className="modal-actions"><button type="button" className="button secondary" onClick={()=>setEdit(null)}>{t('cancel',lang)}</button><button className="button primary" disabled={busy}>{t('saveAccount',lang)}</button></div>
    </form></Dialog>}
  </>
}

const initialVehicle={plate:'',owner:'',zones:'BOTH',active:true,expires_on:''}
const initialCamera={name:'',zone:'B1',direction:'UNSPECIFIED',source:'',enabled:true,roi_left:0,roi_top:0,roi_width:100,roi_height:100}
export default function App(){
  const [lang,setLang]=useState(()=>localStorage.getItem('sander-lpr-lang')==='zh'?'zh':'en')
  const [page,setPage]=useState('overview')
  const [mobileNav,setMobileNav]=useState(false)
  const [session,setSession]=useState(null)
  const [password,setPassword]=useState('')
  const [username,setUsername]=useState('admin')
  const [loginError,setLoginError]=useState('')
  const [data,setData]=useState({overview:{},vehicles:[],cameras:[],events:[],accessPoints:[]})
  const [lastUpdate,setLastUpdate]=useState(null)
  const [error,setError]=useState('')
  const [modal,setModal]=useState(null)
  const [form,setForm]=useState(initialVehicle)
  const [camForm,setCamForm]=useState(initialCamera)
  const [search,setSearch]=useState('')
  const [busy,setBusy]=useState(false)
  const [tick,setTick]=useState(0)
  const [imageZone,setImageZone]=useState('B1')
  const [file,setFile]=useState(null)
  const [ocrResult,setOcrResult]=useState(null)
  const csrf=session?.csrf||''
  function switchLang(){const next=lang==='en'?'zh':'en';setLang(next);localStorage.setItem('sander-lpr-lang',next)}
  const load=useCallback(async()=>{
    if(!session)return
    try{
      const [overview,vehicles,cameras,events,accessPoints]=await Promise.all([
        request('overview'),request('vehicles'),request('cameras'),request('events?limit=200'),request('access-points')
      ])
      setData({overview,vehicles,cameras,events,accessPoints});setLastUpdate(new Date());setError('')
    }catch(e){setError(e.message);if(e.status===401||e.status===403)setSession(null)}
  },[session])
  useEffect(()=>{request('me').then(setSession).catch(e=>{setSession(null);setLoginError('')})},[])
  useEffect(()=>{if(!session)return;load();const timer=setInterval(load,10000);return()=>clearInterval(timer)},[load,session])
  useEffect(()=>{if(!session)return;const timer=setInterval(()=>setTick(v=>v+1),3500);return()=>clearInterval(timer)},[session])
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
    try{
      await request(modal?.id?'cameras/'+modal.id:'cameras',{
        method:modal?.id?'PUT':'POST',csrf,body:{...camForm,source:camForm.source||null}
      })
      setModal(null);setCamForm(initialCamera);await load()
    }catch(e){setError(e.message)}finally{setBusy(false)}
  }
  const editCamera=camera=>{
    // Stream URLs are deliberately never returned to browsers; blank keeps
    // the source unchanged when camera settings are edited.
    setCamForm({
      name:camera.name,zone:camera.zone,direction:camera.direction||'UNSPECIFIED',
      source:'',enabled:camera.enabled,
      roi_left:camera.roi_left??0,roi_top:camera.roi_top??0,
      roi_width:camera.roi_width??100,roi_height:camera.roi_height??100
    })
    setModal({type:'camera',id:camera.id})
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
    try{setSession(await request('login',{method:'POST',body:{username,password}}));setPassword('')}
    catch(e){setLoginError(e.message)}finally{setBusy(false)}
  }
  const logout=async()=>{try{await request('logout',{method:'POST',csrf})}catch{}setSession(null);setPage('overview')}
  const navigate=target=>{setPage(target);setMobileNav(false)}
  if(!session)return <div className="auth-screen"><div className="auth-card"><Brand lang={lang}/><div className="auth-hero"><ShieldCheck size={27}/></div><h1>{t('signIn',lang)}</h1><p>{t('app',lang)}</p><form onSubmit={login}><label>{t('username',lang)}<input required autoComplete="username" value={username} onChange={e=>setUsername(e.target.value)}/></label><label>{t('password',lang)}<input type="password" autoFocus required value={password} onChange={e=>setPassword(e.target.value)}/></label><button type="submit" disabled={busy} className="button primary full">{t('signInBtn',lang)} <ArrowRight size={17}/></button>{loginError&&<p className="field-error">{loginError}</p>}</form></div></div>
  const {overview,events,cameras,accessPoints}=data
  const canManage=session.role==='ADMIN'
  const canOperate=canManage||session.role==='OPERATOR'
  return <div className="app">
    {mobileNav&&<div className="nav-backdrop" onClick={()=>setMobileNav(false)}/>}
    <aside className={'sidebar '+(mobileNav?'sidebar-open':'')}>
      <div className="sidebar-brand"><Brand lang={lang}/></div>
      <div className="sidebar-site"><span className="site-icon"><Building2 size={19}/></span><div><strong>{t('site',lang)}</strong><small>{t('siteDesc',lang)}</small></div><ChevronDown size={15}/></div>
      <p className="nav-label">{t('workspace',lang)}</p>
      <nav aria-label={t('nav',lang)}>{navItems.filter(([key])=>key!=='accounts'||canManage).map(([key,Icon,label])=><button key={key} className={'nav-link '+(page===key?'active':'')} onClick={()=>navigate(key)}><Icon size={19} strokeWidth={page===key?2.3:1.8}/><span>{t(label,lang)}</span>{page===key&&<span className="nav-selected"/>}</button>)}</nav>
      <div className="sidebar-spacer"/>
      <div className="sidebar-safety"><div className="safety-head"><ShieldCheck size={17}/>{t('mode',lang)}</div><p>{t('gatesOff',lang)}</p><span className="safety-code"><span className="led orange"/> {t('noHardware',lang)}</span></div>
      <div className="sidebar-bottom"><span>FACILITY SYSTEMS <b> / 03</b></span><span>v0.7</span></div>
    </aside>
    <div className="main-shell">
      <header className="topbar"><div className="breadcrumbs"><button className="icon-button mobile-menu" onClick={()=>setMobileNav(v=>!v)}><Menu size={20}/></button><span className="breadcrumb-parent">{t('site',lang)}</span><ChevronRight size={15}/><strong>{t(page,lang)}</strong></div>
        <div className="header-actions"><Tag tone="muted">{session.username||'—'} · {t(session.role==='ADMIN'?'adminRole':session.role==='OPERATOR'?'operatorRole':'viewerRole',lang)}</Tag><span className="header-time"><Clock3 size={14}/>{lastUpdate?dateDisplay(lastUpdate.toISOString(),lang):'—'}</span><button className="head-button" title={t('refresh',lang)} onClick={load}><RefreshCw size={17}/></button><button className="lang-button" onClick={switchLang}><span>文/A</span>{lang==='en'?'繁體中文':'English'}</button>{!session.local_no_auth&&<button className="head-button" title={t('signOut',lang)} onClick={logout}><LogOut size={17}/></button>}</div>
      </header>
      <main className="content">
        {error&&<div className="error-banner"><CircleAlert size={17}/><span>{error}</span><button className="icon-button" onClick={()=>setError('')}><X size={16}/></button></div>}
        <div className="page-title"><div><div className="overline"><span className="overline-bar"/>{t('facility',lang)}<span className="overline-separator">/</span>{t(page,lang).toUpperCase()}</div><h1>{page==='overview'?t('command',lang):t(page,lang)}</h1><p>{t(page==='overview'?'subtitle':page==='cameras'?'cameraDesc':page==='vehicles'?'vehicleDesc':page==='activity'?'activityDesc':page==='accounts'?'accountHelp':'systemDesc',lang)}</p></div><div className="page-actions">{page==='vehicles'&&canOperate?<button className="button primary" onClick={()=>{setForm(initialVehicle);setModal({type:'vehicle'})}}><Plus size={17}/>{t('addVehicle',lang)}</button>:page==='cameras'&&canManage?<button className="button primary" onClick={()=>{setCamForm(initialCamera);setModal({type:'camera'})}}><Plus size={17}/>{t('addCamera',lang)}</button>:<span className="mode-pill"><span className="led orange"/> {t('mode',lang)}</span>}</div></div>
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
          <section className="panel recent-panel"><div className="panel-header"><div><h2>{t('recent',lang)}</h2><p>{t('recentHint',lang)}</p></div><button className="text-button" onClick={()=>navigate('activity')}>{t('viewAll',lang)} <ArrowRight size={15}/></button></div><EventTable events={events.slice(0,6)} lang={lang}/></section>
        </>}
        {page==='cameras'&&<>
          <div className="section-heading tight"><div><h2>{t('camerasConfigured',lang)}</h2><p>{cameras.length} {t('cameras',lang).toLowerCase()} · {liveCameras} {t('operational',lang).toLowerCase()}</p></div><Tag tone="warn" icon={Info}>{t('observe',lang)}</Tag></div>
          {cameras.length?<div className="camera-grid">{cameras.map(camera=><CameraCard key={camera.id} camera={camera} tick={tick} lang={lang} onDelete={delCamera} onEdit={editCamera} canManage={canManage}/>)}</div>:<section className="panel"><Empty icon={Camera} title={t('noCameras',lang)} description={t('noCamerasDesc',lang)} action={canManage?<button className="button primary" onClick={()=>{setCamForm(initialCamera);setModal({type:'camera'})}}><Plus size={17}/>{t('addCamera',lang)}</button>:null}/></section>}
          {canOperate&&<section className="panel upload-panel"><div className="panel-header"><div><h2>{t('testImage',lang)}</h2><p>{t('testImageDesc',lang)}</p></div><Tag tone={overview.ocr_status==='OK'?'good':'warn'} icon={Activity}>{t(overview.ocr_status==='OK'?'ocrReady':overview.ocr_status==='ERROR'?'ocrFailed':overview.ocr_installed?'ocrNotTested':'notInstalled',lang)} OCR</Tag></div>
            <form onSubmit={tryImage} className="upload-form"><label className="upload-drop"><UploadCloud size={27}/><strong>{file?file.name:t('chooseImage',lang)}</strong><small>JPEG / PNG / WebP · 6 MB max</small><input type="file" accept="image/jpeg,image/png,image/webp" onChange={e=>setFile(e.target.files[0]||null)}/></label><label className="field"><span>{t('chooseSite',lang)}</span><select value={imageZone} onChange={e=>setImageZone(e.target.value)}><option value="B1">{t('b1',lang)}</option><option value="FRONT">{t('front',lang)}</option></select></label><button disabled={!file||busy} type="submit" className="button primary"><ScanLine size={17}/>{t('runOCR',lang)}</button></form>
            {ocrResult&&<div className="ocr-result"><strong>{t('matches',lang)}</strong>{ocrResult.matches.length?<div className="match-list">{ocrResult.matches.map(m=><div key={m.id}><span className="plate-chip">{m.plate}</span><Tag tone={m.decision==='AUTHORIZED'?'good':'bad'}>{t(m.decision==='AUTHORIZED'?'authorized':'unauthorized',lang)}</Tag><span>{Math.round(m.confidence*100)}%</span></div>)}</div>:<p>{t('noMatch',lang)}</p>}</div>}
          </section>}
        </>}
        {page==='vehicles'&&<>
          <section className="panel table-panel"><div className="panel-header vehicle-toolbar"><div><h2>{t('vehicles',lang)}</h2><p>{data.vehicles.length} {t('vehicles',lang).toLowerCase()} · {authorized.length} {t('active',lang).toLowerCase()}</p></div><label className="search-field"><Search size={17}/><input aria-label={t('search',lang)} placeholder={t('search',lang)} value={search} onChange={e=>setSearch(e.target.value)}/></label></div>
            {filteredVehicles.length?<div className="table-scroll"><table className="data-table vehicles-table"><thead><tr><th>{t('plate',lang)}</th><th>{t('name',lang)}</th><th>{t('zones',lang)}</th><th>{t('expiration',lang)}</th><th>{t('status',lang)}</th><th/></tr></thead><tbody>{filteredVehicles.map(v=><tr key={v.id}><td><span className="plate-chip">{v.plate}</span></td><td>{v.owner||'—'}</td><td>{zoneLabel(v.zones,lang)}</td><td className="nowrap">{v.expires_on||'—'}</td><td><Tag tone={v.active?'good':'muted'}>{t(v.active?'active':'inactive',lang)}</Tag></td><td>{canOperate&&<div className="table-actions"><button className="icon-button" title={t('edit',lang)} onClick={()=>{setForm({...v,expires_on:v.expires_on||''});setModal({type:'vehicle',id:v.id})}}><Pencil size={16}/></button><button className="icon-button danger-hover" title={t('remove',lang)} onClick={()=>delVehicle(v)}><Trash2 size={16}/></button></div>}</td></tr>)}</tbody></table></div>:<Empty icon={CarFront} title={t('noVehicles',lang)} description={t('noVehiclesDesc',lang)} action={canOperate?<button className="button primary" onClick={()=>{setForm(initialVehicle);setModal({type:'vehicle'})}}><Plus size={17}/>{t('addVehicle',lang)}</button>:null}/>}</section>
        </>}
        {page==='activity'&&<HistoryPanel lang={lang} canExport={canOperate}/>}
        {page==='accounts'&&canManage&&<AccountsPanel lang={lang} session={session}/>} 
        {page==='system'&&<>
          <div className="system-grid"><section className="panel system-card"><span className="system-icon tone-blue"><Server size={22}/></span><h3>{t('systemReady',lang)}</h3><Tag tone="good" icon={CheckCircle2}>{t('operational',lang)}</Tag><p>{t('local',lang)} · FastAPI</p></section>
            <section className="panel system-card"><span className="system-icon tone-purple"><ScanLine size={22}/></span><h3>{t('ocrStatus',lang)}</h3><Tag tone={overview.ocr_status==='OK'?'good':'warn'} icon={overview.ocr_status==='OK'?CheckCircle2:CircleAlert}>{t(overview.ocr_status==='OK'?'ocrReady':overview.ocr_status==='ERROR'?'ocrFailed':overview.ocr_installed?'ocrNotTested':'notInstalled',lang)}</Tag><p>RapidOCR / ONNX Runtime</p></section>
            <section className="panel system-card"><span className="system-icon tone-orange"><LockKeyhole size={22}/></span><h3>{t('integration',lang)}</h3><Tag tone="warn">{t('disconnected',lang)}</Tag><p>{t('noHardware',lang)}</p></section></div>
          <section className="panel"><div className="panel-header"><div><h2>{t('camerasConfigured',lang)}</h2><p>{t('systemDesc',lang)}</p></div><button onClick={load} className="button secondary small"><RefreshCw size={15}/>{t('refresh',lang)}</button></div>
            <div className="table-scroll"><table className="data-table"><thead><tr><th>{t('cameraName',lang)}</th><th>{t('status',lang)}</th><th>{t('resolution',lang)}</th><th>{t('frameAge',lang)}</th><th>{t('reconnects',lang)}</th><th>{t('lastFrame',lang)}</th></tr></thead><tbody>{cameras.length?cameras.map(c=><tr key={c.id}><td>{c.name}</td><td><Tag tone={statusColors[c.status]||'muted'}>{c.status||'—'}</Tag></td><td>{c.frame_width?c.frame_width+'×'+c.frame_height:'—'}</td><td>{c.frame_age_seconds!=null?c.frame_age_seconds+'s':'—'}</td><td>{c.reconnect_count||0}</td><td>{dateDisplay(c.last_seen,lang)}</td></tr>):<tr><td colSpan="6"><Empty icon={Camera} title={t('noCameras',lang)} description={t('noCamerasDesc',lang)}/></td></tr>}</tbody></table></div>
          </section>
          <section className="panel"><div className="panel-header"><div><h2>{t('integration',lang)}</h2><p>{t('safeDesc',lang)}</p></div></div><div className="access-rows">{(accessPoints||[]).map(p=><div key={p.zone}><span className="access-zone">{p.zone}</span><div><strong>{p.name}</strong><small>{p.equipment?.replaceAll('_',' ')}</small></div><Tag tone="warn" icon={LockKeyhole}>{t('disconnected',lang)}</Tag></div>)}</div></section>
          <div className="system-warning"><Info size={19}/><div><strong>{t('safeDesign',lang)}</strong><p>{t('safeDesc',lang)}</p></div></div>
        </>}
      </main>
      <footer><span>© SANDER ELECTRONIC · FACILITY ENGINEERING</span><span>{t('noPrivate',lang)} · v0.7</span></footer>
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
    {modal?.type==='camera'&&<Dialog onClose={()=>setModal(null)} title={t(modal.id?'editCamera':'addCamera',lang)} desc={t('cameraDesc',lang)}>
      <form onSubmit={submitCamera} className="modal-form">
        <label className="field"><span>{t('cameraName',lang)} *</span><input required maxLength={100} placeholder="B1 Entrance Camera" value={camForm.name} onChange={e=>setCamForm({...camForm,name:e.target.value})}/></label>
        <label className="field"><span>{t('chooseSite',lang)}</span><select value={camForm.zone} onChange={e=>setCamForm({...camForm,zone:e.target.value})}><option value="B1">{t('b1',lang)}</option><option value="FRONT">{t('front',lang)}</option></select></label>
        <label className="field"><span>{t('cameraDirection',lang)}</span><select value={camForm.direction} onChange={e=>setCamForm({...camForm,direction:e.target.value})}><option value="UNSPECIFIED">{t('unassigned',lang)}</option><option value="ENTRY">{t('entry',lang)}</option><option value="EXIT">{t('exit',lang)}</option></select></label>
        <label className="field"><span>{t('cameraSource',lang)} {!modal.id&&'*'}</span><input required={!modal.id} maxLength={2048} placeholder="0 or rtsp://192.168.1.50/stream" value={camForm.source} onChange={e=>setCamForm({...camForm,source:e.target.value})}/><small>{modal.id?t('sourceKeep',lang):t('cameraHelp',lang)}</small></label>
        <fieldset className="roi-fieldset"><legend>{t('roiTitle',lang)}</legend>
          <p>{t('roiHelp',lang)}</p>
          <div className="roi-fields">{[['roi_left','roiLeft'],['roi_top','roiTop'],['roi_width','roiWidth'],['roi_height','roiHeight']].map(([k,label])=><label key={k} className="field">
            <span>{t(label,lang)}</span>
            <input type="number" min={k==='roi_width'||k==='roi_height'?10:0} max={k==='roi_width'||k==='roi_height'?100:90} required value={camForm[k]} onChange={e=>setCamForm({...camForm,[k]:Number(e.target.value)})}/>
          </label>)}</div>
        </fieldset>
        <label className="check-field"><input type="checkbox" checked={camForm.enabled} onChange={e=>setCamForm({...camForm,enabled:e.target.checked})}/>{t('enabled',lang)}</label>
        <div className="modal-actions"><button type="button" className="button secondary" onClick={()=>setModal(null)}>{t('cancel',lang)}</button><button disabled={busy} type="submit" className="button primary"><Check size={17}/>{t(modal.id?'save':'add',lang)}</button></div>
      </form></Dialog>}
  </div>
}
