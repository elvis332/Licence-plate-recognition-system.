import React, {useState,useEffect} from 'react'
import { X } from 'lucide-react'
import {t} from '../i18n.js'
export function Brand({compact=false,lang}){
  const [missing,setMissing]=useState(false)
  return <div className={'brand '+(compact?'brand-compact':'')}>
    {!missing?<img className="brand-logo" src="/sander-logo.png" alt="Sander Electronic" onError={()=>setMissing(true)}/>:<strong className="brand-wordmark">SANDER</strong>}
    {!compact&&<span className="brand-subline">{t('facility',lang)}</span>}
  </div>
}
export function Tag({children,tone='muted',icon:Icon}){
  return <span className={'tag tag-'+tone}>{Icon&&<Icon size={13} strokeWidth={2.2}/>} {children}</span>
}
export function Empty({icon:Icon,title,description,action}){
  return <div className="empty"><span className="empty-symbol"><Icon size={27}/></span><h3>{title}</h3><p>{description}</p>{action}</div>
}
export function Stat({icon:Icon,label,value,detail,tone='blue'}){
  return <article className="stat-card">
    <div className="stat-card-top"><span>{label}</span><span className={'stat-icon tone-'+tone}><Icon size={19}/></span></div>
    <div className="stat-value">{value??'—'}</div>
    <div className="stat-footer">{detail}</div>
  </article>
}
export function Dialog({title,onClose,children,desc}){
  useEffect(()=>{
    function esc(e){if(e.key==='Escape')onClose()}
    document.addEventListener('keydown',esc)
    return()=>document.removeEventListener('keydown',esc)
  },[onClose])
  return <div className="modal-shade" onMouseDown={e=>{if(e.target===e.currentTarget)onClose()}}><section className="modal" role="dialog" aria-modal="true" aria-label={title}>
    <header className="modal-heading"><div><h2>{title}</h2>{desc&&<p>{desc}</p>}</div><button className="icon-button" onClick={onClose} aria-label="Close"><X size={20}/></button></header>
    {children}
  </section></div>
}
