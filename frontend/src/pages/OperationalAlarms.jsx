import React,{useEffect,useState} from 'react'
import {request} from '../api.js'
import {dateDisplay} from '../i18n.js'
import {Tag} from '../components/Common.jsx'
export default function OperationalAlarms({lang,session}){
 const tr=(e,c)=>lang==='zh'?c:e
 const [rows,setRows]=useState(null),[error,setError]=useState(''),[busy,setBusy]=useState(false)
 useEffect(()=>{let active=true,timer,controller
 async function poll(){controller=new AbortController()
 try{const r=await request('alarms',{signal:controller.signal,timeoutMs:5000});if(active){setRows(r);setError('')}}
 catch(e){if(active)setError(e.message)}
 finally{if(active)timer=setTimeout(poll,5000)}
 }poll();return()=>{active=false;clearTimeout(timer);controller?.abort()}
 },[session])
 async function ack(id){setBusy(true);try{await request('alarms/'+id+'/ack',{method:'POST',csrf:session.csrf});setRows(await request('alarms'))}catch(e){setError(e.message)}finally{setBusy(false)}}
 return <section className="panel"><div className="panel-header"><div><h2>{tr('Operational alarm centre','運轉警報中心')}</h2><p>{tr('Acknowledgment does not clear an active fault. External delivery is not configured.','確認警報不代表故障已解除。尚未設定外部通知。')}</p></div><Tag tone="warn">{rows?rows.filter(x=>!x.cleared_at).length:'—'}</Tag></div>
 {error&&<p role="alert" className="field-error">{error}</p>}
 {!rows?<p>{tr('Checking…','檢查中…')}</p>:!rows.length?<p>{tr('No recorded alarms','目前無警報紀錄')}</p>:<div className="table-scroll"><table className="data-table"><thead><tr><th>{tr('Fault','故障')}</th><th>{tr('First detected','首次偵測')}</th><th>{tr('Last detected','最近偵測')}</th><th>{tr('Status','狀態')}</th><th>{tr('Acknowledgment','確認')}</th></tr></thead><tbody>{rows.map(r=><tr key={r.id}><td>{r.alert_key}</td><td>{dateDisplay(r.first_at,lang)}</td><td>{dateDisplay(r.last_at,lang)}</td><td><Tag tone={r.cleared_at?'muted':r.severity==='critical'?'bad':'warn'}>{r.cleared_at?tr('Cleared','已解除'):tr('Active','未解除')}</Tag></td><td>{r.acknowledged_at?r.acknowledged_by:!r.cleared_at&&session.role==='ADMIN'?<button disabled={busy} className="button secondary small" onClick={()=>ack(r.id)}>{tr('Acknowledge','確認')}</button>:'—'}</td></tr>)}</tbody></table></div>}
 </section>
}
