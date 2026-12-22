(() => {
  const body = document.body;
  const controls = document.querySelector('.seasonal-motion-controls');
  if (!controls) return;
  const policy = body.dataset.motionPolicy;
  const motion = window.matchMedia('(prefers-reduced-motion: reduce)');
  let paused = false;
  try { paused = localStorage.getItem('microcom-seasonal-paused') === '1'; } catch (_) {}
  const pauseButton = controls.querySelector('.seasonal-motion-pause');
  const status = controls.querySelector('.seasonal-motion-status');
  window.seasonalFullMotion = () => policy !== 'disabled' && !paused && (policy === 'enabled' || !motion.matches);
  function refresh() {
    const full = window.seasonalFullMotion();
    body.classList.toggle('seasonal-motion-off', policy === 'disabled' || paused);
    body.classList.toggle('seasonal-motion-full', full && motion.matches);
    body.classList.remove('seasonal-motion-gentle');
    pauseButton.textContent = paused ? controls.dataset.resume : controls.dataset.pause;
    pauseButton.setAttribute('aria-pressed', String(paused));
    controls.hidden = policy === 'disabled';
    document.dispatchEvent(new Event('seasonal:motionchange'));
  }
  pauseButton.addEventListener('click', () => { paused = !paused; try { localStorage.setItem('microcom-seasonal-paused', paused ? '1' : '0'); } catch (_) {} refresh(); status.textContent = paused ? controls.dataset.paused : controls.dataset.running; });
  if (motion.addEventListener) motion.addEventListener('change', refresh); else motion.addListener(refresh);
  refresh();
})();

(() => {
  function syncParticles() {
    document.querySelectorAll('.seasonal-particles').forEach((area) => {
      if (!window.seasonalFullMotion()) { area.replaceChildren(); return; }
      if (area.childElementCount) return;
      const count = area.closest('.seasonal-welcome') ? 12 : (document.body.classList.contains('seasonal--christmas') ? 56 : 30);
      for (let i = 0; i < count; i++) {
        const particle = document.createElement('i'); particle.className = 'seasonal-particle';
        particle.style.setProperty('--x', `${(i * 37) % 100}%`);
        particle.style.setProperty('--size', `${3 + i % 4}px`);
        particle.style.setProperty('--duration', `${8 + i % 9}s`);
        particle.style.setProperty('--delay', `${-(i % 13)}s`);
        area.appendChild(particle);
      }
    });
    if (!window.seasonalFullMotion()) return;
    const welcome = document.querySelector('.seasonal--new_year .seasonal-welcome');
    if (welcome && welcome.dataset.celebrated === 'false' && !welcome.dataset.claiming) {
      const token = document.querySelector('.gift-token [name=csrfmiddlewaretoken]');
      if (!token) return;
      welcome.dataset.claiming = 'true';
      fetch(welcome.dataset.celebrationUrl, {method:'POST', headers:{'X-CSRFToken':token.value}, credentials:'same-origin'})
        .then(response => response.ok ? response.json() : Promise.reject())
        .then(result => {
          welcome.dataset.celebrated = 'true';
          if (!result.celebrate || !window.seasonalFullMotion()) return;
          for (let i=0; i<24; i++) { const piece=document.createElement('i'); piece.className='seasonal-confetti'; piece.style.setProperty('--x',`${(i*37)%100}%`); piece.style.setProperty('--delay',`${(i%8)*0.12}s`); welcome.appendChild(piece); piece.addEventListener('animationend',()=>piece.remove(),{once:true}); }
        }).catch(() => { delete welcome.dataset.claiming; });
    }
  }
  document.addEventListener('seasonal:motionchange', syncParticles);
  syncParticles();
})();

(() => {
  const widget = document.querySelector('.gift-widget');
  if (!widget) return;
  const button = widget.querySelector('.gift-trigger'), dialog = widget.querySelector('dialog');
  const close = dialog.querySelector('.gift-close');
  button.addEventListener('click', async () => {
    button.classList.add('gift-trigger--opening');
    const token = widget.querySelector('[name=csrfmiddlewaretoken]').value;
    try {
      const response = await fetch(widget.dataset.openUrl, {method:'POST', headers:{'X-CSRFToken':token}, credentials:'same-origin'});
      if (response.ok) { widget.dataset.opened = 'true'; button.classList.add('gift-trigger--opened'); }
    } catch (_) {}
    if (window.seasonalFullMotion()) await new Promise(resolve => setTimeout(resolve, 650));
    button.classList.remove('gift-trigger--opening');
    dialog.showModal(); close.focus();
    if (window.seasonalFullMotion()) {
      const area = dialog.querySelector('.gift-sparkles'); area.replaceChildren();
      for (let i=0; i<20; i++) { const el=document.createElement('i'); el.style.setProperty('--x', `${i*5}%`); el.style.setProperty('--delay', `${(i%6)*.1}s`); area.appendChild(el); el.addEventListener('animationend', () => el.remove(), {once:true}); }
    }
  });
  close.addEventListener('click', () => dialog.close());
  dialog.addEventListener('close', () => button.focus());
})();

(() => {
  document.querySelectorAll('.christmas-fairy-lights').forEach((strand) => {
    for (let i=0; i<22; i++) { const light=document.createElement('i'); light.style.setProperty('--n',i); strand.appendChild(light); }
  });
})();

