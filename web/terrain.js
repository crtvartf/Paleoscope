// Project the map in screen space. Mipmaps filter fine features near the horizon.
export function terrainRenderer(canvas){
  const gl=canvas.getContext('webgl2',{alpha:true,antialias:false})
  if(!gl)return null
  const program=gl.createProgram()
  function shader(type,source){
    const part=gl.createShader(type)
    gl.shaderSource(part,'#version 300 es\n'+source)
    gl.compileShader(part)
    if(!gl.getShaderParameter(part,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(part))
    gl.attachShader(program,part)
    gl.deleteShader(part)
  }
  shader(gl.VERTEX_SHADER,`
    void main(){
      vec2 p=vec2(gl_VertexID==1?3.:-1.,gl_VertexID==2?3.:-1.);
      gl_Position=vec4(p,0.,1.);
    }`)
  shader(gl.FRAGMENT_SHADER,`
    precision highp float;
    uniform sampler2D earth, detail;
    uniform vec4 bounds;
    uniform vec4 view;
    uniform vec3 rotation;
    out vec4 pixel;
    void main(){
      vec2 p=(gl_FragCoord.xy*view.xy-view.zw);
      float d=1.-dot(p,p);
      float z=sqrt(max(d,0.));
      float u=atan(p.x,z*rotation.x-p.y*rotation.y);
      float v=asin(clamp(p.y*rotation.x+z*rotation.y,-1.,1.));
      vec2 uv=vec2(.5+rotation.z+u/6.28318530718,.5-v/3.14159265359);
      // Longitude wraps by one turn behind the pole. Use the short gradient
      // across that seam and bound the footprint at the pole itself.
      vec2 dx=dFdx(uv),dy=dFdy(uv);
      dx.x=clamp(dx.x-round(dx.x),-.008,.008);
      dy.x=clamp(dy.x-round(dy.x),-.008,.008);
      vec3 color=textureGrad(earth,uv,dx,dy).rgb;
      if(bounds.z>0.){
        vec2 delta=uv-bounds.xy;
        delta.x-=floor(delta.x+.5);
        vec2 local=.5+delta*bounds.zw;
        vec3 sharp=texture(detail,local).rgb;
        vec2 margin=min(local,1.-local);
        color=mix(color,sharp,smoothstep(0.,.04,min(margin.x,margin.y)));
      }
      float edge=max(fwidth(d),.000001);
      float alpha=smoothstep(-.5*edge,.5*edge,d);
      color*=.72+.31*z+.11*p.y-.09*p.x;
      color+=vec3(95.,80.,65.)/255.*exp(-z*12.);
      pixel=vec4(color*alpha,alpha);
    }`)
  gl.linkProgram(program)
  if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(program))
  gl.useProgram(program)
  const view=gl.getUniformLocation(program,'view')
  const rotation=gl.getUniformLocation(program,'rotation')
  const bounds=gl.getUniformLocation(program,'bounds')
  gl.uniform1i(gl.getUniformLocation(program,'detail'),1)
  gl.activeTexture(gl.TEXTURE1)
  gl.bindTexture(gl.TEXTURE_2D,gl.createTexture())
  gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE)
  gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE)
  gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR)
  gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,1,1,0,gl.RGBA,gl.UNSIGNED_BYTE,null)
  gl.activeTexture(gl.TEXTURE0)
  gl.bindTexture(gl.TEXTURE_2D,gl.createTexture())
  gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE)
  gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR_MIPMAP_LINEAR)
  // Longitudes converge near the poles. Keep detail along the less compressed axis.
  const filter=gl.getExtension('EXT_texture_filter_anisotropic')
  if(filter)gl.texParameterf(gl.TEXTURE_2D,filter.TEXTURE_MAX_ANISOTROPY_EXT,Math.min(4,gl.getParameter(filter.MAX_TEXTURE_MAX_ANISOTROPY_EXT)))
  const draw=(w,h,cx,cy,r,lon,cos,sin)=>{
    gl.viewport(0,0,canvas.width,canvas.height)
    gl.uniform4f(view,w/canvas.width/r,h/canvas.height/r,cx/r,(h-cy)/r)
    gl.uniform3f(rotation,cos,sin,lon/360)
    gl.drawArrays(gl.TRIANGLES,0,3)
  }
  draw.upload=image=>{
    gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,image)
    gl.generateMipmap(gl.TEXTURE_2D)
  }
  draw.detail=patch=>{
    if(!patch){gl.uniform4f(bounds,0,0,0,0);return}
    gl.activeTexture(gl.TEXTURE1)
    gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,patch.image)
    gl.uniform4f(bounds,.5+patch.lon/360,.5-patch.lat/180,360/patch.width,180/patch.height)
    gl.activeTexture(gl.TEXTURE0)
  }
  return draw
}
