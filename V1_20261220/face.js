/* 本地姿态示意。左右按小熊自身区分，观察者看见的左侧是 X、W、S、U。 */
(() => {
  'use strict';
  const mounted = new WeakMap();
  let serial = 0;

  // 固定绒毛位置，避免更新角度时纹理闪烁。每层只生成一条复合路径。
  function pile(rx, ry, count, color, opacity, seed, edge = false) {
    const random = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
    let d = '';
    for (let i = 0; i < count; ++i) {
      const t = 2 * Math.PI * random();
      const r = edge ? 0.98 + random() * 0.025 : Math.sqrt(random()) * 0.97;
      const x = Math.round(rx * Math.cos(t) * r);
      const y = Math.round(ry * Math.sin(t) * r);
      const a = t + random() * 1.6 - 0.8;
      const u = Math.round(5 * Math.cos(a)), v = Math.round(5 * Math.sin(a));
      d += 'M' + x + ' ' + y + 'q' + (u - v) / 2 + ' ' + (u + v) / 2 + ' ' + u + ' ' + v;
    }
    return `<path d="${d}" fill="none" stroke="${color}" opacity="${opacity}" stroke-width="${edge ? 3 : 2.5}" stroke-linecap="round"/>`;
  }

  function mount(el) {
    const p = 'plush' + ++serial + '-';
    const gradient = (name, cx, cy, radius, stops) =>
      `<radialGradient id="${p + name}" cx="${cx}" cy="${cy}" r="${radius}">` +
      stops.map(([pos,c]) => `<stop offset="${pos}" stop-color="${c}"/>`).join('') + '</radialGradient>';
    const url = id => 'url(#' + p + id + ')';
    const ear = part => `
      <g data-part="${part}">
        <ellipse rx="56" ry="55" fill="${url('gold')}"/>
        ${pile(55,54,124,'#c17735',0.68,128,true)}
        ${pile(53,51,116,'#ffdb91',0.33,253)}
        <ellipse cy="4" rx="37" ry="36" fill="#ffcf88"/>
        <ellipse cy="2" rx="37" ry="36" fill="${url('inner')}"/>
        <path d="M-29 4Q-24-21 3-22Q23-22 29 0Q21-13 2-13Q-15-14-29 4" fill="#763722" opacity=".34"/>
      </g>`;
    const eye = x => `
      <g transform="translate(${x} 3)">
        <ellipse rx="21" ry="22" fill="#b37333" opacity=".16"/>
        <ellipse cy="-1.5" rx="17.5" ry="19" fill="${url('bead')}"/>
        <ellipse cx="-5.5" cy="-9" rx="5.5" ry="4.5" transform="rotate(-22 -5.5 -9)" fill="#fffdf3"/>
        <circle cx="7" cy="4" r="2.3" fill="#fffdf3" opacity=".85"/>
      </g>`;
    const brow = part => `
      <g data-part="${part}">
        <path d="M-45 4Q-48-5-36-10L-34-13L-29-12Q-11-19 5-14L12-15L14-13L24-12L24-10Q44-8 46 2Q46 10 37 10L38 12L25 10Q7 6-6 8L-9 10L-16 9L-25 13L-28 12Q-45 18-45 4Z" fill="${url('brow')}"/>
        <path d="M-38-3l7-5m1 3 6-6m2 4 6-5m4 3 6-5m5 5 6-3m6 4 5-2m2 5 7-2M27-4l6 1"
              fill="none" stroke="#ac8460" stroke-width="2.7" stroke-linecap="round" opacity=".33"/>
      </g>`;
    el.innerHTML = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 420 350" width="100%" height="100%" style="display:block" role="img" aria-label="小熊头部目标姿态示意">
    <defs>
      ${gradient('gold',.4,.27,.76, [[0,'#f6bd68'],[.64,'#dd9243'],[.91,'#b66428'],[1,'#94421e']])}
      ${gradient('inner',.47,.7,.66, [[0,'#e89b6c'],[.62,'#cb7047'],[1,'#894323']])}
      ${gradient('cream',.48,.33,.73, [[0,'#fff9df'],[.73,'#ffe9bb'],[1,'#e5b172']])}
      ${gradient('muzzle',.46,.28,.7, [[0,'#fffdf0'],[.77,'#ffefcb'],[1,'#f2cf92']])}
      ${gradient('bead',.51,.66,.68, [[0,'#120e13'],[.58,'#261c1b'],[.88,'#513832'],[1,'#1f1818']])}
      ${gradient('brow',.43,.8,.86, [[0,'#302321'],[.7,'#493328'],[1,'#6a4933']])}
      ${gradient('nose',.41,.2,.82, [[0,'#56433a'],[.54,'#392a25'],[1,'#1b1416']])}
      <clipPath id="${p}opening"><path data-part="clip"/></clipPath>
    </defs>
    <g data-part="head">
      ${ear('X')}${ear('E')}
      <ellipse rx="166" ry="142" fill="${url('gold')}"/>
      ${pile(165,141,540,'#be732f',.7,37,true)}
      ${pile(164,140,670,'#955028',.15,83)}
      ${pile(165,141,850,'#ffe4a5',.34,79)}
      <g data-part="face">
        <path fill="${url('cream')}" d="M0-70C-53-107-122-70-121-4C-121 75-49 119 0 119S121 75 121-4C122-70 53-107 0-70Z"/>
        <path fill="#fff0c8" d="M-24-69Q-23-83-29-92L-15-86Q-10-103-17-117Q3-109 10-94L14-101Q24-90 25-68Q3-57-24-69Z"/>
        ${pile(110,79,170,'#e3ad63',.18,271)}
        <g fill="#eb875e" opacity=".38">
          <ellipse cx="-91" cy="32" rx="21" ry="10"/><ellipse cx="91" cy="32" rx="21" ry="10"/>
        </g>
        ${eye(-53)}${eye(53)}${brow('W')}${brow('F')}
        <g data-part="snout">
          <ellipse data-part="chin" cx="0" cy="67" rx="86" ry="58" fill="${url('muzzle')}"/>
          <path data-part="mouth" fill="#4c2321"/>
          <g clip-path="${url('opening')}"><ellipse data-part="tongue" rx="32" ry="15" fill="#e18879"/></g>
          <path data-part="lip" stroke="#382420" stroke-linecap="round" stroke-linejoin="round" stroke-width="6.5" fill="none"/>
          <path d="M0 52V80" stroke="#503223" stroke-width="5.5" stroke-linecap="round"/>
          <path d="M-32 34C-32 12 32 12 32 34C32 45 10 62 0 62S-32 45-32 34" fill="${url('nose')}"/>
          <path d="M-20 31Q-16 25-5 25" stroke="#fff9eb" opacity=".48" stroke-width="5" stroke-linecap="round" fill="none"/>
        </g>
      </g>
    </g>
    </svg>`;
    const nodes = {};
    for (const node of el.querySelectorAll('[data-part]')) nodes[node.dataset.part] = node;
    mounted.set(el, nodes);
    return nodes;
  }

  window.drawBear = function drawBear(el, pose = {}) {
    const {F=100,W=100,G=100,S=100,A=90,U=120,M=40,E=110,X=50,D=75,P=90} = pose;
    const parts = mounted.get(el) || mount(el);
    const set = (key, attr, value) => {
      const node = parts[key];
      if (node.getAttribute(attr) !== String(value)) node.setAttribute(attr, value);
    };
    const transform = (key, t) => set(key, 'transform', t);
    // 小位移夸张显示，接近量程边缘时渐缓。
    const yaw = Math.tanh((P-90)/14), tilt = Math.tanh((75-D)/7);
    transform('head', `translate(${210+13*yaw} ${182+8*tilt})`);
    transform('face', `translate(${31*yaw} ${21*tilt}) scale(${1-.08*yaw*yaw} ${1-.055*tilt*tilt})`);
    transform('snout', `translate(${10*yaw} ${6*tilt})`);
    for (const [part, side, bend] of [['X',-1,X-50],['E',1,110-E]]) {
      const f = Math.tanh(bend/35);
      transform(part, `translate(${side*(126+12*f)-10*yaw} ${-103+59*f-10*tilt}) rotate(${side*(15+47*f)}) scale(1 ${1-.4*f})`);
    }
    for (const [part, side, inside, outside] of [['W',-1,W,S], ['F',1,F,G]]) {
      const i = -46 - 30*Math.tanh((inside-100)/25);
      const o = -37 + 34*Math.tanh((outside-100)/30);
      const angle = Math.atan2(side*(o-i),85) * 180 / Math.PI;
      transform(part, `translate(${side*58} ${(i+o)/2}) rotate(${angle}) scale(${-side*Math.hypot(85,o-i)/85} 1)`);
    }
    const l = 81 - 32*Math.tanh((U-120)/26);
    const r = 81 + 32*Math.tanh((A-90)/26);
    const gap = 48*Math.tanh((M-40)/78);
    const lip = `M-59 ${l} Q-33 ${94+(l-81)*.43} 0 80 Q33 ${94+(r-81)*.43} 59 ${r}`;
    const opening = `${lip} Q33 ${94+(r-81)*.43+gap} 0 ${80+gap} Q-33 ${94+(l-81)*.43+gap} -59 ${l} Z`;
    set('clip','d',opening);
    set('mouth','d',opening);
    set('lip','d',lip);
    set('tongue','cy',90+gap);
    set('chin','ry',58+gap*.18);
    set('chin','cy',67+gap*.18);
  };
})();
