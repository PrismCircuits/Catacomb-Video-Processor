"""GLSL for every pass. All passes draw a full-screen quad.

Pass order each frame:
  osc -> cam A strip -> cam B strip -> mixer -> feedback -> output
The modulation web reads the *previous* frame of each source, so any source
can modulate any other (loops included) with a one-frame delay.
"""

VERT = """
#version 330
in vec2 in_vert;
out vec2 uv;
void main() { uv = in_vert * 0.5 + 0.5; gl_Position = vec4(in_vert, 0.0, 1.0); }
"""

COMMON = """
#version 330
in vec2 uv;
const float TAU = 6.28318530718;
uniform float u_time;
uniform float u_aspect;
uniform vec2 u_texel;
float luma(vec3 c) { return dot(c, vec3(0.299, 0.587, 0.114)); }
vec3 rgb2hsv(vec3 c) {
    vec4 K = vec4(0.0, -1.0 / 3.0, 2.0 / 3.0, -1.0);
    vec4 p = mix(vec4(c.bg, K.wz), vec4(c.gb, K.xy), step(c.b, c.g));
    vec4 q = mix(vec4(p.xyw, c.r), vec4(c.r, p.yzx), step(p.x, c.r));
    float d = q.x - min(q.w, q.y);
    return vec3(abs(q.z + (q.w - q.y) / (6.0 * d + 1e-10)), d / (q.x + 1e-10), q.x);
}
vec3 hsv2rgb(vec3 c) {
    vec3 p = abs(fract(c.xxx + vec3(1.0, 2.0 / 3.0, 1.0 / 3.0)) * 6.0 - 3.0);
    return c.z * mix(vec3(1.0), clamp(p - 1.0, 0.0, 1.0), c.y);
}
vec3 hue_rotate(vec3 c, float h) { vec3 v = rgb2hsv(c); v.x = fract(v.x + h); return hsv2rgb(v); }
float hash12(vec2 p) {
    vec3 p3 = fract(vec3(p.xyx) * 0.1031);
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.x + p3.y) * p3.z);
}
float vnoise(vec2 p) {
    vec2 i = floor(p), f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash12(i), hash12(i + vec2(1, 0)), f.x),
               mix(hash12(i + vec2(0, 1)), hash12(i + vec2(1, 1)), f.x), f.y);
}
vec2 rot2(vec2 p, float a) { float c = cos(a), s = sin(a); return vec2(c * p.x - s * p.y, s * p.x + c * p.y); }
"""

WEB = """
uniform sampler2D w_osc;   // previous frame: r = osc A raw, g = osc B raw
uniform sampler2D w_ca;    // previous processed cam A
uniform sampler2D w_cb;    // previous processed cam B
uniform sampler2D w_fb;    // previous feedback frame
uniform float w_sig[5];
uniform int w_on;
float wsig(vec3 c, float m) {
    int i = int(m + 0.5);
    if (i == 0) return luma(c);
    if (i == 1) return c.r;
    if (i == 2) return c.g;
    if (i == 3) return c.b;
    vec3 h = rgb2hsv(c);
    return i == 4 ? h.x : h.y;
}
void web_read(vec2 p, out float s[5]) {
    vec4 o = texture(w_osc, p);
    s[0] = o.r * 2.0 - 1.0;
    s[1] = o.g * 2.0 - 1.0;
    s[2] = wsig(texture(w_ca, p).rgb, w_sig[2]) * 2.0 - 1.0;
    s[3] = wsig(texture(w_cb, p).rgb, w_sig[3]) * 2.0 - 1.0;
    s[4] = wsig(texture(w_fb, p).rgb, w_sig[4]) * 2.0 - 1.0;
}
float web(float s[5], float d[5]) {
    return s[0] * d[0] + s[1] * d[1] + s[2] * d[2] + s[3] * d[3] + s[4] * d[4];
}
"""

