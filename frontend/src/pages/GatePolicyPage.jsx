import React,{useEffect,useState} from 'react'
import {t} from '../i18n.js'
import {request} from '../api.js'
import {Tag} from '../components/Common.jsx'
import LaneSchedulePanel from './LaneSchedulePanel.jsx'

const zones=['B1','FRONT']
const states=['UNKNOWN','OPEN','CLOSED','MOVING','FAULT']
const initialScenario={at:'',direction:'ENTRY',position:'UNKNOWN',main_state:'UNKNOWN',barrier_state:'UNKNOWN',position_verified:false,safety_ready:false,conflicting_request:false,additional_credential_verified:false,intent:'PASSAGE'}
const initialGrant={main_access:false,closure_review:false,expires_on:''}

export default function GatePolicyPage({lang,session,vehicles}){
  const [data,setData]=useState(null)
  const [zone,setZone]=useState('B1')
  const [vehicle,setVehicle]=useState('')
  const [policy,setPolicy]=useState(null)
  const [exceptions,setExceptions]=useState('')
  const [grant,setGrant]=useState(initialGrant)
  const [scenario,setScenario]=useState(initialScenario)
  const [result,setResult]=useState(null)
  const [busy,setBusy]=useState(false)
  const [error,setError]=useState('')
  const [notice,setNotice]=useState('')
  const refresh=async()=>setData(await request('gate-policy'))
  useEffect(()=>{refresh().catch(e=>setError(e.message))},[])
  useEffect(()=>{
    if(!data)return
    setPolicy(data.policies[zone])
    setExceptions(Object.entries(data.policies[zone].exceptions).map(([d,m])=>d+'='+m).join('\n'))
    const g=data.grants.find(g=>String(g.vehicle_id)===vehicle&&g.zone===zone)
    setGrant(g?{main_access:!!g.main_access,closure_review:!!g.closure_review,expires_on:g.expires_on||''}:initialGrant)
    setResult(null)
  },[data,zone,vehicle])
  const run=async action=>{
    setBusy(true);setError('');setNotice('');setResult(null)
    try{await action()}catch(e){setError(e.message)}finally{setBusy(false)}
  }
  const savePolicy=e=>{e.preventDefault();run(async()=>{
    const parsed={}
    for(const line of exceptions.split('\n').map(x=>x.trim()).filter(Boolean)){
      const [date,mode,...extra]=line.split('=')
      if(extra.length||!/^\d{4}-\d{2}-\d{2}$/.test(date)||!['NORMAL','RESTRICTED'].includes(mode)||date in parsed)throw Error(t('exceptions',lang))
      parsed[date]=mode
    }
    await request('gate-policy/'+zone,{method:'PUT',csrf:session.csrf,body:{...policy,exceptions:parsed}})
    await refresh();setNotice(t('gateSaved',lang))
  })}
  const saveGrant=e=>{e.preventDefault();run(async()=>{
    await request('gate-policy/grants/'+vehicle+'/'+zone,{method:'PUT',csrf:session.csrf,body:{...grant,expires_on:grant.expires_on||null}})
    await refresh();setNotice(t('gateSaved',lang))
  })}
  const simulate=e=>{e.preventDefault();run(async()=>{
    setResult(await request('gate-policy/simulate',{method:'POST',csrf:session.csrf,body:{vehicle_id:Number(vehicle),zone,scenario:{...scenario,at:scenario.at+(scenario.at.length===16?':00':'')+'+08:00'}}}))
  })}
  const select=(label,value,values,change)=><label className="field"><span>{t(label,lang)}</span><select value={value} onChange={e=>change(e.target.value)}>{values.map(v=><option value={v} key={v}>{t(v,lang)}</option>)}</select></label>
  const check=(label,value,change)=><label className="check-field"><input type="checkbox" checked={value} onChange={e=>change(e.target.checked)}/>{t(label,lang)}</label>
  const field=(key,value)=>{setScenario(s=>({...s,[key]:value}));setResult(null)}
  const policyField=(key,value)=>{setPolicy(p=>({...p,[key]:value}));setResult(null)}
  const grantField=(key,value)=>{setGrant(g=>({...g,[key]:value,...(key==='main_access'&&!value?{closure_review:false}:{})}));setResult(null)}
  return <>
    <LaneSchedulePanel lang={lang} session={session}/>
    <div className="system-warning"><strong>{t('gatePolicyHint',lang)}</strong></div>
    {error&&<div className="error-banner" role="alert">{error}</div>}
    {notice&&<p role="status">{notice}</p>}
    <section className="panel"><div className="panel-header"><h2>{t('chooseSite',lang)}</h2><Tag tone="warn">{t('simulationOnly',lang)}</Tag></div>
      <div className="history-filters"><label className="field"><span>{t('area',lang)}</span><select disabled={busy} value={zone} onChange={e=>setZone(e.target.value)}>{zones.map(z=><option key={z} value={z}>{t(z==='B1'?'b1':'front',lang)}</option>)}</select></label></div>
    </section>
    {policy&&<section className="panel"><div className="panel-header"><h2>{t('gateLayout',lang)}</h2></div>
      <form className="modal-form history-filters" onSubmit={savePolicy}>
        {select('gateLayout',policy.layout,['UNCONFIGURED','MAIN_OUTSIDE','MAIN_INSIDE','BARRIER_ONLY'],v=>policyField('layout',v))}
        {['opening','closing'].map(key=><label className="field" key={key}><span>{t(key,lang)}</span><input required type="time" value={policy[key]} onChange={e=>policyField(key,e.target.value)}/></label>)}
        <fieldset className="roi-fieldset"><legend>{t('weekdays',lang)}</legend>{Array.from({length:7},(_,d)=><label key={d} className="check-field"><input type="checkbox" checked={policy.weekdays.includes(d)} onChange={e=>policyField('weekdays',e.target.checked?[...policy.weekdays,d]:policy.weekdays.filter(x=>x!==d))}/>{d+1}</label>)}</fieldset>
        <label className="field"><span>{t('exceptions',lang)}</span><textarea rows={3} value={exceptions} onChange={e=>{setExceptions(e.target.value);setResult(null)}}/></label>
        {check('additionalCredential',policy.additional_credential,v=>policyField('additional_credential',v))}
        {select('afterPassage',policy.after_passage,['REVIEW_CLOSURE','KEEP_OPEN'],v=>policyField('after_passage',v))}
        <button className="button primary" disabled={busy}>{t('savePolicy',lang)}</button>
      </form>
    </section>}
    {data&&<section className="panel"><div className="panel-header"><h2>{t('grantPrivilege',lang)}</h2></div>
      <div className="history-filters"><label className="field"><span>{t('plate',lang)}</span><select disabled={busy} value={vehicle} onChange={e=>setVehicle(e.target.value)}><option value="">—</option>{vehicles.map(v=><option key={v.id} value={v.id}>{v.plate} · {v.owner||'—'}</option>)}</select></label></div>
      {vehicle&&<form className="modal-form history-filters" onSubmit={saveGrant}>
        {check('mainAccess',grant.main_access,v=>grantField('main_access',v))}
        {check('closureReview',grant.closure_review,v=>grantField('closure_review',v))}
        <label className="field"><span>{t('expiration',lang)}</span><input required={grant.main_access} type="date" value={grant.expires_on} onChange={e=>grantField('expires_on',e.target.value)}/></label>
        <button className="button primary" disabled={busy}>{t('saveGrant',lang)}</button>
      </form>}
    </section>}
    {vehicle&&<section className="panel"><div className="panel-header"><h2>{t('simulateGate',lang)}</h2><p>{t('gateSimulationSavedOnly',lang)}</p></div>
      <form className="modal-form history-filters" onSubmit={simulate}>
        <label className="field"><span>{t('scenarioTime',lang)}</span><input required type="datetime-local" value={scenario.at} onChange={e=>field('at',e.target.value)}/></label>
        <label className="field"><span>{t('direction',lang)}</span><select value={scenario.direction} onChange={e=>field('direction',e.target.value)}><option value="ENTRY">{t('entry',lang)}</option><option value="EXIT">{t('exit',lang)}</option></select></label>
        {select('position',scenario.position,['UNKNOWN','OUTSIDE','INSIDE','BETWEEN'],v=>field('position',v))}
        {select('mainState',scenario.main_state,states,v=>field('main_state',v))}
        {select('barrierState',scenario.barrier_state,states,v=>field('barrier_state',v))}
        {select('intent',scenario.intent,['PASSAGE','CLOSURE_REVIEW'],v=>field('intent',v))}
        {check('positionVerified',scenario.position_verified,v=>field('position_verified',v))}
        {check('safetyReady',scenario.safety_ready,v=>field('safety_ready',v))}
        {check('conflictingRequest',scenario.conflicting_request,v=>field('conflicting_request',v))}
        {check('credentialVerified',scenario.additional_credential_verified,v=>field('additional_credential_verified',v))}
        <button className="button primary" disabled={busy}>{t('simulateGate',lang)}</button>
      </form>
      {result&&<div className="history-summary" role="status"><div><Tag tone={result.decision==='ELIGIBLE'?'good':'warn'}>{t(result.decision,lang)}</Tag><p>{t(result.mode,lang)} · {t(result.reason,lang)}</p><p>{t('conceptualOrder',lang)}: {result.conceptual_order.map(x=>t(x,lang)).join(' → ')||'—'}</p><p>{t('afterPassage',lang)}: {t(result.closure_policy,lang)}</p><strong>{t('simulationOnly',lang)}</strong></div></div>}
    </section>}
  </>
}
