import React from 'react'
import { Plus, Search, Trash2, CarFront, Pencil } from 'lucide-react'
import {t,dateDisplay,zoneLabel,statusColors} from '../i18n.js'
import {Tag,Empty,Stat} from '../components/Common.jsx'

export default function VehiclesPage({lang,vehicles,authorized,filteredVehicles,search,setSearch,canOperate,editVehicle,delVehicle,addVehicle}){
  return <>
          <section className="panel table-panel"><div className="panel-header vehicle-toolbar"><div><h2>{t('vehicles',lang)}</h2><p>{vehicles.length} {t('vehicles',lang).toLowerCase()} · {authorized.length} {t('active',lang).toLowerCase()}</p></div><label className="search-field"><Search size={17}/><input aria-label={t('search',lang)} placeholder={t('search',lang)} value={search} onChange={e=>setSearch(e.target.value)}/></label></div>
            {filteredVehicles.length?<div className="table-scroll"><table className="data-table vehicles-table"><thead><tr><th>{t('plate',lang)}</th><th>{t('name',lang)}</th><th>{t('zones',lang)}</th><th>{t('expiration',lang)}</th><th>{t('status',lang)}</th><th/></tr></thead><tbody>{filteredVehicles.map(v=><tr key={v.id}><td><span className="plate-chip">{v.plate}</span></td><td>{v.owner||'—'}</td><td>{zoneLabel(v.zones,lang)}</td><td className="nowrap">{v.expires_on||'—'}</td><td><Tag tone={v.active?'good':'muted'}>{t(v.active?'active':'inactive',lang)}</Tag></td><td>{canOperate&&<div className="table-actions"><button className="icon-button" title={t('edit',lang)} onClick={()=>editVehicle(v)}><Pencil size={16}/></button><button className="icon-button danger-hover" title={t('remove',lang)} onClick={()=>delVehicle(v)}><Trash2 size={16}/></button></div>}</td></tr>)}</tbody></table></div>:<Empty icon={CarFront} title={t('noVehicles',lang)} description={t('noVehiclesDesc',lang)} action={canOperate?<button className="button primary" onClick={addVehicle}><Plus size={17}/>{t('addVehicle',lang)}</button>:null}/>}</section>
  </>
}
