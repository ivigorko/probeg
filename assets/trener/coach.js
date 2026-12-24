const burger = document.getElementById('burger');
function toggleMenu(open) {
  document.body.classList.toggle('menu-open', open);
  burger.setAttribute('aria-expanded', String(open));
  document.querySelectorAll('main,footer').forEach(el => { el.inert = open; });
}
burger.addEventListener('click', () => toggleMenu(!document.body.classList.contains('menu-open')));
document.querySelectorAll('#mobileMenu a').forEach(a => a.addEventListener('click', () => toggleMenu(false)));
matchMedia('(max-width: 860px)').addEventListener('change', () => toggleMenu(false));
document.addEventListener('keydown', event => {
  if(event.key==='Escape' && document.body.classList.contains('menu-open')){
    toggleMenu(false);
    burger.focus({preventScroll:true});
  }
});

const notice = document.getElementById('cookieBanner');
if (notice && typeof ResizeObserver !== 'undefined') {
  new ResizeObserver(() => {
    document.documentElement.style.setProperty('--notice-height', notice.offsetHeight + 'px');
  }).observe(notice);
}


const progress=document.getElementById('progress');
function positionBar() {
 const h=document.documentElement;
 const total=Math.max(1,h.scrollHeight-h.clientHeight);
 progress.style.transform='scaleX('+Math.min(1,Math.max(0,h.scrollTop/total))+')';
}
addEventListener('scroll',positionBar,{passive:true});
addEventListener('resize',positionBar);
positionBar();
/* global gsap */
(() => {
  if(typeof gsap==='undefined'||typeof HTMLDialogElement==='undefined')return;
  const q = s=>document.querySelector(s), all=s=>Array.from(document.querySelectorAll(s));
  const root=q('#coach'), journey=q('#journey'), stage=q('#film-stage'), film=q('#film');
  const dialog=q('#join-form'),message=q('#message'),status=q('#status'), help=status.textContent;
  const purpose=q('#purpose'),when=q('#when');
  const scenes=[q('.opening'),q('.question'),q('#yana'),q('#stride'),q('#together')];
  const stops=[0,.95,2.1,3.35,4.52];
  const keys=all('.ruler button'),bar=q('.rail i'), menu=q('.nav');
  const imgs=Array.from({length:116},(_,i)=>'/assets/trener/run/'+String(i).padStart(3,'0')+'.webp');
  const reduce=matchMedia('(prefers-reduced-motion: reduce)');
  const landscape=matchMedia('(max-height:578px) and (orientation:landscape)');
  const clamp=x=>Math.max(0,Math.min(1,x));
  const ramp=(x,a,b)=>clamp((x-a)/(b-a));
  const frameAt=t=>Math.round((imgs.length-1)*ramp(t,0,1.85));
  const smooth=x=>x*x*(3-2*x);
  let frame=0,scene=-1,queued=false,height=1,stickyTop=79,pinned=false,selected=null;
  let startAt=0,finishAt=0,lastAt=0;
  // Подгружаем ближайшие кадры и меняем изображение после декодирования.
  const cache=new Map(), failures=new Set();
  let shown=0, inflight=0, direction=1;
  const touch=matchMedia('(pointer:coarse)');
  let velocity=0, lastMove=0, lastRequest=0;
  // Время передачи одного WebP (в среднем 53 КБ). Уточняем по реальным загрузкам.
  let transfer=0;
  // Сначала отдаём канал первому кадру. На ошибке тоже продолжаем загрузку.
  let posterReady=film.complete;
  if(!posterReady){
    function startBuffer(){
      posterReady=true;
      film.removeEventListener('load',startBuffer);
      film.removeEventListener('error',startBuffer);
      fillBuffer();
    }
    film.addEventListener('load',startBuffer);
    film.addEventListener('error',startBuffer);
  }
  film.dataset.frame='0';
  function showDecoded(){
    let best=shown;
    for(const [index,entry] of cache){
      if(!entry.ready||(index-frame)*direction>0)continue;
      if(Math.abs(frame-index)<Math.abs(frame-best))best=index;
    }
    if(best===shown)return;
    shown=best;
    film.src=imgs[best];
    film.dataset.frame=String(best);
  }
  function fillBuffer(){
    if(!pinned||!posterReady)return;
    const net=navigator.connection;
    const ahead=net?.saveData ? 1 : 4;
    const cost=transfer||Math.min(400,430/(net?.downlink||5));
    const latency=net?.rtt||75;
    const speed=velocity*direction;
    const now=performance.now();
    const stopped=touch.matches&&(!velocity||now-lastMove>=60);
    const fast=touch.matches&&!stopped&&!net?.saveData&&speed*cost>1.3;
    const slow=cost>100;
    const limit=fast ? (slow ? 2 : 4) : 5;
    const lead=fast ? Math.min(32,Math.round(speed*(latency+cost*(slow ? 1.15 : 2.8)))) : ahead;
    const target=stopped ? frameAt(destination) : frame;
    for(const [index,entry] of cache){
      if(entry.ready&&((index-target)*direction < -2||Math.abs(index-target)>lead))cache.delete(index);
    }
    // При быстром свайпе запрашиваем кадры на момент их ожидаемой готовности.
    if(fast&&inflight&&now-lastRequest<cost*(slow ? .95 : .53))return;
    const start=fast ? lead : 0;
    // После остановки не делим канал с соседями до показа точного кадра.
    const end=stopped&&target!==shown&&!failures.has(target) ? 0 : lead;
    for(let i=start;i<=end&&inflight<limit;i++){
      const index=Math.max(0,Math.min(imgs.length-1,target+direction*i));
      if(index<0||index>=imgs.length||index===shown||cache.has(index)||failures.has(index))continue;
      const pic=new Image();
      const entry={pic,ready:false};
      cache.set(index,entry);
      inflight++;
      pic.decoding='async';
      pic.fetchPriority=i===0||fast?'high':'low';
      const sent=performance.now();
      if(fast)lastRequest=sent;
      pic.src=imgs[index];
      pic.decode().then(()=>{
        const elapsed=performance.now()-sent;
        if(!net?.downlink&&elapsed>latency+20){
          const estimate=Math.min(400,elapsed/(fast ? limit : ahead));
          transfer=transfer ? transfer*.75+estimate*.25 : estimate;
        }
        entry.ready=true;
        if(pinned)showDecoded();
      }).catch(()=>{
        cache.delete(index);
        failures.add(index);
      }).finally(()=>{
        inflight--;
        if(pinned)fillBuffer();
        else cache.clear();
      });
    }
  }
  function paint(index){
    if(!pinned){
      cache.clear();
      frame=shown=0;
      film.dataset.frame='0';
      if(film.getAttribute('src')!==imgs[0])film.src=imgs[0];
      return;
    }
    if(index!==frame)direction=Math.sign(index-frame);
    frame=index;
    showDecoded();
    fillBuffer();
  }
  const stories=[
    {label:'С нуля',step:'Бег и шаг<br><em>по очереди</em>',example:'Попробуйте короткий отрезок лёгкого бега. Когда захочется передохнуть, перейдите на шаг. Яна посмотрит, как вы ставите стопу, и подскажет, что изменить на следующем отрезке.',
     question:'Как понять, что темп подходит?',pair:'Хватает сил<br><em>на разговор?</em>',talk:'Попробуйте ответить Яне целой фразой. Если приходится прерываться на вдох, сбавьте скорость. Так вы почувствуете, в каком темпе бежать легко.',
     after:'Обсудите с Яной, на каком отрезке стало тяжело и как часто вам удобно бегать. Так будет проще выбрать следующую тренировку.'},
    {label:'5 или 10 км',step:'Первые<br><em>метры</em>',example:'Расскажите, в какой момент обычно заканчиваются силы. Яна предложит начать чуть спокойнее и поможет сравнить ощущения на разных отрезках.',
     question:'Как распределить силы?',pair:'С запасом<br><em>на финиш</em>',talk:'Сравните, как вам дышалось в начале и в конце пробежки. Вместе с Яной решите, с какой скоростью начинать дистанцию и когда прибавлять.',
     after:'Назовите дату забега. Яна поможет понять, как сочетать лёгкие пробежки, быстрые отрезки и отдых перед стартом.'},
    {label:'Полумарафон',step:'Знакомый<br><em>темп</em>',example:'Начните так, как обычно начинаете длительную пробежку. Яна посмотрит на технику и спросит, какой темп вы можете держать без остановок.',
     question:'Как подготовиться к 21,1 км?',pair:'От недели<br><em>к неделе</em>',talk:'Сколько вы уже бегаете за неделю? Какая пробежка была самой длинной? По этим ответам и ощущениям на тренировке Яна поможет выбрать нагрузку для подготовки к старту.',
     after:'Обсудите с Яной дату полумарафона и график на неделю. Согласуйте, когда удобно делать длительную пробежку и сколько времени остаётся на восстановление.'},
    {label:'Марафон · 42,2 км',step:'Ваши<br><em>42,2 км</em>',example:'На пробной Яна посмотрит, как вы бежите в привычном темпе. Расскажите, сколько километров набираете за неделю и как прошла последняя длительная пробежка.',
     question:'Как строится подготовка к марафону?',pair:'Подготовка<br><em>к марафону</em>',talk:'Выберите с Яной день для длительной пробежки. Обсудите, когда работать над скоростью, как контролировать темп по пульсу и где оставить время на восстановление.',
     after:'Покажите Яне записи последних пробежек и назовите дату марафона. Вместе решите, какие занятия с группой подойдут для вашей подготовки.'}
  ];
  function choose(i){
    const s=stories[i];
    q('#concern').innerHTML=['А если я<br><em>отстану?</em>','Как сберечь<br><em>силы?</em>','Хватит сил<br><em>на 21,1 км?</em>','Готовы<br><em>к 42,2 км?</em>'][i];
    q('#reassure').textContent=['На открытой пробежке темп подбирают под группу. Если понадобится передышка, можно перейти на шаг.','Первые километры часто даются легко. Расскажите Яне, на каком отрезке становится трудно держать темп.','Расскажите Яне о самой длинной пробежке и о том, когда планируете выйти на старт.','Назовите дату марафона и вспомните, сколько вы бегали в последние недели. С этого начнётся разговор о подготовке.'][i];
    all('[data-choice]').forEach((el,k)=>el.setAttribute('aria-pressed',String(k===selected)));
    all('.focus-goal').forEach(el=>el.textContent=s.label);
    q('#stride-heading').innerHTML=s.step;
    q('#step-idea').textContent=s.example;
    q('.next-part span').textContent=selected===null?'Как пройдёт тренировка':['Как начать бегать','Подготовка к 5 и 10 км','Подготовка к 21,1 км','Подготовка к 42,2 км'][i];
    q('#next-question').textContent=s.question;
    q('#team-name').innerHTML=s.pair;
    q('#team-idea').textContent=s.talk;
    q('#after-copy').textContent=s.after;
    measure();
  }
  all('[data-choice]').forEach((b,i)=>b.addEventListener('click',()=>{
    selected=i; choose(i);
  }));

  const movie=gsap.timeline({paused:true,defaults:{ease:'none'}});
  movie.fromTo('.meet .take img',{scale:1.05},{scale:1.001,duration:1.74},1.31)
    .fromTo('.meet .copy',{opacity:.75,y:12},{opacity:1,y:0,duration:.34,ease:'power2.out'},1.61)
    .to('.meet .copy',{y:-12,duration:.46},2.55)
    .fromTo('.feet .take img',{scale:1.08,xPercent:-1},{scale:1,xPercent:0,duration:1.68},2.48)
    .fromTo('.feet .copy',{opacity:.75,y:12},{opacity:1,y:0,duration:.38,ease:'power2.out'},2.84)
    .fromTo('.trail path',{strokeDashoffset:1000},{strokeDashoffset:0,duration:1.07,ease:'power1.inOut'},2.83)
    .fromTo('.pack .take img',{scale:1.055},{scale:1,duration:1.28},3.66)
    .fromTo('.pack .copy',{opacity:.75,y:12},{opacity:1,y:0,duration:.32,ease:'power2.out'},3.88)
    .to('.pack .take img',{yPercent:9,scale:1.06,duration:1},4.7);
  const fees=gsap.timeline({paused:true})
    .fromTo('.finish-head',{opacity:.4,y:12},{opacity:1,y:0,duration:.63,ease:'power1.out'},0)
    .fromTo('.cost>div',{opacity:.4,y:12},{opacity:1,y:0,duration:.51,stagger:.13,ease:'power1.out'},.1);
  const arrival=gsap.timeline({paused:true})
    .fromTo('#join .take img',{scale:1.08},{scale:1,duration:1,ease:'none'},0)
    .fromTo('.finish-line .copy',{y:12,opacity:.4},{y:0,opacity:1,duration:.44,ease:'power2.out'},.16);
  const lead=q('.lead');
  const crossings=[[1.365,1.965],[2.51,3.13],[3.635,4.285]];
  let waiting=0, easing=null, anchor=null;
  function place(el,x,y) {
    const hidden=Math.abs(x)>=100||Math.abs(y)>=100;
    el.style.visibility=hidden?'hidden':'visible';
    el.style.transform=hidden||(!x&&!y)?'none':'translate3d('+x+'%,'+y+'%,0)';
  }
  function show(t){
    const i=t<.51?0:t<1.665?1:t<2.82?2:t<3.96?3:4;
    mark(i);
    movie.time(Math.min(5.7,t));
    const a=100*smooth(ramp(t,1.365,1.965));
    const b=100*smooth(ramp(t,2.51,3.13));
    const c=100*smooth(ramp(t,3.635,4.285));
    place(lead,-a,0);
    place(scenes[2],100-a,-b);
    place(scenes[3],-c,100-b);
    place(scenes[4],100-c,0);
  }
  function compose(t){
    clearTimeout(waiting);
    if(easing){easing.kill();easing=null;}
    const band=crossings.find(([a,b])=>t>a&&t<b);
    if(!band){anchor=null; show(t);return;}
    const [a,b]=band;
    if(anchor&&anchor.band!==band)anchor=null;
    const pos=!anchor?t:t<=anchor.x?
      a+(anchor.y-a)*ramp(t,a,anchor.x):
      anchor.y+(b-anchor.y)*ramp(t,anchor.x,b);
    show(pos);
    if(pos===a||pos===b)return;
    waiting=setTimeout(()=>{
      if(!pinned)return;
      const end=pos<(a+b)/2?a:b;
      const point={x:t,y:pos,band};
      anchor=point;
      easing=gsap.to(point,{y:end,duration:.19+.26*Math.abs(end-pos),ease:'power2.out',onUpdate:()=>show(point.y)});
    },145);
  }
  function mark(i) {
    if(i===scene)return;
    if((i===0&&scene===1)||(i===1&&scene===0)){
      gsap.killTweensOf(scenes.slice(0,2));
      if(!reduce.matches)gsap.fromTo(scenes[i],{y:i===1?10:-10,opacity:.88},{opacity:1,y:0,duration:.2,ease:'power2.out',clearProps:'opacity,transform'});
    }
    scene=i;
    stage.dataset.scene=String(i);
    stage.classList.toggle('light',i===2);
    scenes.forEach((s,j)=>{s.inert=j!==i;});
    for(const b of keys) {
      if(Number(b.dataset.scene)===(i===1?0:i)) b.setAttribute('aria-current','step');
      else b.removeAttribute('aria-current');
    }
  }
  // Один и тот же кадр при возврате на ту же позицию. Плавно гасим отдельные деления колеса.
  let cursor=0,destination=0,raf=0,stamp=0;
  function endMotion(){
    cancelAnimationFrame(raf);
    raf=0;
    stamp=0;
  }
  function follow(now){
    raf=0;
    if(!pinned)return;
    const dt=stamp?Math.min(40,Math.max(1,now-stamp)):16.7;
    stamp=now;
    const gap=destination-cursor;
    const mag=Math.abs(gap);
    const step=Math.min(mag*(1-Math.exp(-dt/54)),dt*(.0011+.005*Math.max(0,mag-.13)));
    cursor+=Math.sign(gap)*step;
    if(Math.abs(destination-cursor)<.004){
      cursor=destination;
      velocity=0;
    }
    paint(frameAt(cursor));
    compose(cursor);
    if(cursor===destination){stamp=0;return;}
    raf=requestAnimationFrame(follow);
  }
  function track(t){
    if(t!==destination){
      const now=performance.now(),dt=now-lastMove;
      const rate=(t-destination)*(imgs.length-1)/(1.85*Math.max(8,dt));
      velocity=dt>120 ? 0 : velocity*rate<=0 ? rate : .7*velocity+.3*rate;
      lastMove=now;
    }
    destination=t;
    if(t>=1.97||cursor>2.05){
      endMotion();
      velocity=0;
      cursor=t;
      paint(frameAt(t));
      compose(t);
      return;
    }
    if(!raf)raf=requestAnimationFrame(follow);
  }
  let overlap=0;
  function draw(){
    queued=false;
    if(!pinned)return;
    const y=scrollY-startAt;
    // Пока шапка на экране, постепенно раскрываем фон под ней.
    const cover=Math.min(stickyTop,Math.max(0,Math.round(y)));
    if(cover!==overlap){
      overlap=cover;
      stage.style.setProperty('--overlap',cover+'px');
    }
    const t=Math.max(0,y/height);
    track(t);
    const prog=t<1.66? .015+.235*ramp(t,0,1.66):t<2.82?.25+.25*ramp(t,1.66,2.82):t<3.96?.5+.25*ramp(t,2.82,3.96):.75+.25*ramp(t,3.96,4.7);
    bar.style.transform='translate3d('+((prog-1)*100)+'%,0,0)';
    fees.progress(clamp((scrollY+innerHeight-finishAt)/(innerHeight*.63)));
    arrival.progress(clamp((scrollY+innerHeight-lastAt)/innerHeight));
  }
  function refresh(){if(!queued){queued=true;requestAnimationFrame(draw);}}
  function measure(){
    stickyTop=menu.offsetHeight;
    document.documentElement.style.setProperty('--bar',stickyTop+'px');
    const on=!reduce.matches&&!landscape.matches&&innerHeight>=548;
    root.classList.toggle('pinned',on);
    if(!on) {
      const wasPinned=pinned;
      pinned=false;
      if(wasPinned||scene<0){
        endMotion();
        destination=cursor=0;
        clearTimeout(waiting);
        if(easing)easing.kill();
        anchor=null;
        gsap.killTweensOf(scenes.slice(0,2));
        delete stage.dataset.scene;
        movie.time(0);
        [lead,...scenes.slice(2)].forEach(s=>{s.style.transform='';s.style.visibility='';});
        ['.opening','.question','.meet .copy','.feet .copy','.pack .copy','.meet .take img','.feet .take img','.pack .take img','.footage','.trail path'].forEach(s=>gsap.set(s,{clearProps:'transform,opacity,visibility,strokeDashoffset'}));
        scenes.forEach(el=>{el.inert=false;el.style.visibility='';});
        paint(0);fees.progress(1);arrival.progress(1);
      }
      scene=-1;
      return;
    }
    pinned=true;
    height=stage.offsetHeight;
    startAt=journey.getBoundingClientRect().top+scrollY-stickyTop;
    finishAt=q('#pricing').getBoundingClientRect().top+scrollY;
    lastAt=q('#join').getBoundingClientRect().top+scrollY;
    draw();
  }
  function go(i, behavior='smooth') {
    if(!pinned){scenes[i].scrollIntoView({block:'start',behavior:reduce.matches?'instant':behavior});return;}
    window.scrollTo({top:startAt+height*stops[i],behavior});
  }
  all('[data-scene]:not(#film-stage)').forEach(el=>el.addEventListener('click',()=>go(Number(el.dataset.scene))));
  all('a[href="#yana"]').forEach(a=>a.addEventListener('click',e=>{e.preventDefault();go(2);}));
  window.addEventListener('scroll',refresh,{passive:true});
  window.addEventListener('resize',measure);
  // В закреплённой анимации секции лежат друг над другом. Якорю нужна позиция сцены.
  function followHash(){
    if(location.hash==='#yana')go(2,'instant');
  }
  window.addEventListener('hashchange',followHash);
  window.addEventListener('load',()=>{
    measure();
    requestAnimationFrame(followHash);
  });
  reduce.addEventListener('change',measure);
  document.fonts.ready.then(measure);
  all('.queries details').forEach(el=>el.addEventListener('toggle',()=>{
    if(el.open&&!reduce.matches) gsap.fromTo(el.querySelector('p'),{opacity:0,y:-8},{opacity:1,y:0,duration:.32,overwrite:true});
    measure();
  }));
  measure();
  document.documentElement.classList.add('live');
  if(pinned)fillBuffer();
  // Все изменения черновика живут только в открытой вкладке.
  const link=q('#open-vk'), manual=q('#manual-vk'), fields=q('.form-fields');
  const topics=[
    'Помогите выбрать группу.',
    'Хочу начать бегать с нуля.',
    'Готовлюсь к забегу на 5 или 10 км.',
    'Моя цель — полумарафон на 21,1 км.',
    'Готовлюсь к марафону на 42,2 км.'
  ];
  const freeRun=when.querySelector('[value="free"]');
  const days={
    flex:'Когда и где можно встретиться?',
    wed:'Мне удобно в среду в 19:00. Где встречаемся?',
    fri:'Мне удобно в пятницу в 19:00. Где встречаемся?',
    free:freeRun.dataset.draft,
    sun:'Мне удобно в воскресенье в 09:00. Подойдёт ли мне длительная пробежка?'
  };
  const brief='Яна, здравствуйте! Хочу на пробную тренировку.';
  let lastParts=null, starts=[], previousText='', manualWarning=false, copying=false;
  function resetStatus(){
    status.textContent=manualWarning?'Ваш текст сохранён. Проверьте цель и день перед отправкой.':help;
    manual.hidden=true;
  }
  // Запоминаем границы исходных фраз, чтобы не менять совпадения в личном тексте.
  function rememberEdits(){
    const text=message.value;
    if(!lastParts||previousText===text)return;
    let left=0,oldEnd=previousText.length,newEnd=text.length;
    while(left<oldEnd&&left<newEnd&&previousText[left]===text[left])left++;
    while(oldEnd>left&&newEnd>left&&previousText[oldEnd-1]===text[newEnd-1]){
      oldEnd--;
      newEnd--;
    }
    starts=starts.map((start,i)=>{
      if(start<0||start+lastParts[i].length<=left)return start;
      if(start>=oldEnd)return start+newEnd-oldEnd;
      return -1;
    });
    previousText=text;
  }
  function draft(){
    rememberEdits();
    const day=when.querySelector('input:checked').value;
    const parts=[topics[purpose.selectedIndex],days[day]];
    let value=message.value;
    if(lastParts===null){
      starts=value ? [-1,-1] : [brief.length+1,brief.length+2+parts[0].length];
      if(!value)value=[brief,...parts].join(' ');
    }else{
      let shift=0;
      starts=starts.map((index,i)=>{
        if(index<0){
          if(lastParts[i]!==parts[i])manualWarning=true;
          return -1;
        }
        const start=index+shift;
        const end=start+lastParts[i].length;
        value=value.slice(0,start)+parts[i]+value.slice(end);
        shift+=parts[i].length-lastParts[i].length;
        return start;
      });
    }
    lastParts=parts;
    previousText=value;
    if(message.value!==value)message.value=value;
    resetStatus();
  }
  function launch(button){
    purpose.selectedIndex=selected===null?0:selected+1;
    if(button.hasAttribute('data-free-run')) freeRun.checked=true;
    if(button.hasAttribute('data-day')&&freeRun.checked) when.querySelector('[value="flex"]').checked=true;
    draft();
    dialog.showModal();
    if(typeof window.ym==='function'&&window.probegAnalyticsAllowed?.())window.ym(103646147,'reachGoal','coach_form_open');
    fields.scrollTop=0;
    message.scrollTop=0;
    if(button.hasAttribute('data-pick')||button.hasAttribute('data-day')){
      when.querySelector('input:checked').focus({preventScroll:true});
      if(when.getBoundingClientRect().bottom>fields.getBoundingClientRect().bottom)fields.scrollTop=when.offsetTop;
    }
    if(!reduce.matches)gsap.fromTo(dialog,{opacity:.65,y:10},{opacity:1,y:0,duration:.2,ease:'power2.out',overwrite:true});
  }
  purpose.addEventListener('change',()=>{
    selected=purpose.selectedIndex===0?null:purpose.selectedIndex-1;
    choose(selected===null?0:selected);
    draft();
  });
  when.addEventListener('change',draft);
  message.addEventListener('input',()=>{rememberEdits();manualWarning=false;resetStatus();});
  all('[data-book]').forEach(button=>button.addEventListener('click',()=>launch(button)));
  q('.close-book').addEventListener('click',()=>dialog.close());
  dialog.addEventListener('click',e=>{
    if(e.target!==dialog)return;
    const r=dialog.getBoundingClientRect();
    if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)dialog.close();
  });
  dialog.addEventListener('close',refresh);
  link.addEventListener('click',async e=>{
    e.preventDefault();
    if(copying)return;
    const text=message.value;
    if(!text.trim()){
      status.textContent='Добавьте текст сообщения.'; message.focus(); return;
    }
    copying=true;
    let copied=false;
    try{
      await navigator.clipboard.writeText(text);
      copied=true;
    } catch {
      if(dialog.open && message.value===text){
        message.focus(); message.select();
        try{copied=document.execCommand('copy');}catch{copied=false;}
      }
    } finally {copying=false;}
    if(!dialog.open || message.value!==text)return;
    manual.hidden=false;
    if(copied&&typeof window.ym==='function'&&window.probegAnalyticsAllowed?.())window.ym(103646147,'reachGoal','coach_draft_copied');
    if(copied){
      status.textContent='Текст скопирован. Вставьте его в чат и нажмите «Отправить».';
      window.open(link.href,'_blank','noopener,noreferrer');
      if(typeof window.probegTrackContact==='function')window.probegTrackContact(link,'booking_dialog');
      if(typeof window.ym==='function'&&window.probegAnalyticsAllowed?.())window.ym(103646147,'reachGoal','coach_vk_click');
    }else{
      status.textContent='Скопируйте выделенный текст вручную и откройте ВКонтакте.';
    }
  });
})();
document.addEventListener('click',event=>{
  if(event.defaultPrevented)return;
  const href=event.target.closest('a')?.getAttribute('href');
  if(!href||typeof window.ym!=='function'||!window.probegAnalyticsAllowed?.())return;
  if(href.startsWith('tel:'))window.ym(103646147,'reachGoal','coach_phone_click');
  if(href.startsWith('https://vk.com/'))window.ym(103646147,'reachGoal','coach_vk_click');
});
