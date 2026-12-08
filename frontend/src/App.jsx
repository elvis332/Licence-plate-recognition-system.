import React,{useCallback,useEffect,useMemo,useRef,useState} from 'react'
import { ArrowRight, Building2, Camera, Check, ChevronDown, ChevronRight, CircleAlert, Clock3, History, LayoutDashboard, LogOut, Menu, Plus, RefreshCw, Settings2, ShieldCheck, X, CarFront, KeyRound } from 'lucide-react'
import { t, dateDisplay } from './i18n.js'
import { request } from './api.js'
import { Brand, Tag, Dialog } from './components/Common.jsx'
import HistoryPanel from './pages/HistoryPage.jsx'
import AccountsPanel from './pages/AccountsPage.jsx'
import OverviewPage from './pages/OverviewPage.jsx'
import CamerasPage from './pages/CamerasPage.jsx'
import VehiclesPage from './pages/VehiclesPage.jsx'
import SystemPage from './pages/SystemPage.jsx'
import GatePolicyPage from './pages/GatePolicyPage.jsx'
import VisitorsPage from './pages/VisitorsPage.jsx'
import SQLAdminPanel from './pages/SQLAdminPanel.jsx'
import LaneSchedulePanel from './pages/LaneSchedulePanel.jsx'
const navItems = [
  ['overview',LayoutDashboard,'overview'],
  ['cameras',Camera,'cameras'],
  ['vehicles',CarFront,'vehicles'],
  ['visitors',KeyRound,'visitors'],
  ['activity',History,'activity'],
  ['system',Settings2,'system'],
  ['accounts',KeyRound,'accounts'],
  ['gatePolicy',ShieldCheck,'gatePolicy'],
]
const emptyData=()=>({overview:{},vehicles:[],cameras:[],events:[],accessPoints:[]})
const initialVehicle={plate:'',owner:'',zones:'BOTH',active:true,expires_on:'',owner_kind:'UNSPECIFIED',vehicle_kind:'UNSPECIFIED',restricted_access:false}
const initialCamera={name:'',zone:'B1',direction:'UNSPECIFIED',source:'',enabled:true,roi_left:0,roi_top:0,roi_width:100,roi_height:100}
export default function App(){
  const [lang,setLang]=useState(()=>localStorage.getItem('sander-lpr-lang')==='zh'?'zh':'en')
  const [page,setPage]=useState('overview')
  const [mobileNav,setMobileNav]=useState(false)
  const [session,setSession]=useState(null)
  const [publicConfig,setPublicConfig]=useState(null)
  const sqlMode=publicConfig?.backend==='SQL_SERVER'
  const [checkingSession,setCheckingSession]=useState(true)
  const [connectionFailed,setConnectionFailed]=useState(false)
  const [password,setPassword]=useState('')
  const [username,setUsername]=useState('admin')
  const [loginError,setLoginError]=useState('')
  const [data,setData]=useState(emptyData)
  const [lastUpdate,setLastUpdate]=useState(null)
  const [error,setError]=useState('')
  const [modal,setModal]=useState(null)
  const [form,setForm]=useState(initialVehicle)
  const [camForm,setCamForm]=useState(initialCamera)
  const [search,setSearch]=useState('')
  const [busy,setBusy]=useState(false)
  const [tick]=useState(0)
  const [eventFeedError,setEventFeedError]=useState(false)
  const [pendingVisitors,setPendingVisitors]=useState(null)
  const [imageZone,setImageZone]=useState('B1')
  const [file,setFile]=useState(null)
  const [ocrResult,setOcrResult]=useState(null)
  const csrf=session?.csrf||''
  const refreshRef=useRef(null)
  const currentSession=useRef(session)
  currentSession.current=session
  const invalidateRefresh=useCallback(()=>{refreshRef.current?.abort();refreshRef.current=null},[])
  useEffect(()=>{document.documentElement.lang=lang==='zh'?'zh-Hant':'en'},[lang])
  function switchLang(){const next=lang==='en'?'zh':'en';setLang(next);localStorage.setItem('sander-lpr-lang',next)}
  const load=useCallback(async()=>{
    if(!session||currentSession.current!==session)return
    // Latest refresh wins; a slow poll cannot overwrite a newer mutation or session.
    invalidateRefresh()
    const controller=new AbortController()
    refreshRef.current=controller
    const opts={signal:controller.signal}
    try{
      const [overview,vehicles,cameras,accessPoints]=await Promise.all([
        request('overview',opts),request('vehicles',opts),request('cameras',opts),request('access-points',opts)
      ])
      if(controller.signal.aborted||currentSession.current!==session)return
      setData(prev=>({...prev,overview,vehicles,cameras,accessPoints}));setLastUpdate(new Date());setError('');setConnectionFailed(false)
    }catch(e){
      if(controller.signal.aborted||currentSession.current!==session)return
      setError(e.message);setConnectionFailed(true)
      if(e.status===401||e.status===403){setSession(null);setPage('overview');setData(emptyData());setLastUpdate(null);setModal(null);setOcrResult(null);setFile(null);setForm(initialVehicle);setCamForm(initialCamera)}
    }finally{
      if(refreshRef.current===controller)refreshRef.current=null
    }
  },[session,invalidateRefresh])
  const checkSession=useCallback(async()=>{
    setCheckingSession(true);setLoginError('')
    let cfg=null
    try{
      cfg=await request('public-config');setPublicConfig(cfg)
      setSession(await request('me'));setConnectionFailed(false)
    }catch(e){
      setSession(null);setConnectionFailed(!cfg||e.status!==401&&e.status!==403)
      if(!cfg||e.status!==401&&e.status!==403||cfg.identity==='EMS')setLoginError(e.message)
    }finally{setCheckingSession(false)}
  },[])
  useEffect(()=>{checkSession()},[checkSession])
  useEffect(()=>{if(!session)return;load();const timer=setInterval(()=>{if(!refreshRef.current)load()},10000);return()=>{clearInterval(timer);invalidateRefresh()}},[load,session,invalidateRefresh])
  useEffect(()=>{
    if(!session){setData(prev=>({...prev,events:[]}));setEventFeedError(false);return}
    if(page!=='overview')return
    let active=true, timer, controller
    async function refresh(){
      controller=new AbortController()
      try{
        const events=await request('events/live?limit=200',{signal:controller.signal,timeoutMs:2000})
        if(active&&currentSession.current===session){setData(prev=>({...prev,events}));setEventFeedError(false)}
      }catch(e){if(active&&currentSession.current===session){setEventFeedError(true);if(e.status===401||e.status===403){setSession(null);setData(emptyData());setPage('overview')}}}
      finally{if(active)timer=setTimeout(refresh,250)}
    }
    refresh()
    return()=>{active=false;clearTimeout(timer);controller?.abort()}
  },[session,page])

  useEffect(()=>{
    if(!session||!['ADMIN','OPERATOR'].includes(session.role)){setPendingVisitors(null);return}
    let active=true,timer,controller
    async function refresh(){
      controller=new AbortController()
      try{const r=await request('visitors/pending-count',{signal:controller.signal,timeoutMs:4000});if(active)setPendingVisitors(r.pending)}
      catch{if(active)setPendingVisitors(null)}
      finally{if(active)timer=setTimeout(refresh,3000)}
    }
    refresh()
    return()=>{active=false;clearTimeout(timer);controller?.abort()}
  },[session])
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
      const {source,...rest}=camForm
      await request(modal?.id?'cameras/'+modal.id:'cameras',{
        method:modal?.id?'PUT':'POST',csrf,body:sqlMode?{...rest,source_secret_ref:source||null}:{...rest,source:source||null}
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
    if(!window.confirm(t('confirmDeactivateVehicle',lang)))return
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
  const logout=async()=>{currentSession.current=null;invalidateRefresh();setSession(null);setPage('overview');setData(emptyData());setLastUpdate(null);setModal(null);setOcrResult(null);setFile(null);setForm(initialVehicle);setCamForm(initialCamera);try{await request('logout',{method:'POST',csrf})}catch{setLoginError(t('logoutUnconfirmed',lang))}}
  const navigate=target=>{setPage(target);setMobileNav(false)}
  const newVehicle=()=>sqlMode?{...initialVehicle,owner_kind:'EMPLOYEE',vehicle_kind:'CAR'}:initialVehicle
  const newCamera=()=>sqlMode?{...initialCamera,zone:'FRONT',enabled:false}:initialCamera
  if(checkingSession||(!session&&connectionFailed))return <div className="auth-screen"><div className="auth-card"><Brand lang={lang}/><h1>{t(checkingSession?'checking':'dataUnavailable',lang)}</h1>{loginError&&<p className="field-error">{loginError}</p>}{!checkingSession&&<button className="button primary full" onClick={checkSession}>{t('tryAgain',lang)}</button>}</div></div>
  if(!session&&sqlMode)return <div className="auth-screen"><div className="auth-card"><Brand lang={lang}/><h1>{t('emsSignIn',lang)}</h1><p>{t('emsSignInHint',lang)}</p>{loginError&&<p className="field-error">{loginError}</p>}<a className="button primary full" href={publicConfig.login_path}>{t('openEMS',lang)}</a><button className="button secondary full" onClick={checkSession}>{t('tryAgain',lang)}</button><button className="lang-button" onClick={switchLang}>{lang==='en'?'繁體中文':'English'}</button></div></div>
  if(!session)return <div className="auth-screen"><div className="auth-card"><Brand lang={lang}/><div className="auth-hero"><ShieldCheck size={27}/></div><h1>{t('signIn',lang)}</h1><p>{t('app',lang)}</p><form onSubmit={login}><label>{t('username',lang)}<input required autoComplete="username" value={username} onChange={e=>setUsername(e.target.value)}/></label><label>{t('password',lang)}<input type="password" autoFocus required value={password} onChange={e=>setPassword(e.target.value)}/></label><button type="submit" disabled={busy} className="button primary full">{t('signInBtn',lang)} <ArrowRight size={17}/></button>{loginError&&<p className="field-error">{loginError}</p>}</form></div></div>
  const {overview,events,cameras,accessPoints}=data
  const canManage=session.role==='ADMIN'
  const canOperate=canManage||session.role==='OPERATOR'
  return <div className="app">
    <a href="#main-content" className="skip-link">{t('skipContent',lang)}</a>
    {mobileNav&&<div className="nav-backdrop" onClick={()=>setMobileNav(false)}/>}
    <aside className={'sidebar '+(mobileNav?'sidebar-open':'')}>
      <div className="sidebar-brand"><Brand lang={lang}/></div>
      <div className="sidebar-site"><span className="site-icon"><Building2 size={19}/></span><div><strong>{t('site',lang)}</strong><small>{t('siteDesc',lang)}</small></div><ChevronDown size={15}/></div>
      <p className="nav-label">{t('workspace',lang)}</p>
      <nav aria-label={t('nav',lang)}>{navItems.filter(([key])=>(!['accounts','gatePolicy'].includes(key)||canManage)&&(key!=='visitors'||canOperate)).map(([key,Icon,label])=><button key={key} aria-current={page===key?'page':undefined} className={'nav-link '+(page===key?'active':'')} onClick={()=>navigate(key)}><Icon size={19} strokeWidth={page===key?2.3:1.8}/><span>{t(label,lang)}</span>{key==='visitors'&&pendingVisitors>0&&<Tag tone="warn">{pendingVisitors}</Tag>}{page===key&&<span className="nav-selected"/>}</button>)}</nav>
      <div className="sidebar-spacer"/>
      <div className="sidebar-safety"><div className="safety-head"><ShieldCheck size={17}/>{t('mode',lang)}</div><p>{t('gatesOff',lang)}</p><span className="safety-code"><span className="led orange"/> {t('noHardware',lang)}</span></div>
      <div className="sidebar-bottom"><span>FACILITY SYSTEMS <b> / 03</b></span><span>v4.0 pilot</span></div>
    </aside>
    <div className="main-shell">
      <header className="topbar"><div className="breadcrumbs"><button className="icon-button mobile-menu" aria-label={t('nav',lang)} aria-expanded={mobileNav} onClick={()=>setMobileNav(v=>!v)}><Menu size={20}/></button><span className="breadcrumb-parent">{t('site',lang)}</span><ChevronRight size={15}/><strong>{t(page,lang)}</strong></div>
        <div className="header-actions"><Tag tone="muted">{session.username||'—'} · {t(session.role==='ADMIN'?'adminRole':session.role==='OPERATOR'?'operatorRole':'viewerRole',lang)}</Tag><span className="header-time"><Clock3 size={14}/>{lastUpdate?dateDisplay(lastUpdate.toISOString(),lang):'—'}</span><button className="head-button" title={t('refresh',lang)} onClick={load}><RefreshCw size={17}/></button><button className="lang-button" onClick={switchLang}><span>文/A</span>{lang==='en'?'繁體中文':'English'}</button>{sqlMode?<a className="head-button" href={publicConfig.login_path}>{t('openEMS',lang)}</a>:!session.local_no_auth&&<button className="head-button" title={t('signOut',lang)} onClick={logout}><LogOut size={17}/></button>}</div>
      </header>
      <main className="content" id="main-content" tabIndex={-1}>
        {error&&<div className="error-banner" role="alert"><CircleAlert size={17}/><span>{error}</span><button className="icon-button" aria-label={t('dismissError',lang)} onClick={()=>setError('')}><X size={16}/></button></div>}
        <div className="page-title"><div><div className="overline"><span className="overline-bar"/>{t('facility',lang)}<span className="overline-separator">/</span>{t(page,lang).toUpperCase()}</div><h1>{page==='overview'?t('command',lang):t(page,lang)}</h1><p>{t(page==='overview'?'subtitle':page==='cameras'?'cameraDesc':page==='vehicles'?'vehicleDesc':page==='activity'?'activityDesc':page==='visitors'?'visitorsHint':page==='accounts'?(sqlMode?'emsAccountsHint':'accountHelp'):page==='gatePolicy'?'gatePolicyHint':'systemDesc',lang)}</p></div><div className="page-actions">{page==='vehicles'&&canOperate?<button className="button primary" onClick={()=>{setForm(newVehicle());setModal({type:'vehicle'})}}><Plus size={17}/>{t('addVehicle',lang)}</button>:page==='cameras'&&canManage?<button className="button primary" onClick={()=>{setCamForm(newCamera());setModal({type:'camera'})}}><Plus size={17}/>{t('addCamera',lang)}</button>:<span className="mode-pill"><span className="led orange"/> {t('mode',lang)}</span>}</div></div>
        {page==='overview'&&<OverviewPage sqlMode={sqlMode} lang={lang} overview={overview} cameras={cameras} liveCameras={liveCameras} events={events} navigate={navigate} eventFeedError={eventFeedError}/>}
        {page==='cameras'&&<CamerasPage lang={lang} cameras={cameras} liveCameras={liveCameras} tick={tick} delCamera={delCamera} editCamera={editCamera} canManage={canManage} canOperate={canOperate&&!sqlMode} addCamera={()=>{setCamForm(newCamera());setModal({type:'camera'})}} overview={overview} tryImage={tryImage} file={file} setFile={setFile} imageZone={imageZone} setImageZone={setImageZone} busy={busy} ocrResult={ocrResult}/>}
        {page==='vehicles'&&<VehiclesPage lang={lang} vehicles={data.vehicles} authorized={authorized} filteredVehicles={filteredVehicles} search={search} setSearch={setSearch} canOperate={canOperate} editVehicle={v=>{setForm({...v,expires_on:v.expires_on||''});setModal({type:'vehicle',id:v.id})}} delVehicle={delVehicle} addVehicle={()=>{setForm(newVehicle());setModal({type:'vehicle'})}}/>}
        {page==='visitors'&&canOperate&&<VisitorsPage lang={lang} session={session}/>}
        {page==='activity'&&<HistoryPanel lang={lang} canExport={canOperate||sqlMode} sqlMode={sqlMode}/>}
        {page==='accounts'&&canManage&&(sqlMode?<SQLAdminPanel lang={lang} session={session} config={publicConfig}/>:<AccountsPanel lang={lang} session={session}/>)}
        {page==='gatePolicy'&&canManage&&(sqlMode?<LaneSchedulePanel lang={lang} session={session}/>:<GatePolicyPage lang={lang} session={session} vehicles={data.vehicles}/>)} 
        {page==='system'&&<SystemPage sqlMode={sqlMode} session={session} lang={lang} overview={overview} cameras={cameras} accessPoints={accessPoints} load={load} lastUpdate={lastUpdate} connectionFailed={connectionFailed}/>}
      </main>
      <footer><span>© SANDER ELECTRONIC · FACILITY ENGINEERING</span><span>{t('noPrivate',lang)} · v4.0 pilot</span></footer>
    </div>
    {modal?.type==='vehicle'&&<Dialog lang={lang} onClose={()=>setModal(null)} title={t(modal.id?'edit':'addVehicle',lang)} desc={t('vehicleDesc',lang)}>
      <form className="modal-form" onSubmit={submitVehicle}>
        <label className="field"><span>{t('plate',lang)} *</span><input required maxLength={16} value={form.plate} onChange={e=>setForm({...form,plate:e.target.value})} placeholder="ABC-1234"/></label>
        <label className="field"><span>{t('name',lang)}</span><input required={sqlMode} maxLength={120} value={form.owner} onChange={e=>setForm({...form,owner:e.target.value})}/></label>
        <label className="field"><span>{t('zones',lang)}</span><select value={form.zones} onChange={e=>setForm({...form,zones:e.target.value})}><option value="BOTH">{t('both',lang)}</option><option value="B1">{t('b1only',lang)}</option><option value="FRONT">{t('frontonly',lang)}</option></select></label>
        <label className="field"><span>{t('ownerKind',lang)}</span><select value={form.owner_kind} onChange={e=>setForm({...form,owner_kind:e.target.value})}>{(sqlMode?['EMPLOYEE','CUSTOMER']:['UNSPECIFIED','EMPLOYEE','CUSTOMER']).map(x=><option key={x} value={x}>{t(x,lang)}</option>)}</select></label>
        <label className="field"><span>{t('vehicleKind',lang)}</span><select value={form.vehicle_kind} onChange={e=>setForm({...form,vehicle_kind:e.target.value})}>{(sqlMode?['CAR','MOTORCYCLE']:['UNSPECIFIED','CAR','MOTORCYCLE']).map(x=><option key={x} value={x}>{t(x,lang)}</option>)}</select></label>
        <label className="check-field"><input type="checkbox" checked={form.restricted_access} onChange={e=>setForm({...form,restricted_access:e.target.checked})}/>{t('restrictedAccess',lang)}</label>
        <label className="field"><span>{t('expiration',lang)} ({t('optional',lang)})</span><input type="date" value={form.expires_on} onChange={e=>setForm({...form,expires_on:e.target.value})}/></label>
        <label className="check-field"><input type="checkbox" checked={form.active} onChange={e=>setForm({...form,active:e.target.checked})}/>{t('deactivate',lang)}</label>
        <div className="modal-actions"><button type="button" className="button secondary" onClick={()=>setModal(null)}>{t('cancel',lang)}</button><button type="submit" disabled={busy} className="button primary"><Check size={17}/>{t('save',lang)}</button></div>
      </form></Dialog>}
    {modal?.type==='camera'&&<Dialog lang={lang} onClose={()=>setModal(null)} title={t(modal.id?'editCamera':'addCamera',lang)} desc={t('cameraDesc',lang)}>
      <form onSubmit={submitCamera} className="modal-form">
        <label className="field"><span>{t('cameraName',lang)} *</span><input required maxLength={100} placeholder="B1 Entrance Camera" value={camForm.name} onChange={e=>setCamForm({...camForm,name:e.target.value})}/></label>
        <label className="field"><span>{t('chooseSite',lang)}</span><select value={camForm.zone} onChange={e=>setCamForm({...camForm,zone:e.target.value})}>{sqlMode?<><option value="B1_CAR">{t('B1_CARLane',lang)}</option><option value="B1_MOTO">{t('B1_MOTOLane',lang)}</option></>:<option value="B1">{t('b1',lang)}</option>}<option value="FRONT">{t('front',lang)}</option></select></label>
        <label className="field"><span>{t('cameraDirection',lang)}</span><select value={camForm.direction} onChange={e=>setCamForm({...camForm,direction:e.target.value})}><option value="UNSPECIFIED">{t('unassigned',lang)}</option><option value="ENTRY">{t('entry',lang)}</option><option value="EXIT">{t('exit',lang)}</option></select></label>
        <label className="field"><span>{t(sqlMode?'secretRef':'cameraSource',lang)} {!modal.id&&'*'}</span><input required={!modal.id} maxLength={2048} placeholder={sqlMode?"front-camera":"0 or rtsp://192.168.1.50/stream"} value={camForm.source} onChange={e=>setCamForm({...camForm,source:e.target.value})}/><small>{sqlMode?t(modal.id?'secretKeep':'secretHint',lang):modal.id?t('sourceKeep',lang):t('cameraHelp',lang)}</small></label>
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
