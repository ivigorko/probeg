(() => {
  "use strict";
  const root = document.documentElement;
  const single = query => document.querySelector(query);
  const items = query => Array.from(document.querySelectorAll(query));
  const chapters = items(".chapter");


  const pictures = items(".poster");
  const rail = single(".meter");
  const ruler = single(".ruler");
  const counter = single(".count b");
  const reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
  const wide = window.matchMedia("(min-width:861px) and (min-height:561px)");
  const narrow = matchMedia("(max-width:860px)");
  const nav = single(".nav");


  const fixed = n => Number(n.toFixed(2));
  const clamp = x => Math.min(1, Math.max(0, x));
  const mix = (a,b,t) => a+(b-a)*t;
  function smooth(start,end,value) {
    const t = clamp((value-start)/(end-start));
    return t*t*(3-2*t);
  }
  const transition = (a,b,c,t,u) => mix(mix(a,b,t),c,u);
  const attr = (node,key,value) => node.setAttribute(key, value);
  const fade = (node,alpha) => attr(node,"opacity",fixed(alpha));
  const circle = (node,x,y,r) => {
    attr(node, "cx",fixed(x));
    attr(node, "cy",fixed(y));
    attr(node, "r",fixed(r));
  };

  // В каждом столбце заданы центр и радиус точки в одном из трёх сюжетов.
  const discs = [
    [[85,184,9], [203,342,105], [218,241,126]],
    [[698,386,10], [543,345,102], [514,227,128]],
    [[369,344,261], [369,234,143], [369,428,170]]
  ];
  const stars = [
    [[647,103,1.08],[623,184,.85],[593,434,1.15]],
    [[697,145,.49],[645,218,.47],[635,464,.58]],
    [[126,615,.78],[86,477,.76],[102,470,.92]],
    [[49,134,.8],[534,102,.87],[90,108,.74]],
    [[51,165,.32],[565,77,.36],[134,77,.38]]
  ];
  const tau = 2*Math.PI;
  const beads = Array.from({length:60},(_,i) => {
    const a = i*tau/60 - Math.PI/2;
    const k = [2,1,0][Math.floor(i/20)];
    const j = i%20;
    const b = (-1.12 + j*.078 + [0.19,.1,-.12][k])*Math.PI;
    const c = ([-1.2,-.78,.01][k]+j*.063)*Math.PI;
    const [,tree,person]=discs[k];
    const big = i%5===0;
    return {
      start:[369+298*Math.cos(a),344+298*Math.sin(a),big ? 7.3 : 2.85],
      tree:[tree[0]+(tree[2]+26)*Math.cos(b),tree[1]+(tree[2]+26)*Math.sin(b),big ? 6.6 : 3.2],
      person:[person[0]+(person[2]+31)*Math.cos(c),person[1]+(person[2]+31)*Math.sin(c),big ? 6.5 : 3.4],
      phase: .5+.5*Math.sin(i*.47)
    };
  });

  // Все координаты зависят только от положения страницы, без инерции и таймеров.
  const scenes = pictures.map(svg => {
    const layers = Object.fromEntries(Array.from(svg.querySelectorAll("[data-layer]"),g=>[g.dataset.layer,g]));
    const lines = Array.from(layers.strokes.children);
    const points = Array.from(layers.dots.children);
    const disks = Array.from(layers.discs.children);
    const glints = Array.from(layers.stars.children);
    let previous = -1;
    let previousMode = false;
    return (value, mobileTransition = false) => {
      const p = Math.round(value*10000)/10000;
      if (p===previous && mobileTransition===previousMode) return;
      previous = p;
      previousMode = mobileTransition;
      const t = smooth(.06,.84,p);
      const u = smooth(1.09,1.85,p);
      const at = (a,b,c) => fixed(transition(a,b,c,t,u));
      const spring = Math.sin(t*Math.PI)-Math.sin(u*Math.PI);
      const leave = smooth(.07,.55,p);
      fade(layers.runner,1-smooth(.19,mobileTransition ? .83 : .52,p));
      fade(layers.flutter, Math.abs(spring)*.98);
      attr(layers.runner,"transform","translate("+fixed(leave*196)+" "+fixed(-46*leave-22*Math.sin(leave*Math.PI))+")");
      fade(layers.lines,1-smooth(.13,.5,p));
      attr(layers.lines,"transform","translate("+fixed(-leave*98)+" "+fixed(leave*11)+")");
      fade(layers.grove,smooth(mobileTransition ? .3 : .58,.84,p) *
        (1-smooth(1.05,mobileTransition ? 1.76 : 1.39,p)));
      fade(layers.faces,smooth(mobileTransition ? 1.28 : 1.64,1.9,p));
      disks.forEach((disk,i) => {
        const [a,b,c] = discs[i];
        circle(disk,at(a[0],b[0],c[0]),at(a[1],b[1],c[1])-spring*(i-1)*23,at(a[2],b[2],c[2]));
      });
      glints.forEach((glint,i) => {
        const [a,b,c] = stars[i];
        const angle = fixed([-7,8,7,-9,4][i]+105*t+103*u);
        attr(glint,"transform","translate("+at(a[0],b[0],c[0])+" "+at(a[1],b[1],c[1])+") rotate("+angle+") scale("+at(a[2],b[2],c[2])+")");
      });
      points.forEach((point,i) => {
        const {start:a,tree:b,person:c,phase} = beads[i];
        const shift = .16*phase;
        const v = smooth(shift,.73+shift,p);
        const w = smooth(1+shift,1.73+shift,p);
        const sway = Math.sin(v*Math.PI)+Math.sin(w*Math.PI);
        const x = transition(a[0],b[0],c[0],v,w) + sway*67*Math.cos(i*.18);
        const y = transition(a[1],b[1],c[1],v,w) + sway*65*Math.sin(i*.27);
        circle(point,x,y,transition(a[2],b[2],c[2],v,w)+sway*1.7);
      });
      lines.forEach((line,i) => {
        const d = i*13;
        const z = 34*Math.sin(6.28*p + i*.27)*Math.sin(Math.PI*p);
        const xy = [
          at(10,48,9),at(565+d,519+d,357+d),
          at(217,276,195),at(466+d,659+d,483+d)+z,
          at(527,507,509),at(590+d,466+d,238+d)-z,
          at(935,705,732),at(374+d,509+d,328+d)
        ];
        attr(line,"d","M"+xy.slice(0,2).join(" ")+" C"+xy.slice(2).map(fixed).join(" "));
      });
      attr(layers.strokes,"stroke-dashoffset",fixed(-575*p));
    };
  });

  let quiet = reduced.matches;
  let sticky = false;
  let mobile = false;
  let frame = 0;
  let current = -1;
  let stops = [];
  let header = 0;
  const indexAt = y => y<=stops[1] ? clamp((y-stops[0])/(stops[1]-stops[0])) :
    1+clamp((y-stops[1])/(stops[2]-stops[1]));
  function paint() {
    frame = 0;
    const y = window.scrollY;
    const p = indexAt(y);
    const active = Math.round(p);
    if(active!==current) {
      current = active;
      counter.textContent = "0"+(active+1);
    }
    if(quiet) return;
    if(mobile) {
      // Each transition takes place while its illustration is in view.
      const bounds = chapters.slice(0,2).map(chapter => chapter.querySelector(".stage").getBoundingClientRect());
      bounds.forEach(({top,height},i) => {
        if(height>0) {
          const center = top+height*.5;
          const progress = 1-smooth(header+height*.65,header+height*1.35,center);
          scenes[i](i+progress,true);
        }
      });
    } else if(sticky) {
      scenes[0](p);
      ruler.style.setProperty("--progress",fixed(50*p)+"%");
    } else {
      const bounds = pictures.map(svg => svg.getBoundingClientRect());
      bounds.forEach(({top,height},i) => {
        const phase = (top+height*.5-header)/(innerHeight-header);
        const enter = i===0 ? 0 : .56*smooth(.84,1.48,phase);
        const exit = i===2 ? 0 : .72*(1-smooth(-.52,.46,phase));
        scenes[i](i-enter+exit);
      });
    }
  }
  function queue() {
    if(!frame) frame = requestAnimationFrame(paint);
  }
  function measure() {
    header = getComputedStyle(nav).position==="sticky" ? nav.offsetHeight : 0;
    if(narrow.matches) root.style.setProperty("--mobile-header", header+"px");
    stops = chapters.map(section=>section.getBoundingClientRect().top + scrollY - header);
    queue();
  }
  function configure() {
    quiet = reduced.matches;
    mobile = !quiet && narrow.matches;
    root.classList.toggle("mobile-story",mobile);
    sticky = !quiet && wide.matches;
    root.classList.toggle("quiet",quiet);
    root.classList.toggle("flow",sticky);
    rail.hidden = !sticky;
    scenes.forEach((scene,i)=>scene(i));
    measure();
  }
  for (const media of [reduced,wide,narrow]) {
    const handler = configure;
    if(media.addEventListener) media.addEventListener("change",handler);
    else media.addListener(handler);
  }
  window.addEventListener("scroll",queue,{passive:true});
  window.addEventListener("resize",measure);
  window.addEventListener("pageshow",measure);
  window.addEventListener("beforeprint",()=>{
    scenes.forEach((scene,i)=>scene(i));
  });
  window.addEventListener("afterprint",configure);
  if("ResizeObserver" in window){
    const observer = new ResizeObserver(measure);
    observer.observe(nav);
    chapters.forEach(section=>observer.observe(section));
  }
  configure();
  if(document.fonts) document.fonts.ready.then(measure);

  })();

const burger = document.getElementById('burger');
burger.setAttribute('aria-controls', 'mobileMenu');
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


const progress=document.getElementById("progress");
function progressUpdate(){progress.style.width=100*scrollY/Math.max(1,document.documentElement.scrollHeight-innerHeight)+"%"}
addEventListener("scroll",progressUpdate,{passive:true});
addEventListener("resize",progressUpdate);
progressUpdate();
