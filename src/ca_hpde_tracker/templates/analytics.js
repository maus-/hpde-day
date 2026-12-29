// Cookie-free visit counting through GoatCounter's pixel endpoint: one page view
// per load, plus two named clicks. No external script, so the page's content
// policy only has to allow images from the counter's host.
(()=>{
const endpoint=document.currentScript.dataset.count;
// A copy opened from disk or a development server is not a visit.
if(!endpoint||!/^https?:$/.test(location.protocol)||/^(localhost|127\.|\[::1\]$)/.test(location.hostname))return;
function count(path,title,event){
  const q=new URLSearchParams({p:path,t:title,s:String(screen.width)});
  if(event)q.set('e','true');
  else{if(document.referrer)q.set('r',document.referrer);if(location.search)q.set('q',location.search);}
  // The counter discards automated browsers itself when told about them.
  if(navigator.webdriver)q.set('b','153');
  q.set('rnd',Math.random().toString(36).slice(2,7));
  new Image().src=endpoint+'?'+q;
}
function view(){count(location.pathname,document.title,false);}
// A page loaded in a background tab counts once it is first looked at.
if(document.visibilityState==='hidden')document.addEventListener('visibilitychange',function seen(){if(document.visibilityState==='hidden')return;document.removeEventListener('visibilitychange',seen);view();});
else view();
function registerClick(event){const a=event.target.closest&&event.target.closest('a.register');if(a)count('register/'+(a.dataset.organizer||'unknown'),'Register: '+(a.dataset.organizer||'unknown'),true);}
document.addEventListener('click',registerClick);
// Middle-click opens the link in a tab without a click event.
document.addEventListener('auxclick',event=>{if(event.button===1)registerClick(event);});
document.getElementById('download-ics').addEventListener('click',()=>count('calendar-download','Calendar download',true));
})();
