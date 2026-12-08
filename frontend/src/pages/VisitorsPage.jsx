import React,{useEffect,useState,useRef} from 'react'
import { request } from '../api.js'
import { dateDisplay } from '../i18n.js'
import { Tag } from '../components/Common.jsx'

const blank={category:'GUEST',host:'',visitor_name:'',purpose:'',vehicle_kind:'CAR',b1:false,minutes:15}
const categories=['GUEST','CUSTOMER','TAXI','DELIVERY','CONTRACTOR']
const zh={GUEST:'訪客',CUSTOMER:'客戶',TAXI:'計程車',DELIVERY:'送貨',CONTRACTOR:'承包商',CAR:'汽車',MOTORCYCLE:'機車',PENDING:'待審核',APPROVED:'已核准',DENIED:'已拒絕',EXPIRED:'已逾期',ACTIVE:'有效',SCHEDULED:'預約',REVOKED:'已撤銷',CAMERA:'攝影機',INTERCOM:'對講機／人工'}
function taipeiInput(d){return new Date(d.getTime()+8*3600000).toISOString().slice(0,16)}
export default function VisitorsPage({lang,session}){
  const tr=(en,cn)=>lang==='zh'?cn:en
  const name=x=>lang==='zh'?(zh[x]||x):x
  const admin=session.role==='ADMIN'
  const [data,setData]=useState(null),[error,setError]=useState(''),[busy,setBusy]=useState(false)
  const [form,setForm]=useState({...blank,plate:'',starts_at:taipeiInput(new Date()),ends_at:taipeiInput(new Date(Date.now()+3600000))})
  const [plate,setPlate]=useState(''),[selected,setSelected]=useState(null),[approval,setApproval]=useState({...blank,category:'TAXI'})
  const [reason,setReason]=useState(''),[capacity,setCapacity]=useState({CAR:'',MOTORCYCLE:''})
  const alive=useRef(true),serial=useRef(0)
  const refresh=async(signal)=>{const seq=++serial.current;const result=await request('visitors',{signal,timeoutMs:5000});if(!signal?.aborted&&alive.current&&seq===serial.current)setData(result)}
  useEffect(()=>{alive.current=true;let active=true,timer,controller
    async function poll(){controller=new AbortController()
      try{await refresh(controller.signal)}catch(e){if(active)setError(e.message)}
      finally{if(active)timer=setTimeout(poll,2500)}
    }poll();return()=>{alive.current=false;active=false;clearTimeout(timer);controller?.abort()}
  },[session])
  async function mutate(path,body,method='POST'){
    setBusy(true);setError('')
    try{await request(path,{method,body,csrf:session.csrf});await refresh();return true}
    catch(e){setError(e.message);return false}
    finally{setBusy(false)}
  }
  const edit=(setter,obj,key,value)=>setter({...obj,[key]:value,...(key==='category'&&['TAXI','DELIVERY'].includes(value)?{b1:false}:{})})
  function fields(obj,setter){
    return <>
      <label className="field"><span>{tr('Category','類別')}</span><select value={obj.category} onChange={e=>edit(setter,obj,'category',e.target.value)}>{categories.map(c=><option key={c} value={c}>{name(c)}</option>)}</select></label>
      <label className="field"><span>{tr('Host / department *','接待人員／部門 *')}</span><input required maxLength={120} value={obj.host} onChange={e=>edit(setter,obj,'host',e.target.value)}/></label>
      <label className="field"><span>{tr('Visitor name (optional)','訪客姓名（選填）')}</span><input maxLength={100} value={obj.visitor_name} onChange={e=>edit(setter,obj,'visitor_name',e.target.value)}/></label>
      <label className="field"><span>{tr('Purpose','事由')}</span><input maxLength={200} value={obj.purpose} onChange={e=>edit(setter,obj,'purpose',e.target.value)}/></label>
      <label className="field"><span>{tr('Vehicle type','車種')}</span><select value={obj.vehicle_kind} onChange={e=>edit(setter,obj,'vehicle_kind',e.target.value)}>{['CAR','MOTORCYCLE'].map(c=><option key={c} value={c}>{name(c)}</option>)}</select></label>
      <label className="check-field"><input type="checkbox" checked={obj.b1} disabled={!admin||['TAXI','DELIVERY'].includes(obj.category)} onChange={e=>edit(setter,obj,'b1',e.target.checked)}/>{tr('B1 parking allocation (admin only)','B1 停車配置（限管理員）')}</label>
    </>
  }
  const pending=data?.requests.filter(r=>r.effective_status==='PENDING')||[]
  return <>
    <div className="system-warning"><div><strong>{tr('Observation only — no gate command','僅監控・不發送閘門指令')}</strong><p>{tr('Approval grants a time-limited permit. Fresh recognition and independent hardware safety checks will still be required.','核准僅建立限時通行權限，仍需即時辨識及獨立硬體安全檢查。')}</p></div></div>
    {error&&<p className="field-error" role="alert">{error}</p>}
    <section className="panel"><div className="panel-header"><div><h2>{tr('Incoming requests','待審核通行申請')} ({pending.length})</h2><p>{tr('Confirmed unknown front-entry plates and verified reception calls.','前門已確認的陌生車牌及接待人員確認的來電。')}</p></div><Tag tone={pending.length?'warn':'muted'}>{pending.length}</Tag></div>
    {!data?<p>{tr('Connecting…','連線中…')}</p>:!pending.length?<p className="history-summary">{tr('No pending requests','目前無待審核申請')}</p>:<div className="table-scroll"><table className="data-table"><thead><tr><th>{tr('Plate','車牌')}</th><th>{tr('Source','來源')}</th><th>{tr('Expires','有效期限')}</th><th>{tr('Evidence','影像')}</th><th>{tr('Review','審核')}</th></tr></thead><tbody>{pending.map(r=><tr key={r.id}><td><span className="plate-chip">{r.plate}</span></td><td>{name(r.origin)}</td><td>{dateDisplay(r.expires_at,lang)}</td><td>{r.event_id?<a href={'/api/events/'+r.event_id+'/crop.jpg'} target="_blank" rel="noreferrer">{tr('Crop if captured','辨識影像（若有）')}</a>:'—'}</td><td><button className="button primary small" onClick={()=>{setSelected(r);setApproval({...blank,category:'TAXI'});setReason('')}}>{tr('Review','審核')}</button></td></tr>)}</tbody></table></div>}
    {selected&&<form className="modal-form" onSubmit={async e=>{e.preventDefault();if(await mutate('visitors/requests/'+selected.id+'/approve',approval)){setSelected(null)}}}>
      <h3>{tr('Approve temporary permission','核准臨時通行')} · {selected.plate}</h3>
      <p>{tr('Verify the visitor and host before approving. The old observation remains denied.','核准前請確認訪客與接待人員，原辨識紀錄仍保留拒絕狀態。')}</p>
      {fields(approval,setApproval)}
      <label className="field"><span>{tr('Duration (minutes)','有效分鐘')}</span><input required type="number" min="5" max="480" value={approval.minutes} onChange={e=>edit(setApproval,approval,'minutes',Number(e.target.value))}/></label>
      <button className="button primary" disabled={busy}>{tr('Approve permission','核准通行權限')}</button>
      <label className="field"><span>{tr('Denial reason','拒絕原因')}</span><input value={reason} maxLength={200} onChange={e=>setReason(e.target.value)}/></label>
      <button type="button" className="button secondary" disabled={busy||!reason.trim()} onClick={async()=>{if(await mutate('visitors/requests/'+selected.id+'/deny',{reason})){setSelected(null)}}}>{tr('Deny request','拒絕申請')}</button>
      <button type="button" className="button secondary" onClick={()=>setSelected(null)}>{tr('Cancel review','取消審核')}</button>
    </form>}
    </section>
    <section className="panel"><div className="panel-header"><div><h2>{tr('Intercom / unexpected visitor','對講機／臨時訪客')}</h2><p>{tr('Reception verifies the caller and manually enters the plate. No intercom hardware connected.','接待人員確認來電後輸入車牌。目前未連接對講機硬體。')}</p></div></div>
    <form className="modal-form" onSubmit={async e=>{e.preventDefault();if(await mutate('visitors/intercom',{plate})){setPlate('')}}}><label className="field"><span>{tr('License plate','車牌')}</span><input required maxLength={16} placeholder="ABC-1234" value={plate} onChange={e=>setPlate(e.target.value)}/></label><button disabled={busy} className="button primary">{tr('Create reception request','建立接待申請')}</button></form></section>
    <section className="panel"><div className="panel-header"><div><h2>{tr('Pre-register visitor','訪客預約登記')}</h2><p>{tr('Times are Taiwan local time (UTC+8). Front access included.','時間使用台灣當地時間（UTC+8），包含前門通行。')}</p></div></div>
    <form className="modal-form" onSubmit={async e=>{e.preventDefault();const payload={...form,starts_at:form.starts_at+':00+08:00',ends_at:form.ends_at+':00+08:00'};if(await mutate('visitors/permits',payload)){setForm({...form,plate:'',visitor_name:'',purpose:''})}}}>
      <label className="field"><span>{tr('License plate','車牌')}</span><input required maxLength={16} value={form.plate} onChange={e=>edit(setForm,form,'plate',e.target.value)}/></label>{fields(form,setForm)}
      <label className="field"><span>{tr('From (Taiwan time)','開始（台灣時間）')}</span><input required type="datetime-local" value={form.starts_at} onChange={e=>edit(setForm,form,'starts_at',e.target.value)}/></label>
      <label className="field"><span>{tr('Until (Taiwan time)','結束（台灣時間）')}</span><input required type="datetime-local" value={form.ends_at} onChange={e=>edit(setForm,form,'ends_at',e.target.value)}/></label><button disabled={busy} className="button primary">{tr('Save visitor permit','儲存訪客權限')}</button></form></section>
    <section className="panel"><div className="panel-header"><div><h2>{tr('B1 visitor parking allocation','B1 訪客停車配置')}</h2><p>{tr('Reservation count, not actual occupancy. Capacity defaults to zero until verified.','預約數量，非實際占用。確認前容量預設為零。')}</p></div></div>
    {(data?.parking||[]).map(p=><form key={p.vehicle_kind} className="modal-form" onSubmit={async e=>{e.preventDefault();if(await mutate('visitors/parking/'+p.vehicle_kind,{capacity:Number(capacity[p.vehicle_kind])},'PUT'))setCapacity(c=>({...c,[p.vehicle_kind]:''}))}}><strong>{name(p.vehicle_kind)}: {p.active_allocations} / {p.capacity}</strong>{admin&&<><label className="field"><span>{tr('Verified allocation capacity','已確認配置容量')}</span><input type="number" min="0" max="500" required value={capacity[p.vehicle_kind]} placeholder={String(p.capacity)} onChange={e=>setCapacity(c=>({...c,[p.vehicle_kind]:e.target.value}))}/></label><button disabled={busy} className="button secondary">{tr('Save capacity','儲存容量')}</button></>}</form>)}</section>
    <section className="panel"><div className="panel-header"><h2>{tr('Visitor permits','訪客通行權限')}</h2></div><div className="table-scroll"><table className="data-table"><thead><tr><th>{tr('Plate','車牌')}</th><th>{tr('Category','類別')}</th><th>{tr('Host','接待人員')}</th><th>{tr('Access','權限')}</th><th>{tr('Valid until','有效期限')}</th><th>{tr('Status','狀態')}</th><th>{tr('Action','操作')}</th></tr></thead><tbody>{(data?.permits||[]).map(p=>{const state=p.revoked_at?'REVOKED':p.ends_at<=data.now?'EXPIRED':p.starts_at>data.now?'SCHEDULED':'ACTIVE';return <tr key={p.id}><td>{p.plate}</td><td>{name(p.category)}</td><td>{p.host}</td><td>{p.b1?'FRONT + B1':'FRONT'}</td><td>{dateDisplay(p.ends_at,lang)}</td><td>{name(state)}</td><td>{['ACTIVE','SCHEDULED'].includes(state)&&(!p.b1||admin)&&<button className="button secondary small" disabled={busy} onClick={()=>{if(window.confirm(tr('Revoke this permit?','撤銷此通行權限？')))mutate('visitors/permits/'+p.id+'/revoke')}}>{tr('Revoke','撤銷')}</button>}</td></tr>})}</tbody></table></div></section>
    <section className="panel"><div className="panel-header"><h2>{tr('Reception request history','接待申請歷史')}</h2></div><div className="table-scroll"><table className="data-table"><thead><tr><th>{tr('Plate','車牌')}</th><th>{tr('Time','時間')}</th><th>{tr('Status','狀態')}</th><th>{tr('Reviewer','審核人員')}</th></tr></thead><tbody>{(data?.requests||[]).map(r=><tr key={r.id}><td>{r.plate}</td><td>{dateDisplay(r.created_at,lang)}</td><td>{name(r.effective_status)}</td><td>{r.resolved_by||'—'}</td></tr>)}</tbody></table></div></section>
  </>
}
