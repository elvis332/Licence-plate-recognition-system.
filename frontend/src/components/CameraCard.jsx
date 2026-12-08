import React,{useState,useEffect} from 'react'
import { MonitorDot, Radio, RefreshCw, Trash2, VideoOff, Pencil, ScanLine } from 'lucide-react'
import {t,zoneLabel,dirLabel,statusColors} from '../i18n.js'
import {Tag} from './Common.jsx'
export default function CameraCard({camera,lang,onDelete,onEdit,tick,canManage}){
  const [image,setImage]=useState(null)
  const status=camera.status||'OFFLINE'
  const live=['LIVE','VIDEO_ONLY','OCR_ERROR','EVENT_ERROR'].includes(status)
  useEffect(()=>{
    let active=true, timer, controller, current=null
    setImage(null)
    if(!live)return
    async function refresh(){
      controller=new AbortController()
      const timeout=setTimeout(()=>controller.abort(),2500)
      try{
        const response=await fetch('/api/cameras/'+camera.id+'/frame.jpg',{cache:'no-store',signal:controller.signal,credentials:'same-origin'})
        if(!response.ok)throw new Error('preview unavailable')
        const blob=await response.blob()
        if(!active)return
        const next=URL.createObjectURL(blob)
        const previous=current
        current=next
        setImage(next)
        if(previous)URL.revokeObjectURL(previous)
      }catch{
        if(active){
          setImage(null)
          if(current)URL.revokeObjectURL(current)
          current=null
        }
      }finally{
        clearTimeout(timeout)
        if(active)timer=setTimeout(refresh,200)
      }
    }
    refresh()
    return ()=>{
      active=false
      clearTimeout(timer)
      controller?.abort()
      if(current)URL.revokeObjectURL(current)
    }
  },[camera.id,live])
  return <article className="camera-card">
    <div className="feed">
      <div className="feed-top"><Tag tone={statusColors[status]||'muted'} icon={Radio}>{status.replaceAll('_',' ')}</Tag><span className="feed-code">{camera.zone}</span></div>
      {live&&image?<img alt={'Live preview: '+camera.name} src={image}/>:<div className="feed-empty"><VideoOff size={34}/><span>{t('noFeed',lang)}</span><small>{camera.last_error_code||status}</small></div>}
      {live&&image&&camera.frame_width>0&&camera.frame_height>0&&
        (camera.roi_left!==0 || camera.roi_top!==0 || camera.roi_width!==100 || camera.roi_height!==100)&&
        <svg className="feed-roi-svg" viewBox={'0 0 '+camera.frame_width+' '+camera.frame_height} preserveAspectRatio="xMidYMid meet" aria-label={t('roiTitle',lang)}>
          <rect x={camera.frame_width*(camera.roi_left??0)/100} y={camera.frame_height*(camera.roi_top??0)/100}
            width={camera.frame_width*(camera.roi_width??100)/100} height={camera.frame_height*(camera.roi_height??100)/100}
            fill="none" stroke="#67e9cb" strokeWidth="2" vectorEffect="non-scaling-stroke"/>
        </svg>}
      <div className="feed-overlay"><ScanLine size={15}/> {t('liveCam',lang)}</div>
    </div>
    <div className="camera-body">
      <div className="camera-title"><div><h3>{camera.name}</h3><p>{zoneLabel(camera.zone,lang)} · {dirLabel(camera.direction,lang)}</p></div>{canManage&&<div className="table-actions"><button className="icon-button" onClick={()=>onEdit(camera)} title={t('editCamera',lang)} aria-label={t('editCamera',lang)}><Pencil size={16}/></button><button className="icon-button danger-hover" onClick={()=>onDelete(camera)} title={t('remove',lang)} aria-label={t('remove',lang)}><Trash2 size={16}/></button></div>}</div>
      <div className="cam-meta"><span><MonitorDot size={14}/> {camera.frame_width&&camera.frame_height?camera.frame_width+' × '+camera.frame_height:'—'}</span><span><RefreshCw size={14}/> {camera.reconnect_count||0} {t('reconnects',lang).toLowerCase()}</span></div>
      <div className="cam-address">{camera.source_label||'—'}</div>
    </div>
  </article>
}