STRIP = """
uniform float s_detail, s_edge, s_bright, s_contrast, s_gamma, s_sat, s_hue;
uniform vec3 s_gain;
uniform float s_swap, s_solar, s_invert, s_quant;
uniform float s_tear, s_block, s_rgbshift, s_drop, s_crush;
vec2 glitch_uv(vec2 p) {
    float t = floor(u_time * 12.0);
    if (s_crush > 0.0) {
        vec2 g = u_texel * mix(1.0, 48.0, s_crush * s_crush);
        p = (floor(p / g) + 0.5) * g;
    }
    if (s_tear > 0.0) {
        float row = floor(p.y * 90.0);
        if (hash12(vec2(row, t)) < s_tear * 0.6)
            p.x += (hash12(vec2(t, row)) - 0.5) * s_tear * 0.3;
    }
    if (s_block > 0.0) {
        vec2 b = floor(p * vec2(16.0, 9.0));
        if (hash12(b + t) < s_block * 0.4)
            p += (vec2(hash12(b * 1.7 + t), hash12(b * 3.1 - t)) - 0.5) * 0.2 * s_block;
    }
    return p;
}
vec3 strip(sampler2D tex, vec2 p) {
    p = glitch_uv(p);
    vec3 c;
    if (s_rgbshift > 0.0) {
        vec2 sh = vec2(s_rgbshift * 0.02, 0.0);
        c = vec3(texture(tex, p + sh).r, texture(tex, p).g, texture(tex, p - sh).b);
    } else {
        c = texture(tex, p).rgb;
    }
    if (s_detail != 0.0 || s_edge > 0.0) {
        vec2 d = u_texel * (1.0 + abs(min(s_detail, 0.0)) * 6.0);
        vec3 r = texture(tex, p + vec2(d.x, 0.0)).rgb, l = texture(tex, p - vec2(d.x, 0.0)).rgb;
        vec3 u = texture(tex, p + vec2(0.0, d.y)).rgb, dn = texture(tex, p - vec2(0.0, d.y)).rgb;
        vec3 ru = texture(tex, p + d).rgb, ld = texture(tex, p - d).rgb;
        vec3 rd = texture(tex, p + vec2(d.x, -d.y)).rgb, lu = texture(tex, p + vec2(-d.x, d.y)).rgb;
        vec3 blur = (c * 4.0 + (r + l + u + dn) * 2.0 + ru + ld + rd + lu) / 16.0;
        if (s_detail < 0.0) c = mix(c, blur, min(1.0, -s_detail * 1.5));
        else c = c + (c - blur) * s_detail * 4.0;
        if (s_edge > 0.0) {
            vec3 gx = (ru + 2.0 * r + rd) - (lu + 2.0 * l + ld);
            vec3 gy = (ru + 2.0 * u + lu) - (rd + 2.0 * dn + ld);
            c = mix(c, clamp(abs(gx) + abs(gy), 0.0, 1.0), s_edge);
        }
    }
    c = (c + s_bright - 0.5) * s_contrast + 0.5;
    c = pow(max(c, 0.0), vec3(1.0 / s_gamma));
    c = mix(vec3(luma(c)), c, s_sat);
    if (s_hue != 0.0) c = hue_rotate(clamp(c, 0.0, 1.0), s_hue);
    c *= s_gain;
    int sw = int(s_swap + 0.5);
    if (sw == 1) c = c.rbg; else if (sw == 2) c = c.grb; else if (sw == 3) c = c.gbr;
    else if (sw == 4) c = c.brg; else if (sw == 5) c = c.bgr;
    if (s_solar > 0.0) c = mix(c, mix(c, 1.0 - c, step(0.5, c)), s_solar);
    if (s_invert > 0.0) c = mix(c, 1.0 - c, s_invert);
    if (s_quant > 0.5) c = floor(c * s_quant + 0.5) / s_quant;
    if (s_drop > 0.0) {
        float row = floor(p.y * 180.0);
        if (hash12(vec2(row, floor(u_time * 24.0))) < s_drop * 0.35) c *= 0.0;
    }
    return clamp(c, 0.0, 1.0);
}
"""

