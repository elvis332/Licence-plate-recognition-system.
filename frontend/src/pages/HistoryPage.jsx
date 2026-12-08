import React,{useState,useEffect,useMemo} from 'react'
import { FileText, RefreshCw, Search } from 'lucide-react'
import {t} from '../i18n.js'
import {request} from '../api.js'
import EventTable from '../components/EventTable.jsx'
const emptyFilters={plate:'',zone:'',direction:'',decision:'',source_kind:'',start:'',end:''}
export default function HistoryPanel({lang,canExport,sqlMode}){
  const [draft,setDraft]=useState(emptyFilters)
  const [filters,setFilters]=useState(emptyFilters)
  const [offset,setOffset]=useState(0)
  const [result,setResult]=useState({items:[],total:0,limit:50})
  const [error,setError]=useState('')
  const [busy,setBusy]=useState(false)
  const [reload,setReload]=useState(0)
  const params=useMemo(()=>new URLSearchParams(Object.entries(filters).filter(([,v])=>v)),[filters])
  useEffect(()=>{
    let current=true, timer, controller
    setBusy(true);setError('')
    async function refresh(){
      controller=new AbortController()
      try{
        const r=await request('history/live?'+new URLSearchParams([...params,['limit','50'],['offset',String(offset)]]),{signal:controller.signal,timeoutMs:2500})
        if(current){setResult(r);setError('')}
      }catch(e){if(current){setError(e.message);setResult({items:[],total:0,limit:50})}}
      finally{if(current){setBusy(false);if(offset===0)timer=setTimeout(refresh,500)}}
    }
    refresh()
    return()=>{current=false;clearTimeout(timer);controller?.abort()}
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
      {options('zone',sqlMode?[['B1','b1'],['FRONT','front'],['B1_CAR','B1_CARLane'],['B1_MOTO','B1_MOTOLane']]:[['B1','b1'],['FRONT','front']])}
      {options('direction',[['ENTRY','entry'],['EXIT','exit'],['UNSPECIFIED','unassigned']])}
      {options('decision',[['AUTHORIZED','authorized'],['DENIED','unauthorized'],['UNVERIFIED','unverifiedDecision']])}
      {!sqlMode&&options('source_kind',[['CAMERA','live'],['TEST','test']])}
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
