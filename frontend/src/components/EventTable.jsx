import React from 'react'
import { ArrowDownLeft, ArrowUpRight, CheckCircle2, History, MoreHorizontal, ShieldX } from 'lucide-react'
import {t,dateDisplay,zoneLabel,dirLabel} from '../i18n.js'
import {Tag,Empty} from './Common.jsx'
export default function EventTable({events,lang,emptyDetail}){
  return <div className="table-scroll"><table className="data-table">
    <thead><tr><th>{t('time',lang)}</th><th>{t('plate',lang)}</th><th>{t('area',lang)}</th><th>{t('direction',lang)}</th><th>{t('decision',lang)}</th><th>{t('source',lang)}</th><th>{t('confidence',lang)}</th><th>{t('cropEvidence',lang)}</th></tr></thead>
    <tbody>{events.length?events.map(e=><tr key={e.id}>
      <td className="nowrap text-sub">{dateDisplay(e.occurred_at,lang)}</td><td><span className="plate-chip">{e.plate}</span></td>
      <td className="nowrap">{zoneLabel(e.zone,lang)}</td>
      <td><span className="with-icon">{e.direction==='ENTRY'?<ArrowDownLeft size={14}/>:e.direction==='EXIT'?<ArrowUpRight size={14}/>:<MoreHorizontal size={14}/>} {dirLabel(e.direction,lang)}</span></td>
      <td><Tag tone={e.decision==='AUTHORIZED'?'good':e.decision==='UNVERIFIED'?'warn':'bad'} icon={e.decision==='AUTHORIZED'?CheckCircle2:ShieldX}>{t(e.decision==='AUTHORIZED'?'authorized':e.decision==='UNVERIFIED'?'unverifiedDecision':'unauthorized',lang)}</Tag></td>
      <td><Tag tone={e.source_kind==='TEST'?'warn':'muted'}>{t(e.source_kind==='TEST'?'test':'live',lang)}</Tag></td>
      <td>{Math.round((e.confidence||0)*100)}%</td><td>{e.has_crop?<a href={'/api/events/'+e.id+'/crop.jpg'} target="_blank" rel="noopener noreferrer">{t('viewCrop',lang)}</a>:t(e.crop_status==='WRITE_FAILED'?'cropFailed':'cropUnavailable',lang)}</td>
    </tr>):<tr><td colSpan="8"><Empty icon={History} title={t('noEvents',lang)} description={emptyDetail||t('noEventsDesc',lang)}/></td></tr>}</tbody>
  </table></div>
}