OSC = COMMON + WEB + """
layout(location = 0) out vec4 frag;
layout(location = 1) out vec4 raw;
uniform vec4 u_a0, u_a1, u_a2, u_b0, u_b1, u_b2;   // see engine.py for packing
uniform vec2 u_level;
uniform float u_sync, u_combine, u_balance;
uniform vec4 u_col;
uniform float u_boff;
uniform float wd_afreq[5], wd_aphase[5], wd_bfreq[5], wd_bphase[5];

float wave(float x, vec4 o1) {
    float ph = fract(x);
    float pw = o1.y;
    ph = ph < pw ? ph / pw * 0.5 : 0.5 + (ph - pw) / (1.0 - pw) * 0.5;
    float s = sin(ph * TAU);
    if (o1.w > 0.0) s = mix(s, sin(s * (1.0 + o1.w * 6.0) * 1.5708), min(o1.w * 4.0, 1.0));
    s = clamp(s * (1.0 + o1.z * 30.0), -1.0, 1.0);
    return s * 0.5 + 0.5;
}
// low-pass = box average along the wave, high-pass = what the average removes
float fwave(float x, vec4 o1, vec4 o2) {
    float v = wave(x, o1);
    if (o2.x > 0.0) {
        float d = o2.x * 0.35;
        v = (wave(x - d, o1) + v + wave(x + d, o1)) / 3.0;
    }
    if (o2.y > 0.0) {
        float avg = (wave(x - 0.08, o1) + wave(x, o1) + wave(x + 0.08, o1)) / 3.0;
        v = mix(v, clamp(abs(wave(x, o1) - avg) * 4.0, 0.0, 1.0), o2.y);
    }
    if (o2.z > 0.5) v = floor(v * o2.z + 0.5) / o2.z;
    return v;
}
// returns the oscillator value; x0 = main coordinate (for sync), fm = extra phase in cycles
float osc(vec2 p, vec4 o0, vec4 o1, vec4 o2, float fmul, float fm, out float x0) {
    p = rot2(p, o0.w * TAU);
    int s = int(o1.x + 0.5);
    float f = o0.x * fmul;
    if (s == 3) {   // grid: two axes multiplied
        x0 = p.x * f + o0.z + fm;
        return fwave(x0, o1, o2) * fwave(p.y * f * o0.y + o0.z + fm, o1, o2);
    }
    if (s == 0) x0 = p.x * f;
    else if (s == 1) x0 = length(p * vec2(1.0, max(o0.y, 0.05))) * f;
    else if (s == 2) x0 = atan(p.y, p.x) / TAU * max(1.0, floor(o0.y * 4.0 + 0.5)) + length(p) * f * 0.5;
    else x0 = vnoise(p * f * 0.25 + o0.z * 0.5) * 4.0;
    x0 += o0.z + fm;
    return fwave(x0, o1, o2);
}
void main() {
    vec2 p = (uv - 0.5) * vec2(u_aspect, 1.0);
    float fa = 1.0, fb = 1.0, pa = 0.0, pb = 0.0;
    if (w_on == 1) {
        float s[5];
        web_read(uv, s);
        fa = exp2(web(s, wd_afreq) * 3.0);
        fb = exp2(web(s, wd_bfreq) * 3.0);
        pa = web(s, wd_aphase);
        pb = web(s, wd_bphase);
    }
    float xa, xb, xt;
    float a0 = osc(p, u_a0, u_a1, u_a2, fa, pa, xa);
    float b = osc(p, u_b0, u_b1, u_b2, fb, pb + u_b2.w * (a0 - 0.5), xb);
    if (u_sync > 0.5) {   // hard sync: B restarts every cycle of A
        float ratio = (u_b0.x * fb) / max(u_a0.x * fa, 1e-3);
        b = fwave(fract(xa) * ratio + u_b0.z + pb, u_b1, u_b2);
    }
    float a = u_a2.w > 0.0 ? osc(p, u_a0, u_a1, u_a2, fa, pa + u_a2.w * (b - 0.5), xt) : a0;
    a *= u_level.x;
    b *= u_level.y;
    // Each oscillator gets its own colour (B is shifted round the hue wheel by u_boff).
    // Balance: 0 = A only, 1 = B only, 0.5 = both at full strength, combined by the mode.
    float st = u_col.w;
    float qa = st > 0.5 ? floor(a * st + 0.5) / st : a;
    float qb = st > 0.5 ? floor(b * st + 0.5) / st : b;
    vec3 ca = hsv2rgb(vec3(fract(u_col.x + qa * u_col.y), u_col.z, qa));
    vec3 cb = hsv2rgb(vec3(fract(u_col.x + u_boff + qb * u_col.y), u_col.z, qb));
    float wa = min(1.0, 2.0 - 2.0 * u_balance);
    float wb = min(1.0, 2.0 * u_balance);
    int m = int(u_combine + 0.5);
    vec3 rgb;
    float c;
    if (m == 0) {           // mix: both patterns layered (screen), fading each side out
        rgb = 1.0 - (1.0 - ca * wa) * (1.0 - cb * wb);
        c = 1.0 - (1.0 - a * wa) * (1.0 - b * wb);
    } else {
        float k;
        if (m == 1) k = (a * 2.0 - 1.0) * (b * 2.0 - 1.0) * 0.5 + 0.5;   // ring
        else if (m == 2) k = abs(a - b);                                 // diff
        else if (m == 3) k = max(a, b);                                  // max
        else k = fract(a + b);                                           // wrap
        float qk = st > 0.5 ? floor(k * st + 0.5) / st : k;
        vec3 ck = hsv2rgb(vec3(fract(u_col.x + u_boff * 0.5 + qk * u_col.y), u_col.z, qk));
        if (m == 3) ck = a >= b ? ca : cb;                               // max keeps each colour
        float t = u_balance * 2.0;
        rgb = t < 1.0 ? mix(ca, ck, t) : mix(ck, cb, t - 1.0);
        c = t < 1.0 ? mix(a, k, t) : mix(k, b, t - 1.0);
    }
    frag = vec4(clamp(rgb, 0.0, 1.0), 1.0);
    raw = vec4(a, b, c, 1.0);
}
"""

