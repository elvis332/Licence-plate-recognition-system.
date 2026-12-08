import React,{useState} from 'react'
import {request} from '../api.js'
const checks=[
['exact_plate','Exact plate confirmed','已確認完整車牌'],['authorized','Valid access permission','有效通行權限'],['absolute_freshness_verified','Absolute frame freshness verified','已確認影像即時性'],['presence_confirmed','Vehicle presence verified','已確認車輛存在'],['direction_confirmed','Direction verified','已確認方向'],['database_committed','Audit record committed','稽核紀錄已寫入'],['controller_online','Controller available','控制器可用'],['feedback_fresh','Controller feedback fresh','控制器回饋即時'],['safety_interlocks_ready','Independent safety interlocks ready','獨立安全連鎖正常'],['recovery_verified','Recovery readiness verified','已確認復原狀態'],['required_storage_available','Required storage available','所需儲存空間可用']]
export default function SafetyPanel({lang,session}){
 const tr=(e,c)=>lang==='zh'?c:e
 const [data,setData]=useState({mode:'OBSERVE_ONLY',frame_age_seconds:1,prior_request_pending:true,passage_completed:false})
 const [lane,setLane]=useState('FRONT')
 const [result,setResult]=useState(null),[error,setError]=useState(''),[busy,setBusy]=useState(false)
 function edit(key,value){setData(d=>({...d,[key]:value}));setResult(null)}
 return <section className="panel"><div className="panel-header"><div><h2>{tr('Fail-safe readiness simulation','故障安全就緒模擬')}</h2><p>{tr('Hypothetical inputs only. No physical command can be sent.','僅為假設輸入，無法發送實體指令。')}</p></div></div>
 <form className="modal-form" onSubmit={async e=>{e.preventDefault();setBusy(true);setError('');try{setResult(await request('safety/transactions',{method:'POST',csrf:session.csrf,body:{lane,evidence:data}}))}catch(e){setError(e.message)}finally{setBusy(false)}}}>
 <label className="field"><span>{tr('Access point','出入口')}</span><select value={lane} onChange={e=>{setLane(e.target.value);setResult(null)}}>{['FRONT','B1_CAR','B1_MOTO'].map(x=><option key={x}>{x}</option>)}</select></label>
 <label className="field"><span>{tr('Simulated mode','模擬模式')}</span><select value={data.mode} onChange={e=>edit('mode',e.target.value)}><option value="OBSERVE_ONLY">{tr('Observation only','僅監控')}</option><option value="MAINTENANCE">{tr('Maintenance','維護')}</option><option value="SIMULATED_AUTO">{tr('Simulated automatic','模擬自動')}</option></select></label>
 <label className="field"><span>{tr('Assumed frame age in seconds','假設影像秒數')}</span><input type="number" min="0" step=".1" required value={data.frame_age_seconds} onChange={e=>edit('frame_age_seconds',Number(e.target.value))}/></label>
 {checks.map(([key,en,zh])=><label className="check-field" key={key}><input type="checkbox" checked={!!data[key]} onChange={e=>edit(key,e.target.checked)}/>{tr(en,zh)}</label>)}
 <label className="check-field"><input type="checkbox" checked={data.prior_request_pending} onChange={e=>edit('prior_request_pending',e.target.checked)}/>{tr('An earlier request is still pending','先前請求尚未完成')}</label>
 <label className="check-field"><input type="checkbox" checked={data.passage_completed} onChange={e=>edit('passage_completed',e.target.checked)}/>{tr('Passage already completed','已完成通行')}</label>
 <button className="button primary" disabled={busy}>{tr('Evaluate simulation','評估模擬')}</button>
 {error&&<p className="field-error">{error}</p>}
 {result&&<div className="system-warning"><div><strong>{result.simulated_request_permitted?tr('Eligible in simulation — no command sent','模擬符合資格・未發送指令'):tr('Automatic request blocked','自動請求已阻擋')}</strong><p>{result.blocked_reasons.join(' · ')}</p></div></div>}
 </form>
 {result?.id&&<div className="history-summary"><strong>{tr('Simulated transaction','模擬交易')}: {result.state}</strong>{['REQUEST_RECORDED','OPEN_CONFIRMED'].includes(result.state)&&<div className="table-actions">{(result.state==='REQUEST_RECORDED'?['OPENED','FAILED']:['PASSAGE','FAILED']).map(signal=><button key={signal} className="button secondary small" disabled={busy} onClick={async()=>{setBusy(true);try{const next=await request('safety/transactions/'+result.id+'/feedback',{method:'POST',csrf:session.csrf,body:{signal}});setResult(r=>({...r,...next}))}catch(e){setError(e.message)}finally{setBusy(false)}}}>{tr('Simulate','模擬')} {signal}</button>)}</div>}</div>}
 </section>
}
