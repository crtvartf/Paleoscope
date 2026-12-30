const failure=status=>Response.json({ok:false},{status})

export default {
  async fetch(request,env){
    const url=new URL(request.url)
    if(url.pathname!=='/api/feedback')return env.ASSETS.fetch(request)
    if(request.method!=='POST')return failure(405)
    const headers=request.headers
    if(headers.get('Origin')!==url.origin)return failure(403)
    if(headers.get('Content-Type')?.split(';')[0]!=='application/json')return failure(415)
    // Browser JSON submissions have a known length. Bound the body before parsing.
    if(!headers.has('Content-Length'))return failure(411)
    if(Number(headers.get('Content-Length'))>25000)return failure(413)
    const data=await request.json().catch(()=>null)
    const message=typeof data?.message==='string'?data.message.trim():''
    if(!message||message.length>4000)return failure(400)
    try{
      const {success}=await env.LIMIT.limit({key:headers.get('CF-Connecting-IP')||'unknown'})
      if(!success)return failure(429)
      await env.FEEDBACK.put(new Date().toISOString()+'-'+crypto.randomUUID(),message,{expirationTtl:30*86400})
      return Response.json({ok:true})
    }catch{
      return failure(503)
    }
  }
}