CAM = COMMON + WEB + STRIP + """
out vec4 frag;
uniform sampler2D t_in;
uniform float u_disp;
uniform float wd_disp[5], wd_hue[5];
uniform vec3 c_xf;        // x, y (-1..1), zoom
uniform vec2 c_mir;       // mirror (0 off, 1 left-right, 2 top-bottom, 3 both), style (0 reflect, 1 copy)
float mirror_axis(float v, bool copy) {
    if (v <= 0.5) return v;
    return copy ? v - 0.5 : 1.0 - v;
}
vec2 cam_frame(vec2 p) {
    int m = int(c_mir.x + 0.5);
    bool copy = c_mir.y > 0.5;
    if (m == 1 || m == 3) p.x = mirror_axis(p.x, copy);
    if (m == 2 || m == 3) p.y = 1.0 - mirror_axis(1.0 - p.y, copy);   // the top half is the source
    p = (p - 0.5) / max(c_xf.z, 0.01) + 0.5 - c_xf.xy * 0.5;
    // past the edge of the camera picture: repeat it, flipped (seamless) or as a copy
    return copy ? fract(p) : 1.0 - abs(1.0 - mod(p, 2.0));
}
void main() {
    vec2 p = cam_frame(uv);
    float hmod = 0.0;
    if (w_on == 1) {
        float s[5];
        web_read(uv, s);
        float d = web(s, wd_disp) * u_disp;
        p += vec2(d * 0.08, d * 0.05);
        hmod = web(s, wd_hue) * 0.5;
    }
    vec3 c = strip(t_in, vec2(p.x, 1.0 - p.y));   // camera frames arrive top-down
    if (hmod != 0.0) c = hue_rotate(c, hmod);
    frag = vec4(c, 1.0);
}
"""

