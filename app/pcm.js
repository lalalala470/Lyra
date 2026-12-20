// Only receives the authorized tab or local video audio track. Never opens any input device.
class PcmSlices extends AudioWorkletProcessor {
  constructor(){
    super();
    this.buf=new Int16Array(16000*6);
    this.n=0;this.silence=0;this.active=0;
  }
  process(inputs){
    const channels=inputs[0];
    if(!channels?.length)return true;
    for(let i=0;i<channels[0].length;i++){
      let sample=0;
      for(const ch of channels)sample+=ch[i];
      const x=Math.min(1,Math.max(-1,sample/channels.length));
      this.buf[this.n++]=x*32767;
      if(Math.abs(x)>.008){this.silence=0;this.active++}else this.silence++;
      if(this.n>=this.buf.length||(this.n>16000*3&&this.silence>5000)){
        if(this.active>1250){
          const out=this.buf.slice(0,this.n);
          this.port.postMessage(out.buffer,[out.buffer]);
        }
        const tail=this.silence>5000?0:6400;
        if(tail)this.buf.copyWithin(0,this.n-tail,this.n);
        this.n=tail;this.active=0;this.silence=0;
      }
    }
    return true;
  }
}
registerProcessor('lyra-pcm',PcmSlices);
