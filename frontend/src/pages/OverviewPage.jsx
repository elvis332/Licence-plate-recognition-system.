import React from 'react'
import { ArrowRight, Building2, Camera, LockKeyhole, MonitorDot, ShieldCheck, ShieldX, CarFront, ScanLine } from 'lucide-react'
import { t } from '../i18n.js'
import { Tag, Stat } from '../components/Common.jsx'
import EventTable from '../components/EventTable.jsx'

export default function OverviewPage({sqlMode,lang,overview,cameras,liveCameras,events,navigate,eventFeedError}){
  return <>
          <div className="hero-banner">
            <div className="hero-content"><div className="hero-kicker"><ShieldCheck size={15}/>{t('mode',lang)}</div><h2>{t('app',lang)}</h2><p>{t('gatesOff',lang)}</p><div className="hero-pills"><span><MonitorDot size={14}/>{t('local',lang)}</span><span><LockKeyhole size={14}/>{t('noHardware',lang)}</span></div></div>
            <div className="hero-graphic" aria-hidden="true"><div className="graphic-scan"><ScanLine size={120} strokeWidth={.8}/><div className="graphic-plate">ABC - 1234</div></div></div>
          </div>
          <div className="metric-grid">
            <Stat icon={CarFront} label={t('registry',lang)} value={overview.registered_vehicles??0} detail={t('active',lang)} tone="blue"/>
            <Stat icon={Camera} label={t('feeds',lang)} value={overview.healthy_cameras??liveCameras} detail={String(cameras.length)+' '+t('camerasConfigured',lang).toLowerCase()} tone="purple"/>
            <Stat icon={ScanLine} label={t('scans',lang)} value={overview.events_24h??0} detail={t('latest',lang)} tone="cyan"/>
            <Stat icon={ShieldX} label={t('denied',lang)} value={overview.denied_24h??0} detail={t('unauthorizedHint',lang)} tone="orange"/>
          </div>
          <div className="section-heading"><div><h2>{t('entrances',lang)}</h2><p>{t('entranceDesc',lang)}</p></div><button className="text-button" onClick={()=>navigate('cameras')}>{t('cameras',lang)} <ArrowRight size={16}/></button></div>
          <div className="gate-grid">{(sqlMode?['FRONT','B1_CAR','B1_MOTO']:['B1','FRONT']).map((z,i)=><article className="gate-card" key={z}>
            <div className={'gate-visual '+(z==='FRONT'?'front-visual':'basement-visual')}><div className="gate-icon"><Building2 size={32}/></div><span className="gate-number">0{i+1}</span><span className="gate-path"/><div className="gate-car"><CarFront size={42}/></div></div>
            <div className="gate-detail"><div><p className="gate-small">{t(z==='FRONT'?'front':z==='B1'?'b1':z+'Lane',lang).toUpperCase()}</p><h3>{t(z==='FRONT'?'barrier':'shutter',lang)}</h3></div><Tag tone="warn" icon={LockKeyhole}>{t('disconnected',lang)}</Tag></div>
            <div className="gate-meta"><span><Camera size={14}/>{cameras.filter(c=>c.zone===z).length} {t('cameras',lang)}</span><span><ShieldCheck size={14}/>{t('observe',lang)}</span></div>
          </article>)}</div>
          <section className="panel recent-panel"><div className="panel-header"><div><h2>{t('recent',lang)}</h2><p>{t('recentHint',lang)}</p></div><button className="text-button" onClick={()=>navigate('activity')}>{t('viewAll',lang)} <ArrowRight size={15}/></button></div>{eventFeedError&&<p role="status">{lang==='en'?'Live event feed delayed':'即時通行紀錄延遲'}</p>}<EventTable events={events.slice(0,6)} lang={lang}/></section>
  </>
}
