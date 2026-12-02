export async function request(path,{method='GET',body,csrf='',isForm=false,signal,timeoutMs=30000}={}){
  const headers={}
  if(method!=='GET'&&csrf)headers['x-csrf-token']=csrf
  if(body&&!isForm)headers['Content-Type']='application/json'
  const controller=new AbortController()
  const abort=()=>controller.abort()
  if(signal?.aborted)abort()
  else signal?.addEventListener('abort',abort,{once:true})
  const timer=setTimeout(abort,timeoutMs)
  try{
    const response=await fetch('/api/'+path,{
      method,credentials:'same-origin',headers,signal:controller.signal,
      ...(body?{body:isForm?body:JSON.stringify(body)}:{})
    })
    let data
    try{data=await response.json()}catch(e){if(controller.signal.aborted)throw e;data={}}
    if(!response.ok)throw Object.assign(new Error(typeof data.detail==='string'?data.detail:'Request failed'),{status:response.status})
    return data
  }catch(e){
    if(controller.signal.aborted&&!signal?.aborted)throw new Error('Request timed out; verify the current server state before retrying changes.')
    throw e
  }finally{
    clearTimeout(timer)
    signal?.removeEventListener('abort',abort)
  }
}
