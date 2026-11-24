export async function request(path,{method='GET',body,csrf='',isForm=false}={}){
  const headers={}
  if(method!=='GET'&&csrf)headers['x-csrf-token']=csrf
  if(body&&!isForm)headers['Content-Type']='application/json'
  const response=await fetch('/api/'+path,{
    method,credentials:'same-origin',headers,
    ...(body?{body:isForm?body:JSON.stringify(body)}:{})
  })
  let data
  try{data=await response.json()}catch{data={}}
  if(!response.ok)throw Object.assign(new Error(typeof data.detail==='string'?data.detail:'Request failed'),{status:response.status})
  return data
}
