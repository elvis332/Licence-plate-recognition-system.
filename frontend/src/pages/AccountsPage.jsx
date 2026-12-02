import React,{useState,useEffect,useCallback} from 'react'
import { Plus, Pencil } from 'lucide-react'
import {t,dateDisplay} from '../i18n.js'
import {request} from '../api.js'
import {Tag,Dialog} from '../components/Common.jsx'
export default function AccountsPanel({lang,session}){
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
    {edit&&<Dialog lang={lang} title={t(edit.id?'edit':'newAccount',lang)} onClose={()=>setEdit(null)}><form className="modal-form" onSubmit={save}>
    <label className="field"><span>{t('username',lang)}</span><input required disabled={!!edit.id} minLength={3} maxLength={64} pattern="[a-zA-Z0-9_.\-]+" value={edit.username} onChange={e=>setEdit({...edit,username:e.target.value})}/></label>
    <label className="field"><span>{t('accountPassword',lang)}</span><input type="password" autoComplete="new-password" required={!edit.id} minLength={12} maxLength={256} value={edit.password} onChange={e=>setEdit({...edit,password:e.target.value})}/>{edit.id&&<small>{t('keepPassword',lang)}</small>}</label>
    <label className="field"><span>{t('role',lang)}</span><select value={edit.role} onChange={e=>setEdit({...edit,role:e.target.value})}>{roles.map(([r,k])=><option key={r} value={r}>{t(k,lang)}</option>)}</select></label>
    {edit.id&&<label className="check-field"><input type="checkbox" checked={edit.active} onChange={e=>setEdit({...edit,active:e.target.checked})}/>{t('active',lang)}</label>}
    {error&&<p className="field-error">{error}</p>}
    <div className="modal-actions"><button type="button" className="button secondary" onClick={()=>setEdit(null)}>{t('cancel',lang)}</button><button className="button primary" disabled={busy}>{t('saveAccount',lang)}</button></div>
    </form></Dialog>}
  </>
}