(() => {
  document.querySelectorAll('.christmas-motion').forEach((scene) => {
    for (let side=0; side<2; side++) {
      for (let i=0; i<20; i++) {
        const bulb=document.createElement('i'); bulb.className='tree-light';
        const x=2+((i*37)%11); bulb.style.setProperty('--x', `${side ? 100-x : x}%`);
        bulb.style.setProperty('--y', `${23+(i*17)%57}%`); bulb.style.setProperty('--d', `${-(i%10)*.27}s`); scene.appendChild(bulb);
      }
      const lantern=document.createElement('i'); lantern.className='lantern-glow'; lantern.style.setProperty('--x',side?'95%':'5%'); lantern.style.setProperty('--d',side?'-1.2s':'0s'); scene.appendChild(lantern);
    }
  });
})();


/* Launches and bursts are decorative, bounded, and stop when motion is paused. */
(() => {
  const canvas=document.querySelector('.new-year-fireworks');
  if (!canvas) return;
  const ctx=canvas.getContext('2d'); if (!ctx) return;
  const app=document.body.classList.contains('seasonal-app');
  let width=0,height=0,frame=0,last=0,next=0,rockets=[],sparks=[];
  function resize() { const r=canvas.getBoundingClientRect(), ratio=Math.min(window.devicePixelRatio||1,1.5); width=r.width;height=r.height;canvas.width=Math.ceil(width*ratio);canvas.height=Math.ceil(height*ratio);ctx.setTransform(ratio,0,0,ratio,0,0); }
  function launch() {
    const side=Math.random()<.5, x=width*(side ? .035+Math.random()*.055 : .91+Math.random()*.055);
    rockets.push({x, y:height*.92, start:height*.92, target:height*(.15+Math.random()*.23), progress:0, duration:1.25+Math.random()*.55, trail:[]});
  }
  function explode(rocket) {
    const count=58+Math.floor(Math.random()*24), scale=.75+Math.random()*.55;
    for(let i=0;i<count;i++){const angle=Math.PI*2*i/count, speed=(75+Math.random()*140)*scale; sparks.push({x:rocket.x,y:rocket.target,vx:Math.cos(angle)*speed,vy:Math.sin(angle)*speed,life:1,fade:.38+Math.random()*.2,trail:[]});}
    if(sparks.length>250)sparks=sparks.slice(-250);
  }
  function draw(now) {
    frame=0; if(!window.seasonalFullMotion()||document.hidden){ctx.clearRect(0,0,width,height);return;}
    if(now-last<32){frame=requestAnimationFrame(draw);return;} const dt=Math.min((now-last)/1000||.033,.05);last=now;ctx.clearRect(0,0,width,height);
    if(now>next){launch();next=now+2300+Math.random()*1000;}
    for(const rocket of rockets){
      rocket.progress=Math.min(1,rocket.progress+dt/rocket.duration); const t=1-Math.pow(1-rocket.progress,1.4);rocket.y=rocket.start+(rocket.target-rocket.start)*t;rocket.trail.unshift([rocket.x,rocket.y]);rocket.trail.length=Math.min(rocket.trail.length,12);
      for(let j=1;j<rocket.trail.length;j++){ctx.beginPath();ctx.moveTo(...rocket.trail[j-1]);ctx.lineTo(...rocket.trail[j]);ctx.strokeStyle=`rgba(255,220,155,${.7*(1-j/rocket.trail.length)})`;ctx.lineWidth=2;ctx.stroke();}
      if(rocket.progress>=1)explode(rocket);
    }
    rockets=rockets.filter(r=>r.progress<1);
    for(const spark of sparks){
      spark.trail.unshift([spark.x,spark.y]);spark.trail.length=Math.min(spark.trail.length,5);spark.x+=spark.vx*dt;spark.y+=spark.vy*dt;spark.vx*=Math.pow(.58,dt);spark.vy=spark.vy*Math.pow(.58,dt)+40*dt;spark.life-=spark.fade*dt;
      for(let j=1;j<spark.trail.length;j++){ctx.beginPath();ctx.moveTo(...spark.trail[j-1]);ctx.lineTo(...spark.trail[j]);ctx.strokeStyle=`rgba(255,210,125,${Math.max(0,spark.life)*.8*(1-j/spark.trail.length)})`;ctx.lineWidth=1.7;ctx.stroke();}
      ctx.beginPath();ctx.arc(spark.x,spark.y,1.4,0,Math.PI*2);ctx.fillStyle=`rgba(255,237,191,${Math.max(0,spark.life)*.8})`;ctx.fill();
    }
    sparks=sparks.filter(s=>s.life>0);frame=requestAnimationFrame(draw);
  }
  function sync(){if(window.seasonalFullMotion()&&!document.hidden){if(!frame){next=0;last=performance.now();frame=requestAnimationFrame(draw);}}else{if(frame)cancelAnimationFrame(frame);frame=0;rockets=[];sparks=[];ctx.clearRect(0,0,width,height);}}
  resize();window.addEventListener('resize',resize,{passive:true});document.addEventListener('visibilitychange',sync);document.addEventListener('seasonal:motionchange',sync);sync();
})();
