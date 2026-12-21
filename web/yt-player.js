// Isolated player bridge. Only playback state crosses into the atlas.
const args=new URLSearchParams(location.search)
const atlas=args.get('atlas')
const send=data=>{if(parent!==window)parent.postMessage(data,atlas)}
let player,clock,seekId=0
function report(){
  const state=player.getPlayerState()
  // An unstarted or buffering player can report zero over a saved deep link.
  const time=[0,1,2].includes(state)?player.getCurrentTime():null
  send({time,seekId,duration:player.getDuration(),playing:state===1,buffering:state===3})
}
window.onYouTubeIframeAPIReady=()=>{
  player=new YT.Player('player',{
    host:'https://www.youtube-nocookie.com',videoId:args.get('id'),width:'100%',height:'100%',
    playerVars:{playsinline:1,start:Number(args.get('start'))||0},
    events:{
      onReady(){send({ready:true});report()},
      onError(e){send({error:e.data})},
      onStateChange(e){
        clearInterval(clock)
        report()
        if(e.data===1)clock=setInterval(report,250)
      }
    }
  })
}
window.onmessage=e=>{
  if(e.source!==parent||e.origin!==atlas||!player?.seekTo)return
  const {seek,play}=e.data||{}
  if(Number.isFinite(seek)){seekId=e.data.seekId;player.seekTo(seek,true)}
  if(play===true)player.playVideo()
  if(play===false)player.pauseVideo()
}
