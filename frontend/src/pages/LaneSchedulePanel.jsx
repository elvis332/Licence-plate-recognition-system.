import React,{useEffect,useState} from 'react'
import {t} from '../i18n.js'
import {request} from '../api.js'
export default function LaneSchedulePanel({lang,session}){
  const [lanes,setLanes]=useState([])
  const [err,setErr]=useState('')
  const [notice,setNotice]=useState('')
  const [busy,setBusy]=useState(false)
  const refresh=async()=>{const x=await request('lane-policy');setLanes(x.lanes)}
  useEffect(()=>{let active=true;request('lane-policy').then(x=>{if(active)setLanes(x.lanes)}).catch(e=>{if(active)setErr(e.message)});return()=>{active=false}},[])
  const change=(id,key,value)=>setLanes(old=>old.map(l=>l.id===id?{...l,schedule:{...l.schedule,[key]:value}}:l))
  const save=async(e,l)=>{
    e.preventDefault();setBusy(true);setErr('');setNotice('')
    try{await request('lane-policy/'+l.id,{method:'PUT',csrf:session.csrf,body:l.schedule});await refresh();setNotice(t('laneSaved',lang))}
    catch(e){setErr(e.message)}finally{setBusy(false)}
  }
  return <section className="panel"><div className="panel-header"><div><h2>{t('laneSchedules',lang)}</h2><p>{t('laneScheduleHint',lang)}</p></div></div>
    {err&&<p role="alert">{err}</p>}{notice&&<p role="status">{notice}</p>}
    {lanes.map(l=><div key={l.id}><div className="panel-header"><strong>{t(l.id+'Lane',lang)}</strong><span>{t(l.mode,lang)}</span></div>
      {l.schedule&&<form className="history-filters" onSubmit={e=>save(e,l)}>
        <label className="check-field"><input type="checkbox" checked={l.schedule.enabled} onChange={e=>change(l.id,'enabled',e.target.checked)}/>{t('enableSchedule',lang)}</label>
        {['opening','closing'].map(k=><label key={k} className="field"><span>{t(k,lang)}</span><input required type="time" value={l.schedule[k].slice(0,5)} onChange={e=>change(l.id,k,e.target.value+':00')}/></label>)}
        <fieldset className="roi-fieldset"><legend>{t('weekdays',lang)}</legend>{Array.from({length:7},(_,d)=><label key={d} className="check-field"><input type="checkbox" checked={l.schedule.weekdays.includes(d)} onChange={e=>change(l.id,'weekdays',e.target.checked?[...l.schedule.weekdays,d]:l.schedule.weekdays.filter(x=>x!==d))}/>{d+1}</label>)}</fieldset>
        <button className="button primary" disabled={busy}>{t('saveLaneSchedule',lang)}</button>
      </form>}
    </div>)}
  </section>
}
