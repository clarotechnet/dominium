/* Visible-only, non-overlapping polling. No network logic in the scheduler. */
(function(root,factory){
  const api=factory();
  if(typeof module==="object"&&module.exports)module.exports=api;
  if(root)root.DominiumCloseLivePoll=api;
})(typeof window!=="undefined"?window:null,function(){
  "use strict";
  function create({active,load,notify=()=>{},delay=5000,setTimer=setTimeout,clearTimer=clearTimeout}){
    let timer=null,busy=false,epoch=0,queued=false;
    function clear(){if(timer!==null){clearTimer(timer);timer=null;}}
    function stop(){clear();epoch++;queued=false;notify();}
    function refresh(){
      clear();
      if(!active()){stop();return;}
      if(busy){queued=true;return;}
      busy=true;
      const token=epoch;
      const current=()=>active()&&token===epoch;
      notify();
      Promise.resolve().then(()=>current()?load(current):undefined).catch(()=>{}).finally(()=>{
        busy=false;
        if(!active()){stop();return;}
        if(queued){queued=false;refresh();return;}
        timer=setTimer(()=>{timer=null;refresh();},delay);
        notify();
      });
    }
    return Object.freeze({refresh,stop,sync:()=>active()?refresh():stop(),busy:()=>busy});
  }
  return Object.freeze({create});
});