MIX = COMMON + WEB + """
out vec4 frag;
uniform sampler2D t_a, t_b, t_u;
uniform float m_mode, m_x, k_th, k_soft, k_inv, k_hue, k_tol, k_metric;
uniform float wd_ktol[5];
float hue_dist(float a, float b) { return abs(fract(a - b + 0.5) - 0.5) * 2.0; }
vec2 chroma(vec3 c) { return vec2(dot(c, vec3(-0.147, -0.289, 0.436)), dot(c, vec3(0.615, -0.515, -0.100))); }
float color_dist(vec3 a, vec3 b, int metric) {
    if (metric == 0) {
        vec3 ha = rgb2hsv(a), hb = rgb2hsv(b);
        float s = min(ha.y, hb.y);
        return mix(abs(ha.z - hb.z), hue_dist(ha.x, hb.x), clamp(s * 3.0, 0.0, 1.0));
    }
    if (metric == 1) return length(chroma(a) - chroma(b)) * 1.6;
    return length(a - b) / 1.732;
}
void main() {
    vec3 a = texture(t_a, uv).rgb, b = texture(t_b, uv).rgb;
    float x = m_x, tol = k_tol;
    if (w_on == 1) {
        float s[5];
        web_read(uv, s);
        tol = clamp(tol + web(s, wd_ktol) * 0.5, 0.0, 1.0);
    }
    int m = int(m_mode + 0.5);
    vec3 o;
    if (m == 0) o = mix(a, b, x);
    else if (m == 1) o = a + b * x;
    else if (m == 2) o = mix(a, a * b, x);
    else if (m == 3) o = mix(a, 1.0 - (1.0 - a) * (1.0 - b), x);
    else if (m == 4) o = mix(a, max(a, b), x);
    else if (m == 5) o = mix(a, min(a, b), x);
    else if (m == 6) o = mix(a, abs(a - b), x);
    else if (m == 7) o = mix(a, max(a - b, 0.0), x);
    else if (m == 8) {          // luma key: B shows where A is bright (dark when inverted)
        float k = smoothstep(k_th - k_soft, k_th + k_soft, luma(a));
        if (k_inv > 0.5) k = 1.0 - k;
        o = mix(a, b, k * x);
    } else if (m == 9) {        // chroma key: B shows where A matches the key colour
        vec3 ha = rgb2hsv(a);
        float d = hue_dist(ha.x, k_hue) + (1.0 - ha.y) * 0.6 + (1.0 - ha.z) * 0.3;
        float k = 1.0 - smoothstep(tol - k_soft, tol + k_soft, d);
        if (k_inv > 0.5) k = 1.0 - k;
        o = mix(a, b, k * x);
    } else if (m == 10) {       // cross key: where A and B agree, both drop away
        float d = color_dist(a, b, int(k_metric + 0.5));
        float k = 1.0 - smoothstep(tol - k_soft, tol + k_soft, d);
        if (k_inv > 0.5) k = 1.0 - k;
        o = mix(mix(a, b, x), texture(t_u, uv).rgb, k);
    } else if (m == 11) {       // hue split: A inside the hue band, B outside
        float k = 1.0 - smoothstep(tol - k_soft, tol + k_soft, hue_dist(rgb2hsv(a).x, k_hue));
        if (k_inv > 0.5) k = 1.0 - k;
        o = mix(b, a, k);
    } else if (m == 12) o = vec3(a.r, b.g, mix(a.b, b.b, x));
    else if (m == 13) o = luma(a) >= luma(b) ? a : b;
    else o = luma(a) <= luma(b) ? a : b;
    frag = vec4(clamp(o, 0.0, 1.0), 1.0);
}
"""

