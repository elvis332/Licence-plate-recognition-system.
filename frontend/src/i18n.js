import { MESSAGES } from './messages.js'
export const t = (key,lang) => MESSAGES[key]?.[lang === 'zh' ? 1 : 0] ?? key
export const dateDisplay = (iso,lang) => {
  if(!iso)return '—'
  const d=new Date(iso)
  if(Number.isNaN(d.valueOf())) return iso
  const parts=Object.fromEntries(new Intl.DateTimeFormat('en-GB',{
    timeZone:'Asia/Taipei',year:'numeric',month:'2-digit',day:'2-digit',
    hour:'2-digit',minute:'2-digit',second:'2-digit',hourCycle:'h23'
  }).formatToParts(d).map(p=>[p.type,p.value]))
  return parts.year+'/'+parts.month+'/'+parts.day+' '+parts.hour+':'+parts.minute+':'+parts.second
}
export const zoneLabel = (z,lang) => z==='B1' ? t('b1',lang) : z==='FRONT' ? t('front',lang) : z==='B1_CAR'||z==='B1_MOTO' ? t(z+'Lane',lang) : z==='BOTH'?t('both',lang):t('unverifiedDecision',lang)
export const dirLabel = (d,lang) => t(d==='ENTRY'?'entry':d==='EXIT'?'exit':'unassigned',lang)
export const statusColors = {LIVE:'good',VIDEO_ONLY:'warn',STALE:'warn',CONNECTING:'warn',RECONNECTING:'warn',EVENT_ERROR:'bad',STOPPING:'warn',STOPPED:'bad',OCR_ERROR:'bad',OFFLINE:'bad',DISABLED:'muted'}

