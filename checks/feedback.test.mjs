import test from 'node:test'
import assert from 'node:assert/strict'
import worker from '../cloudflare/feedback.mjs'

const origin='https://atlas.example'
function submit(env,body,options={}){
  const headers={'Content-Type':'application/json',Origin:origin,'Content-Length':String(Buffer.byteLength(body||'')),...options.headers}
  return worker.fetch(new Request(origin+'/api/feedback',{method:options.method||'POST',headers,body}),env)
}

test('store only the trimmed message with a 30-day expiry',async()=>{
  const stored=[]
  const env={LIMIT:{limit:async()=>({success:true})},FEEDBACK:{put:async(...args)=>stored.push(args)}}
  const response=await submit(env,JSON.stringify({message:'  Río & lake\n#3 ',extra:'exclude'}))
  assert.equal(response.status,200)
  assert.deepEqual(await response.json(),{ok:true})
  assert.equal(stored.length,1)
  assert.equal(stored[0][1],'Río & lake\n#3')
  assert.equal(stored[0][2].expirationTtl,30*86400)
})

test('reject invalid, cross-site, oversized and rate-limited requests',async()=>{
  const env={LIMIT:{limit:async()=>({success:true})}}
  const body=JSON.stringify({message:'test'})
  assert.equal((await submit(env,undefined,{method:'GET'})).status,405)
  assert.equal((await submit(env,body,{headers:{Origin:'https://other.example'}})).status,403)
  assert.equal((await submit(env,body,{headers:{'Content-Type':'text/plain'}})).status,415)
  assert.equal((await submit(env,"a".repeat(25001))).status,413)
  for(const value of ['null','{','{"message":7}','{"message":"  "}',JSON.stringify({message:'a'.repeat(4001)})]){
    assert.equal((await submit(env,value)).status,400)
  }
  assert.equal((await submit(env,body)).status,503)
  env.LIMIT.limit=async()=>({success:false})
  assert.equal((await submit(env,body)).status,429)
})
