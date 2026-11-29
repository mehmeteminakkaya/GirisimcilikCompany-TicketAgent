// Hologram folyo: ses görselleştirmesi. Biletteki kırınımın ekrandaki hali.
const FS = `precision highp float; uniform vec2 r; uniform float t,a,w;
float h(vec2 p){ return fract(sin(dot(p,vec2(41.3,289.1)))*45758.5); }
float n(vec2 p){ vec2 i=floor(p),f=fract(p); f=f*f*(3.-2.*f); return mix(mix(h(i),h(i+vec2(1,0)),f.x),mix(h(i+vec2(0,1)),h(i+vec2(1,1)),f.x),f.y); }
vec3 hue(float x){ return .5+.5*cos(6.2832*(x+vec3(0.,.33,.67))); }
void main(){ vec2 p=(gl_FragCoord.xy*2.-r)/min(r.x,r.y); float d=length(p), an=atan(p.y,p.x);
 float wob=.04*a*sin(an*5.+t*3.)+.03*a*sin(an*9.-t*4.3)+.02*a*n(vec2(an*3.,t*2.));
 float R=.64+wob; float e=fwidth(d)*1.2; float m=1.-smoothstep(R-e,R+e,d); if(m<.002){ float rg=0.; for(int i=0;i<3;i++){ float q=fract(t*.34+float(i)/3.); float rr=R+q*.36; rg+=(1.-smoothstep(0.,.006+e,abs(d-rr)))*(1.-q)*a; } gl_FragColor=vec4(vec3(.5,.46,.42)*rg*.8,rg*.5); return; }
 float gu=0.; for(int i=0;i<3;i++){ float k=float(i); gu+=sin(d*(58.+k*14.)+sin(an*(8.+k*5.)+t*(.5+.2*k))*(2.2+a*2.))*.5; }
 float ph=p.x*.42+p.y*.30+t*.09+.10*gu*.35+.12*n(p*2.2+t*.15)+a*.10*sin(d*9.-t*5.);
 vec3 c=hue(ph); c=mix(vec3(dot(c,vec3(.33))),c,.72); c=.34+.66*c; float sp=pow(max(0.,1.-length(p-vec2(-.24,.34))),3.); c+=.5*sp; c*=.9+.12*smoothstep(-.2,1.,gu); c*=1.-.28*smoothstep(R*.55,R,d)*step(0.,-p.y-p.x*.4+.2); c=mix(c,vec3(.94,.92,.89),w);
 float b=smoothstep(R-.03,R-.005,d); c=mix(c,vec3(1.),b*.35); gl_FragColor=vec4(c*m,m); }`;
export function createFoil(canvas) {
  const gl = canvas.getContext("webgl", { premultipliedAlpha: true, alpha: true });
  if (!gl) return { set() {} };
  gl.getExtension("OES_standard_derivatives");
  const sh = (t, s) => { const o = gl.createShader(t); gl.shaderSource(o, s); gl.compileShader(o); if (!gl.getShaderParameter(o, gl.COMPILE_STATUS)) console.error(gl.getShaderInfoLog(o)); return o; };
  const p = gl.createProgram();
  gl.attachShader(p, sh(gl.VERTEX_SHADER, "attribute vec2 p; void main(){ gl_Position=vec4(p,0.,1.); }"));
  gl.attachShader(p, sh(gl.FRAGMENT_SHADER, "#extension GL_OES_standard_derivatives : enable\n" + FS));
  gl.linkProgram(p); gl.useProgram(p);
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
  gl.enableVertexAttribArray(0); gl.bindAttribLocation(p, 0, "p"); gl.vertexAttribPointer(gl.getAttribLocation(p, "p"), 2, gl.FLOAT, false, 0, 0);
  const u = (n) => gl.getUniformLocation(p, n), ur = u("r"), ut = u("t"), ua = u("a"), uw = u("w");
  gl.drawArrays(gl.TRIANGLES, 0, 3); gl.finish(); // gölgelendirici ilk çizimde derlenir: sahnede takılmasın diye açılışta
  let a = 0, ta = 0, w = 0, tw = 0, t = 0, last = performance.now();
  (function f(now) {
    requestAnimationFrame(f);
    if (now - last < 30) return; // saniyede 30 kare yeter
    const dt = Math.min(0.05, (now - last) / 1000); last = now;
    const app = canvas.closest(".app"), devs = canvas.closest(".devs");
    if (!canvas.offsetParent || (app && !app.classList.contains("on")) || devs?.style.visibility === "hidden") return;
    t += dt * (1 + a); const k = 1 - Math.exp(-dt * 7);
    a += (ta * (0.75 + 0.25 * Math.sin(t * 9) * Math.sin(t * 5.3)) - a) * k; w += (tw - w) * k;
    const d = Math.min(1.5, devicePixelRatio), W = Math.round(canvas.clientWidth * d), H = Math.round(canvas.clientHeight * d);
    if (canvas.width !== W || canvas.height !== H) { canvas.width = W; canvas.height = H; }
    gl.viewport(0, 0, W, H); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT); gl.uniform2f(ur, W, H); gl.uniform1f(ut, t); gl.uniform1f(ua, a); gl.uniform1f(uw, w); gl.drawArrays(gl.TRIANGLES, 0, 3);
  })(last);
  return { set(amp, white) { ta = amp; tw = white; } };
}
