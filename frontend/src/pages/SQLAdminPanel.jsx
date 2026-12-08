import React,{useEffect,useState} from 'react'
import {request} from '../api.js'
import {dateDisplay} from '../i18n.js'
export default function SQLAdminPanel({lang,session,config}){
 const tr=(e,c)=>lang==='zh'?c:e
 const [roles,setRoles]=useState([]),[audit,setAudit]=useState([]),[uid,setUid]=useState(''),[role,setRole]=useState('QUERY'),[retention,setRetention]=useState(null),[error,setError]=useState(''),[busy,setBusy]=useState(false)
 async function load(){const [r,a,d]=await Promise.all([request('permissions'),request('audit'),request('retention')]);setRoles(r);setAudit(a);setRetention(d)}
 useEffect(()=>{load().catch(e=>setError(e.message))},[])
 async function change(path,body){setBusy(true);setError('');try{await request(path,{method:'PUT',csrf:session.csrf,body});await load()}catch(e){setError(e.message)}finally{setBusy(false)}}
 return <>
 {error&&<p role="alert" className="field-error">{error}</p>}
 <section className="panel"><div className="panel-header"><div><h2>{tr('LPR permissions','車牌權限')}</h2><p>{tr('EMS accounts are managed by EMS. LPR administrators grant only LPR roles.','帳號由 EMS 管理，車牌管理員僅可指派車牌權限。')}</p></div>{config.accounts_path&&<a href={config.accounts_path} className="button secondary">{tr('EMS account management','EMS 帳號管理')}</a>}</div>
 <form className="modal-form" onSubmit={e=>{e.preventDefault();change('permissions/'+encodeURIComponent(uid),{role:role==='NONE'?null:role})}}>
 <label className="field"><span>{tr('Existing EMS user ID','既有 EMS 使用者編號')}</span><input required maxLength={128} value={uid} onChange={e=>setUid(e.target.value)}/></label>
 <label className="field"><span>{tr('LPR role','車牌角色')}</span><select value={role} onChange={e=>setRole(e.target.value)}><option value="QUERY">{tr('Query','查詢')}</option><option value="ADMIN">{tr('Administrator','管理')}</option><option value="NONE">{tr('Revoke','撤銷')}</option></select></label><button className="button primary" disabled={busy}>{tr('Save permission','儲存權限')}</button></form>
 <div className="table-scroll"><table className="data-table"><thead><tr><th>{tr('EMS user ID','EMS 編號')}</th><th>{tr('LPR role','車牌角色')}</th><th>{tr('Assigned by','指派人員')}</th></tr></thead><tbody>{roles.map(r=><tr key={r.ems_user_id}><td>{r.ems_user_id}</td><td>{r.role}</td><td>{r.assigned_by}</td></tr>)}</tbody></table></div></section>
 <section className="panel"><div className="panel-header"><h2>{tr('Retention policy','保存政策')}</h2></div>{retention&&<form className="modal-form" onSubmit={e=>{e.preventDefault();change('retention',retention)}}>
 <label className="field"><span>{tr('Event retention days (blank = indefinite)','紀錄保存天數（空白＝不刪除）')}</span><input type="number" min="1" max="36500" value={retention.event_days??''} onChange={e=>setRetention({...retention,event_days:e.target.value?Number(e.target.value):null})}/></label>
 <label className="field"><span>{tr('Crop retention days','截圖保存天數')}</span><input required type="number" min="1" max="36500" value={retention.crop_days} onChange={e=>setRetention({...retention,crop_days:Number(e.target.value)})}/></label>
 <button className="button primary" disabled={busy}>{tr('Save retention','儲存保存政策')}</button></form>}</section>
 <section className="panel"><div className="panel-header"><h2>{tr('Audit history','稽核紀錄')}</h2></div><div className="table-scroll"><table className="data-table"><thead><tr><th>{tr('Time','時間')}</th><th>{tr('Actor','操作人員')}</th><th>{tr('Action','操作')}</th><th>{tr('Target','對象')}</th></tr></thead><tbody>{audit.map(a=><tr key={a.id}><td>{dateDisplay(a.occurred_at,lang)}</td><td>{a.actor_ems_user_id}</td><td>{a.action}</td><td>{a.target}</td></tr>)}</tbody></table></div></section>
 </>
}
