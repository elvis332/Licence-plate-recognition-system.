import React from 'react'
import { Camera, CheckCircle2, CircleAlert, Info, LockKeyhole, RefreshCw, Server, ScanLine } from 'lucide-react'
import { t, dateDisplay, statusColors } from '../i18n.js'
import { Tag, Empty } from '../components/Common.jsx'

export default function SystemPage({lang,overview,cameras,accessPoints,load,lastUpdate,connectionFailed}){
  const health=overview.diagnostics
  const fresh=!!lastUpdate&&!connectionFailed
  return <>
          <div className="system-grid"><section className="panel system-card"><span className="system-icon tone-blue"><Server size={22}/></span><h3>{t('systemReady',lang)}</h3><Tag tone={fresh?'good':'warn'} icon={fresh?CheckCircle2:CircleAlert}>{t(fresh?'operational':'dataUnavailable',lang)}</Tag><p>{t('local',lang)} · FastAPI</p></section>
            <section className="panel system-card"><span className="system-icon tone-purple"><ScanLine size={22}/></span><h3>{t('ocrStatus',lang)}</h3><Tag tone={overview.ocr_status==='OK'?'good':'warn'} icon={overview.ocr_status==='OK'?CheckCircle2:CircleAlert}>{t(overview.ocr_status==='OK'?'ocrReady':overview.ocr_status==='ERROR'?'ocrFailed':overview.ocr_installed?'ocrNotTested':'notInstalled',lang)}</Tag><p>RapidOCR / ONNX Runtime</p></section>
            <section className="panel system-card"><span className="system-icon tone-orange"><LockKeyhole size={22}/></span><h3>{t('integration',lang)}</h3><Tag tone="warn">{t('disconnected',lang)}</Tag><p>{t('noHardware',lang)}</p></section></div>
          <section className="panel">
            <div className="panel-header"><div><h2>{t('cameraAlerts',lang)}</h2><p>{fresh&&health?dateDisplay(health.checked_at,lang):t('dataUnavailable',lang)}</p></div><Tag tone={fresh&&health&&health.alerts.length===0&&health.enabled>0?'good':'warn'}>{fresh&&health?health.alerts.length:'—'}</Tag></div>
            {fresh&&health?<><div className="history-summary"><span>{t('feeds',lang)}: {health.video_healthy}/{health.enabled}</span><span>{t('recognitionReady',lang)}: {health.recognition_healthy}/{health.enabled}</span></div>
              {health.alerts.length?<div className="table-scroll"><table className="data-table"><thead><tr><th>{t('cameraName',lang)}</th><th>{t('status',lang)}</th><th>{t('issueCode',lang)}</th></tr></thead><tbody>{health.alerts.map(a=><tr key={a.camera_id}><td>{a.name}</td><td><Tag tone={a.severity==='critical'?'bad':'warn'}>{a.status}</Tag></td><td>{a.code}</td></tr>)}</tbody></table></div>:<p className="history-summary">{t(health.enabled===0?'noEnabledCameras':health.recognition_healthy===health.enabled?'noCurrentAlerts':'cameraStarting',lang)}</p>}</>:<p className="history-summary">{t('dataUnavailable',lang)}</p>}
          </section>
          <section className="panel"><div className="panel-header"><div><h2>{t('camerasConfigured',lang)}</h2><p>{t('systemDesc',lang)}</p></div><button onClick={load} className="button secondary small"><RefreshCw size={15}/>{t('refresh',lang)}</button></div>
            <div className="table-scroll"><table className="data-table"><thead><tr><th>{t('cameraName',lang)}</th><th>{t('status',lang)}</th><th>{t('resolution',lang)}</th><th>{t('frameAge',lang)}</th><th>{t('reconnects',lang)}</th><th>{t('lastFrame',lang)}</th></tr></thead><tbody>{cameras.length?cameras.map(c=><tr key={c.id}><td>{c.name}</td><td><Tag tone={statusColors[c.status]||'muted'}>{c.status||'—'}</Tag></td><td>{c.frame_width?c.frame_width+'×'+c.frame_height:'—'}</td><td>{c.frame_age_seconds!=null?c.frame_age_seconds+'s':'—'}</td><td>{c.reconnect_count||0}</td><td>{dateDisplay(c.last_seen,lang)}</td></tr>):<tr><td colSpan="6"><Empty icon={Camera} title={t('noCameras',lang)} description={t('noCamerasDesc',lang)}/></td></tr>}</tbody></table></div>
          </section>
          <section className="panel"><div className="panel-header"><div><h2>{t('integration',lang)}</h2><p>{t('safeDesc',lang)}</p></div></div><div className="access-rows">{(accessPoints||[]).map(p=><div key={p.zone}><span className="access-zone">{p.zone}</span><div><strong>{p.name}</strong><small>{p.equipment?.replaceAll('_',' ')}</small></div><Tag tone="warn" icon={LockKeyhole}>{t('disconnected',lang)}</Tag></div>)}</div></section>
          <div className="system-warning"><Info size={19}/><div><strong>{t('safeDesign',lang)}</strong><p>{t('safeDesc',lang)}</p></div></div>
  </>
}
