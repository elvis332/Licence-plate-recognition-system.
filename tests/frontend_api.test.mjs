import {test} from 'node:test'
import assert from 'node:assert/strict'
import {request} from '../frontend/src/api.js'

test('request timeout aborts a stalled fetch',async t=>{
  t.mock.method(globalThis,'fetch',async (_url,{signal})=>new Promise((_,reject)=>{
    signal.addEventListener('abort',()=>reject(new DOMException('aborted','AbortError')),{once:true})
  }))
  await assert.rejects(request('overview',{timeoutMs:10}),/Request timed out/)
})
test('caller cancellation propagates to fetch',async t=>{
  t.mock.method(globalThis,'fetch',async (_url,{signal})=>new Promise((_,reject)=>{
    signal.addEventListener('abort',()=>reject(new DOMException('aborted','AbortError')),{once:true})
  }))
  const controller=new AbortController()
  const pending=request('overview',{signal:controller.signal})
  controller.abort()
  await assert.rejects(pending,{name:'AbortError'})
})
test('HTTP errors keep the status and server detail',async t=>{
  t.mock.method(globalThis,'fetch',async ()=>new Response(JSON.stringify({detail:'Forbidden'}),{status:403}))
  await assert.rejects(request('users'),e=>e.status===403&&e.message==='Forbidden')
})
test('successful response retains same-origin cookie and CSRF headers',async t=>{
  t.mock.method(globalThis,'fetch',async (url,opts)=>{
    assert.equal(url,'/api/vehicles')
    assert.equal(opts.credentials,'same-origin')
    assert.equal(opts.headers['x-csrf-token'],'test-token')
    assert.equal(opts.headers['Content-Type'],'application/json')
    return new Response(JSON.stringify({id:1}),{status:201})
  })
  assert.deepEqual(await request('vehicles',{method:'POST',csrf:'test-token',body:{plate:'ABC1234'}}),{id:1})
})
