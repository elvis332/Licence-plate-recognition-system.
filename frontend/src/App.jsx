import React,{useCallback,useEffect,useMemo,useState} from 'react'
import { Activity, ArrowRight, Building2, Camera, Check, CheckCircle2, ChevronDown, ChevronRight, CircleAlert, Clock3, History, Info, LayoutDashboard, LockKeyhole, LogOut, Menu, MonitorDot, Plus, RefreshCw, Search, Server, Settings2, ShieldCheck, ShieldX, Trash2, UploadCloud, X, CarFront, Pencil, KeyRound, ScanLine } from 'lucide-react'
import {t,dateDisplay,zoneLabel,dirLabel,statusColors} from './i18n.js'
import {request} from './api.js'
import {Brand,Tag,Empty,Stat,Dialog} from './components/Common.jsx'
import EventTable from './components/EventTable.jsx'
import CameraCard from './components/CameraCard.jsx'
import HistoryPanel from './pages/HistoryPage.jsx'
import AccountsPanel from './pages/AccountsPage.jsx'
const navItems = [
  ['overview',LayoutDashboard,'overview'],
  ['cameras',Camera,'cameras'],
  ['vehicles',CarFront,'vehicles'],
  ['activity',History,'activity'],
  ['system',Settings2,'system'],
  ['accounts',KeyRound,'accounts'],
]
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
      <div className="sidebar-bottom"><span>FACILITY SYSTEMS <b> / 03</b></span><span>v0.8</span></div>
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
      <footer><span>© SANDER ELECTRONIC · FACILITY ENGINEERING</span><span>{t('noPrivate',lang)} · v0.8</span></footer>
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
