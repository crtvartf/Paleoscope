// Read a grayscale depth or ice PNG into one byte per pixel. Shared by the page and the grid worker.
// Strips of 256 rows keep a large grid from ever needing a full RGBA copy.
export function readGrid(image,canvas){
  const {width,height}=image
  canvas.width=width;canvas.height=256
  const ctx=canvas.getContext('2d',{willReadFrequently:true})
  const data=new Uint8Array(width*height).fill(255)
  for(let y=1;y<height-1;y+=256){
    const rows=Math.min(256,height-y-1)
    ctx.clearRect(0,0,width,256)
    ctx.drawImage(image,0,y,width,rows,0,0,width,rows)
    const rgba=ctx.getImageData(0,0,width,rows).data
    for(let j=0;j<rows;j++){
      const end=(j+1)*width-1
      // These PNGs are grayscale. A noisy canvas channel can create false 1 m contours.
      for(let i=j*width+1;i<end;i++){
        const k=4*i,r=rgba[k],g=rgba[k+1]
        data[y*width+i]=r===g?r:rgba[k+2]
      }
    }
  }
  canvas.width=0
  return {data,width,height}
}
