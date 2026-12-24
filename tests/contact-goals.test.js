const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const path=require('node:path');
const src=name=>fs.readFileSync(path.join(__dirname,'..','assets',name),'utf8');

function harness(saved, pathname='/blog/index.html', fourPaws=false) {
  const calls=[], documentEvents={}, windowEvents={}, controls={};
  let stored=saved, reloads=0, scripts=0;
  let ctx;
  const host={insertBefore(){},insertAdjacentElement(){}};
  function control(id) {
    return controls[id] ||= {addEventListener(type,cb){this[type]=cb;},
      classList:{add(){},remove(){}},hasAttribute(){return false;},parentNode:host,
      focus(){},scrollIntoView(){}};
  }
  const doc={
    currentScript:{dataset:{metrikaCounter:'103646147'}},
    getElementById(id){return ['cookieBanner','cookieAccept','cookieReject','openCookiePrefs'].includes(id)?control(id):null;},
    head:{appendChild(){scripts++;}},
    createElement(){return {};},createComment(){return {};},scripts:[],
    getElementsByTagName(){return [{parentNode:{insertBefore(){scripts++;}}}];},
    querySelector(){return null;},addEventListener(type,cb){(documentEvents[type]||=[]).push(cb);},
    referrer:''
  };
  const location={pathname,origin:'https://yanaprobeg.ru',href:'https://yanaprobeg.ru'+pathname+'?private=do-not-send',search:'?private=do-not-send',reload(){reloads++;}};
  const window={location,addEventListener(type,cb){(windowEvents[type]||=[]).push(cb);},
    setTimeout(){return 1;},clearTimeout(){},matchMedia(){return {matches:false,addEventListener(){}};}};
  window.ym=(...args)=>calls.push(JSON.parse(JSON.stringify(args)));
  const localStorage={getItem(){return stored;},setItem(k,v){stored=v;}};
  ctx=vm.createContext({window,document:doc,location,localStorage,URL,URLSearchParams,setTimeout:window.setTimeout,clearTimeout:window.clearTimeout,Date});
  vm.runInContext(src(fourPaws?'4-lapy/app.js':'consent.js'),ctx);
  vm.runInContext(src('contact-goals.js'),ctx);
  function link(href,category,sectionID){
    return {getAttribute(){return href;},closest(s){
      if(s==='a[href]')return this;
      if(category&&s.split(',').map(x=>x.trim()).includes(category))return {id:sectionID};
      if(s==='section[id]'&&sectionID)return {id:sectionID};
      return null;
    }};
  }
  function click(a,prevented=false){for(const cb of documentEvents.click||[])cb({target:a,defaultPrevented:prevented});}
  return {calls,goals:()=>calls.filter(x=>x[1]==='reachGoal'),click,link,accept:()=>controls.cookieAccept.click(),reject:()=>controls.cookieReject.click(),
    revoke:()=>{for(const cb of windowEvents.storage||[])cb({key:'probeg-consent',newValue:'reject'});},window,scripts:()=>scripts,reloads:()=>reloads};
}
for(const fourPaws of [false,true]){
  const label=fourPaws?'Four Paws':'Common';
  test(label+' consent required, accept then separate goals and no personal params',()=>{
    const h=harness(null,fourPaws?'/4-lapy/index.html':'/index.html',fourPaws);
    const vk=h.link('https://vk.com/probeg_simf','nav'), phone=h.link('tel:+79789470624','footer');
    h.click(vk);h.click(phone);assert.equal(h.goals().length,0);assert.equal(h.scripts(),0);
    h.accept();h.click(vk);h.click(phone);assert.equal(h.scripts(),1);
    assert.deepEqual(h.goals(),[
      [103646147,'reachGoal','contact_vk_click',{page_path:fourPaws?'/4-lapy/':'/',placement:'navigation'}],
      [103646147,'reachGoal','contact_phone_click',{page_path:fourPaws?'/4-lapy/':'/',placement:'footer'}]
    ]);
    h.reject();h.click(vk);assert.equal(h.goals().length,2);assert.equal(h.reloads(),1);
  });
  test(label+' stored rejection and revocation suppress events',()=>{
    const denied=harness('reject','/blog/',fourPaws);denied.click(denied.link('tel:+79789470624','nav'));assert.equal(denied.goals().length,0);
    const allowed=harness('accept','/blog/',fourPaws);allowed.click(allowed.link('tel:+79789470624','nav'));allowed.revoke();allowed.click(allowed.link('tel:+79789470624','nav'));assert.equal(allowed.goals().length,1);
  });
}
test('non-contact links, spoofed domain and cancelled default are not counted',()=>{
 const h=harness('accept','/blog/');
 for(const url of ['https://vk.com/privacy','https://vk.com/other_account','https://vk.com.evil.example/a','https://example.com/vk.com','/blog.html','mailto:public@example.com','javascript:void(0)'])h.click(h.link(url,'nav'));
 h.click(h.link('https://vk.com/probeg_simf','dialog'),true);assert.equal(h.goals().length,0);
});
test('booking copy flow counts once, direct fallback counts separately',()=>{
 const h=harness('accept','/trener-po-begu/');
 const a=h.link('https://vk.com/probeg_simf','dialog');
 h.click(a,true);h.window.probegTrackContact(a,'booking_dialog');assert.equal(h.goals().length,1);
 h.click(a);assert.deepEqual(h.goals().map(g=>g.slice(2)),[
  ['contact_vk_click',{page_path:'/trener-po-begu/',placement:'booking_dialog'}],
  ['contact_vk_click',{page_path:'/trener-po-begu/',placement:'booking_dialog'}]]);
});
test('placements distinguish mobile menu, schedule, floating and content',()=>{
 const h=harness('accept','/blog');
 const cases=[['.mobile-menu',undefined,'mobile_menu'],[null,'schedule','schedule'],['#floatCta',undefined,'floating'],[null,undefined,'content']];
 for(const [selector,section,expected] of cases){
   h.click(h.link('tel:+79789470624',selector,section));
   assert.deepEqual(h.goals().at(-1)[3],{page_path:'/blog/',placement:expected});
 }
});