FEEDBACK = COMMON + WEB + STRIP + """
out vec4 frag;
uniform sampler2D t_mix, t_prev;
uniform vec4 f_xf;   // zoom, rotate, x, y
uniform vec4 f_c;    // amount, hue, decay, displace
uniform vec3 f_m;    // mode, key, wrap
uniform float wd_zoom[5], wd_rot[5];
void main() {
    vec3 base = texture(t_mix, uv).rgb;
    float zoom = f_xf.x, rot = f_xf.y;
    if (w_on == 1) {
        float s[5];
        web_read(uv, s);
        zoom *= exp2(web(s, wd_zoom) * 0.15);
        rot += web(s, wd_rot) * 0.1;
    }
    vec2 c = (uv - 0.5) * vec2(u_aspect, 1.0);
    c = rot2(c, -rot) / zoom;
    vec2 q = c / vec2(u_aspect, 1.0) + 0.5 - f_xf.zw;
    if (f_c.w > 0.0) {
        vec2 e = u_texel * 2.0;
        float gx = luma(texture(t_mix, uv + vec2(e.x, 0.0)).rgb) - luma(texture(t_mix, uv - vec2(e.x, 0.0)).rgb);
        float gy = luma(texture(t_mix, uv + vec2(0.0, e.y)).rgb) - luma(texture(t_mix, uv - vec2(0.0, e.y)).rgb);
        q += vec2(gx, gy) * f_c.w * 10.0;
    }
    bool outside = any(lessThan(q, vec2(0.0))) || any(greaterThan(q, vec2(1.0)));
    if (f_m.z > 0.5) q = 1.0 - abs(1.0 - mod(q, 2.0));
    vec3 fb = (outside && f_m.z < 0.5) ? vec3(0.0) : strip(t_prev, q);
    if (f_c.y != 0.0) fb = hue_rotate(fb, f_c.y);
    fb *= f_c.z;
    int m = int(f_m.x + 0.5);
    vec3 o;
    if (m == 0) o = mix(base, fb, f_c.x);
    else if (m == 1) o = base + fb * f_c.x;
    else if (m == 2) o = max(base, fb * f_c.x);
    else o = abs(base - fb * f_c.x);
    if (f_m.y > 0.0) o = mix(fb, o, smoothstep(f_m.y - 0.05, f_m.y + 0.05, luma(base)));
    frag = vec4(clamp(o, 0.0, 1.0), 1.0);
}
"""

OUTPUT = COMMON + """
out vec4 frag;
uniform sampler2D t_src;
uniform float o_mirror, o_kal, o_bright, o_contrast, o_sat, o_inv, o_post, o_fade;
void main() {
    vec2 p = uv;
    int m = int(o_mirror + 0.5);
    if (m == 1 || m == 3) p.x = p.x > 0.5 ? 1.0 - p.x : p.x;
    if (m == 2 || m == 3) p.y = p.y > 0.5 ? 1.0 - p.y : p.y;
    if (o_kal >= 2.0) {
        vec2 c = (p - 0.5) * vec2(u_aspect, 1.0);
        float r = length(c), a = atan(c.y, c.x), seg = TAU / o_kal;
        a = mod(a, seg);
        a = abs(a - seg * 0.5);
        p = vec2(cos(a), sin(a)) * r / vec2(u_aspect, 1.0) + 0.5;
    }
    vec3 c = texture(t_src, p).rgb;
    c = (c + o_bright - 0.5) * o_contrast + 0.5;
    c = mix(vec3(luma(c)), c, o_sat);
    c = mix(c, 1.0 - c, o_inv);
    if (o_post > 0.5) c = floor(c * o_post + 0.5) / o_post;
    frag = vec4(clamp(c, 0.0, 1.0) * o_fade, 1.0);
}
"""

BLIT = COMMON + """
out vec4 frag;
uniform sampler2D t_src;
void main() { frag = vec4(texture(t_src, uv).rgb, 1.0); }
"""

# Control screen: output preview + source thumbnails on top, UI panel (drawn by PIL) on top of all.
CONTROL = COMMON + """
out vec4 frag;
uniform sampler2D t_out, t_osc, t_ca, t_cb, t_fb, t_ui;
uniform vec4 r_out, r_osc, r_ca, r_cb, r_fb;   // x0, y0, x1, y1 in 0..1, y up
bool inside(vec4 r, out vec2 l) {
    l = (uv - r.xy) / (r.zw - r.xy);
    return all(greaterThanEqual(l, vec2(0.0))) && all(lessThanEqual(l, vec2(1.0)));
}
void main() {
    vec3 c = vec3(0.06, 0.065, 0.075);
    vec2 l;
    if (inside(r_out, l)) c = texture(t_out, l).rgb;
    else if (inside(r_osc, l)) c = texture(t_osc, l).rgb;
    else if (inside(r_ca, l)) c = texture(t_ca, l).rgb;
    else if (inside(r_cb, l)) c = texture(t_cb, l).rgb;
    else if (inside(r_fb, l)) c = texture(t_fb, l).rgb;
    vec4 ui = texture(t_ui, vec2(uv.x, 1.0 - uv.y));
    frag = vec4(mix(c, ui.rgb, ui.a), 1.0);
}
"""
