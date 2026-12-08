import React from 'react'
import { Activity, Camera, Info, Plus, UploadCloud, ScanLine } from 'lucide-react'
import { t } from '../i18n.js'
import { Tag, Empty } from '../components/Common.jsx'
import CameraCard from '../components/CameraCard.jsx'

export default function CamerasPage({lang,cameras,liveCameras,tick,delCamera,editCamera,canManage,canOperate,addCamera,overview,tryImage,file,setFile,imageZone,setImageZone,busy,ocrResult}){
  return <>
          <div className="section-heading tight"><div><h2>{t('camerasConfigured',lang)}</h2><p>{cameras.length} {t('cameras',lang).toLowerCase()} · {liveCameras} {t('operational',lang).toLowerCase()}</p></div><Tag tone="warn" icon={Info}>{t('observe',lang)}</Tag></div>
          {cameras.length?<div className="camera-grid">{cameras.map(camera=><CameraCard key={camera.id} camera={camera} tick={tick} lang={lang} onDelete={delCamera} onEdit={editCamera} canManage={canManage}/>)}</div>:<section className="panel"><Empty icon={Camera} title={t('noCameras',lang)} description={t('noCamerasDesc',lang)} action={canManage?<button className="button primary" onClick={addCamera}><Plus size={17}/>{t('addCamera',lang)}</button>:null}/></section>}
          {canOperate&&<section className="panel upload-panel"><div className="panel-header"><div><h2>{t('testImage',lang)}</h2><p>{t('testImageDesc',lang)}</p></div><Tag tone={overview.ocr_status==='OK'?'good':'warn'} icon={Activity}>{t(overview.ocr_status==='OK'?'ocrReady':overview.ocr_status==='ERROR'?'ocrFailed':overview.ocr_installed?'ocrNotTested':'notInstalled',lang)} OCR</Tag></div>
            <form onSubmit={tryImage} className="upload-form"><label className="upload-drop"><UploadCloud size={27}/><strong>{file?file.name:t('chooseImage',lang)}</strong><small>JPEG / PNG / WebP · 6 MB max</small><input type="file" accept="image/jpeg,image/png,image/webp" onChange={e=>setFile(e.target.files[0]||null)}/></label><label className="field"><span>{t('chooseSite',lang)}</span><select value={imageZone} onChange={e=>setImageZone(e.target.value)}><option value="B1">{t('b1',lang)}</option><option value="FRONT">{t('front',lang)}</option></select></label><button disabled={!file||busy} type="submit" className="button primary"><ScanLine size={17}/>{t('runOCR',lang)}</button></form>
            {ocrResult&&<div className="ocr-result"><strong>{t('matches',lang)}</strong>{ocrResult.matches.length?<div className="match-list">{ocrResult.matches.map(m=><div key={m.id}><span className="plate-chip">{m.plate}</span><Tag tone={m.decision==='AUTHORIZED'?'good':m.decision==='UNVERIFIED'?'warn':'bad'}>{t(m.decision==='AUTHORIZED'?'authorized':m.decision==='UNVERIFIED'?'unverifiedDecision':'unauthorized',lang)}</Tag><span>{Math.round(m.confidence*100)}%</span></div>)}</div>:<p>{t('noMatch',lang)}</p>}</div>}
          </section>}
  </>
}
