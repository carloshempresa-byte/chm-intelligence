"""Biblioteca do Pioneering Spirit: malhas em lote (poucos objetos, muita peça), materiais navais, casco em U,
convés, vigas do TLS, plataforma de petróleo e oceano. Escala real em metros. Tudo procedural (Blender 3.6 / EEVEE).
Eixos: X = comprimento (proa em +X), Y = largura, Z = 0 na linha d'água."""
import bpy, bmesh, math, random
import numpy as np
from mathutils import Vector, Matrix
from lowpoly_lib import hexrgb, link, empty

# ---------------------------------------------------------------- medidas oficiais
COMP, LARG = 382.0, 124.0                 # casco
SLOT_C, SLOT_L = 122.0, 59.0              # fenda em U
XP, XR = -COMP / 2, COMP / 2              # popa / proa
XS = XR - SLOT_C                          # fundo da fenda
DECK, FUNDO = 13.0, -17.0
YI, YO = SLOT_L / 2, LARG / 2
PX = XS + 63.0                            # centro da plataforma dentro da fenda


# ================================================================ lote de geometria
class Lote:
    def __init__(self, nome):
        self.nome = nome; self.v = []; self.f = []; self.m = []; self.s = []; self.mats = []; self.n = 0

    def _mi(self, m):
        if m not in self.mats:
            self.mats.append(m)
        return self.mats.index(m)

    def add(self, vs, fs, m, smooth=False):
        k = self._mi(m); n = self.n
        self.v.extend(vs); self.n += len(vs)
        self.f.extend([tuple(i + n for i in f) for f in fs]); self.m.extend([k] * len(fs))
        self.s.extend([smooth] * len(fs) if isinstance(smooth, bool) else smooth)

    def box(self, c, s, m, rz=0.0, ch=0.0, mat=None):
        """caixa; ch = chanfro (aresta que pega luz)"""
        hx, hy, hz = s[0] / 2, s[1] / 2, s[2] / 2
        ch = min(ch, hx * .9, hy * .9, hz * .9)
        if ch <= 0:
            vs = [(x * hx, y * hy, z * hz) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
            fs = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
        else:
            vs, ix = [], {}
            for x in (-1, 1):
                for y in (-1, 1):
                    for z in (-1, 1):
                        for a in range(3):
                            p = [x * hx, y * hy, z * hz]
                            for b in range(3):
                                if b != a:
                                    p[b] -= (x, y, z)[b] * ch
                            ix[(x, y, z, a)] = len(vs); vs.append(tuple(p))
            fs = []
            for a in range(3):
                b, c_ = [q for q in range(3) if q != a]
                for sg in (-1, 1):
                    q = []
                    for (u, w) in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                        k = [0, 0, 0]; k[a] = sg; k[b] = u; k[c_] = w; q.append(ix[(*k, a)])
                    if (sg == 1) == (a == 1):
                        q.reverse()
                    fs.append(tuple(q))
                for u in (-1, 1):
                    for w in (-1, 1):
                        k0 = [0, 0, 0]; k0[b] = u; k0[c_] = w; k1 = list(k0); k0[a] = -1; k1[a] = 1
                        q = [ix[(*k0, b)], ix[(*k1, b)], ix[(*k1, c_)], ix[(*k0, c_)]]
                        nrm = (Vector(vs[q[1]]) - Vector(vs[q[0]])).cross(Vector(vs[q[2]]) - Vector(vs[q[0]]))
                        d = [0, 0, 0]; d[b] = u; d[c_] = w
                        if nrm.dot(Vector(d)) < 0:
                            q.reverse()
                        fs.append(tuple(q))
            for x in (-1, 1):
                for y in (-1, 1):
                    for z in (-1, 1):
                        q = [ix[(x, y, z, a)] for a in range(3)]
                        if x * y * z < 0:
                            q.reverse()
                        fs.append(tuple(q))
        if mat is not None:
            vs = [tuple(mat @ Vector(p)) for p in vs]
        elif rz:
            cr, sr = math.cos(rz), math.sin(rz)
            vs = [(x * cr - y * sr + c[0], x * sr + y * cr + c[1], z + c[2]) for x, y, z in vs]
        else:
            vs = [(x + c[0], y + c[1], z + c[2]) for x, y, z in vs]
        self.add(vs, fs, m)

    @staticmethod
    def _eixo(p0, p1):
        p0, p1 = Vector(p0), Vector(p1); d = p1 - p0; L = d.length; d = d / max(L, 1e-9)
        up = Vector((0, 0, 1)) if abs(d.z) < 0.95 else Vector((1, 0, 0))
        a = up.cross(d).normalized(); b = d.cross(a)
        return p0, p1, d, a, b, L

    def viga(self, p0, p1, w, h, m, ch=0.0):
        p0, p1, d, a, b, L = self._eixo(p0, p1)
        M = Matrix.Translation((p0 + p1) / 2) @ Matrix((d, a, b)).transposed().to_4x4()
        self.box(None, (L, w, h), m, ch=ch, mat=M)

    def perfil_i(self, p0, p1, w, h, m):
        """perfil I (duas mesas + alma)"""
        p0, p1, d, a, b, L = self._eixo(p0, p1); t = h * 0.12
        for off, ww, hh in ((b * (h / 2 - t / 2), w, t), (b * (-h / 2 + t / 2), w, t), (b * 0, t, h - 2 * t)):
            M = Matrix.Translation((p0 + p1) / 2 + off) @ Matrix((d, a, b)).transposed().to_4x4()
            self.box(None, (L, ww, hh), m, mat=M)

    def tubo(self, p0, p1, r, m, n=10, r1=None, tampa=True):
        p0, p1, d, a, b, L = self._eixo(p0, p1); r1 = r if r1 is None else r1
        vs = []
        for p, rr in ((p0, r), (p1, r1)):
            for i in range(n):
                t = 2 * math.pi * i / n
                vs.append(tuple(p + a * math.cos(t) * rr + b * math.sin(t) * rr))
        fs = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]; sm = [True] * n
        if tampa:
            fs += [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))]; sm += [False, False]
        self.add(vs, fs, m, sm)

    def tanque(self, p0, p1, r, m, n=18):
        """vaso com calotas"""
        p0, p1, d, a, b, L = self._eixo(p0, p1); vs = []; rows = []
        prof = [(-r * .55, .05), (-r * .45, .5), (-r * .25, .85), (0, 1), (L, 1), (L + r * .25, .85), (L + r * .45, .5), (L + r * .55, .05)]
        for x, k in prof:
            rows.append(len(vs))
            for i in range(n):
                t = 2 * math.pi * i / n; vs.append(tuple(p0 + d * x + (a * math.cos(t) + b * math.sin(t)) * r * k))
        fs = [(u + i, u + (i + 1) % n, w + (i + 1) % n, w + i) for u, w in zip(rows, rows[1:]) for i in range(n)]
        self.add(vs, fs, m, True)

    def esfera(self, c, r, m, n=16, sz=1.0):
        vs, fs = [], []; k = n // 2
        for j in range(k + 1):
            a = math.pi * j / k
            for i in range(n):
                t = 2 * math.pi * i / n
                vs.append((c[0] + r * math.sin(a) * math.cos(t), c[1] + r * math.sin(a) * math.sin(t), c[2] - r * math.cos(a) * sz))
        for j in range(k):
            for i in range(n):
                fs.append((j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i))
        self.add(vs, fs, m, True)

    def corrimao(self, pts, m, h=1.1, passo=2.0, r=0.045, fecha=False):
        pts = [Vector(p) for p in pts]
        if fecha:
            pts.append(pts[0])
        for p, q in zip(pts, pts[1:]):
            L = (q - p).length
            for z in (h, h * .55):
                self.viga(p + Vector((0, 0, z)), q + Vector((0, 0, z)), r * 2, r * 2, m)
            n = max(1, int(L / passo))
            for i in range(n + 1):
                c = p.lerp(q, i / n); self.box((c.x, c.y, c.z + h / 2), (r * 2, r * 2, h), m)

    def escada(self, p0, p1, larg, mp, mr):
        """lance de escada inclinado com degraus e corrimão"""
        p0, p1 = Vector(p0), Vector(p1); d = p1 - p0; hz = Vector((d.x, d.y, 0)); hz.normalize(); lat = Vector((-hz.y, hz.x, 0)) * larg / 2
        rz = math.atan2(hz.y, hz.x); n = max(3, int(abs(d.z) / 0.28))
        for i in range(n):
            c = p0.lerp(p1, (i + .5) / n); self.box(c, (0.32, larg, 0.06), mp, rz=rz)
        for s in (-1, 1):
            self.viga(p0 + lat * s, p1 + lat * s, 0.08, 0.32, mr)
            for z in (0.55, 1.05):
                self.viga(p0 + lat * s + Vector((0, 0, z)), p1 + lat * s + Vector((0, 0, z)), 0.08, 0.08, mr)
            for i in range(0, n + 1, 5):
                c = p0.lerp(p1, i / n) + lat * s; self.box((c.x, c.y, c.z + .52), (0.07, 0.07, 1.05), mr)

    def trelica(self, p0, p1, w, h, n, r, m, r2=None, w1=None, h1=None, nt=8):
        """treliça tubular (banzos + montantes + diagonais em X nas 4 faces), pode afinar até w1,h1"""
        p0, p1, d, a, b, L = self._eixo(p0, p1); r2 = r2 or r * .5; w1 = w if w1 is None else w1; h1 = h if h1 is None else h1
        def q(i, sa, sb):
            t = i / n; return p0 + d * (L * t) + a * sa * (w + (w1 - w) * t) / 2 + b * sb * (h + (h1 - h) * t) / 2
        cs = [(1, 1), (-1, 1), (-1, -1), (1, -1)]
        for sa, sb in cs:
            self.tubo(q(0, sa, sb), q(n, sa, sb), r, m, nt)
        for i in range(n + 1):
            for k in range(4):
                u, v = cs[k], cs[(k + 1) % 4]
                self.tubo(q(i, *u), q(i, *v), r2, m, 6, tampa=False)
                if i < n:
                    if (i + k) % 2:
                        u, v = v, u
                    self.tubo(q(i, *u), q(i + 1, *v), r2, m, 6, tampa=False)

    def objeto(self, pai=None, loc=(0, 0, 0)):
        me = bpy.data.meshes.new(self.nome)
        me.from_pydata([tuple(p) for p in self.v], [], self.f)
        for m in self.mats:
            me.materials.append(m)
        me.polygons.foreach_set('material_index', np.array(self.m, np.int32)); me.polygons.foreach_set('use_smooth', np.array(self.s, bool))
        me.use_auto_smooth = True; me.auto_smooth_angle = math.radians(40)
        me.update()
        ob = link(bpy.data.objects.new(self.nome, me)); ob.location = loc
        if pai:
            ob.parent = pai
        return ob


# ================================================================ materiais
_MC = {}


class NT:
    """açúcar sintático para nós"""
    def __init__(s, m):
        m.use_nodes = True; s.t = m.node_tree; s.t.nodes.clear()
        s.out = s.t.nodes.new('ShaderNodeOutputMaterial')

    def n(s, tipo, **kw):
        x = s.t.nodes.new('ShaderNode' + tipo)
        for k, v in kw.items():
            setattr(x, k, v)
        return x

    def l(s, a, b):
        s.t.links.new(a, b)

    def set(s, sock, v):
        if isinstance(v, bpy.types.NodeSocket):
            s.l(v, sock)
        else:
            sock.default_value = v

    def m(s, op, a, b=0.0, clamp=False):
        x = s.n('Math', operation=op, use_clamp=clamp); s.set(x.inputs[0], a)
        if len(x.inputs) > 1:
            s.set(x.inputs[1], b)
        return x.outputs[0]

    def mr(s, v, a, b, c=0.0, d=1.0, suave=False):
        x = s.n('MapRange'); x.interpolation_type = 'SMOOTHSTEP' if suave else 'LINEAR'
        s.set(x.inputs[0], v)
        for i, q in enumerate((a, b, c, d)):
            s.set(x.inputs[i + 1], q)
        return x.outputs[0]

    def mix(s, f, a, b, modo='MIX'):
        x = s.n('MixRGB', blend_type=modo); s.set(x.inputs[0], f); s.set(x.inputs[1], a); s.set(x.inputs[2], b); return x.outputs[0]

    def noise(s, vec, sc, det=3.0, ro=.55, dist=0.0):
        x = s.n('TexNoise'); s.l(vec, x.inputs['Vector']); x.inputs['Scale'].default_value = sc
        x.inputs['Detail'].default_value = det; x.inputs['Roughness'].default_value = ro; x.inputs['Distortion'].default_value = dist
        return x.outputs['Fac']

    def vmul(s, vec, v):
        x = s.n('VectorMath', operation='MULTIPLY'); s.l(vec, x.inputs[0]); x.inputs[1].default_value = v; return x.outputs[0]


def _plano(t, pos, nor):
    """coordenada plana conforme a face (evita textura esticada): lado -> (x|y, z), topo -> (x, y)"""
    sp = t.n('SeparateXYZ'); t.l(pos, sp.inputs[0]); sn = t.n('SeparateXYZ'); t.l(nor, sn.inputs[0])
    lado_x = t.m('GREATER_THAN', t.m('ABSOLUTE', sn.outputs[0]), .65); topo = t.m('GREATER_THAN', t.m('ABSOLUTE', sn.outputs[2]), .65)
    def mx(f, a, b):
        return t.m('ADD', t.m('MULTIPLY', a, t.m('SUBTRACT', 1.0, f)), t.m('MULTIPLY', b, f))
    u = mx(lado_x, sp.outputs[0], sp.outputs[1]); v = mx(topo, sp.outputs[2], sp.outputs[1])
    c = t.n('CombineXYZ'); t.l(u, c.inputs[0]); t.l(v, c.inputs[1])
    return c.outputs[0], sp, topo


def tinta(nome, cor, rough=.42, metal=0.0, placa=(9.0, 2.6), var=.10, escorr=.35, ferr=.25, linha=.35, faixa=None, spec=.5, ao=.5):
    """pintura naval: chapas soldadas (tom por chapa + linha de solda), escorridos verticais de ferrugem e fuligem,
    sujeira nas frestas (AO). faixa = lista (z, cor) pinta por altura (casco)."""
    if nome in _MC:
        return _MC[nome]
    m = bpy.data.materials.new(nome); _MC[nome] = m; t = NT(m)
    b = t.n('BsdfPrincipled'); t.l(b.outputs[0], t.out.inputs[0])
    tc = t.n('TexCoord'); g = t.n('NewGeometry'); pos = tc.outputs['Object']
    uv, sp, topo = _plano(t, pos, tc.outputs['Normal'])
    c = hexrgb(cor); col = tuple(c)
    if faixa:
        for z, cz in faixa:
            col = t.mix(t.m('LESS_THAN', sp.outputs[2], z), col, hexrgb(cz))
    if placa:
        br = t.n('TexBrick'); t.l(uv, br.inputs['Vector']); br.offset = .5
        br.inputs['Color1'].default_value = (1 - var, 1 - var, 1 - var, 1); br.inputs['Color2'].default_value = (1 + var * .4,) * 3 + (1,)
        br.inputs['Mortar'].default_value = (1 - linha,) * 3 + (1,)
        br.inputs['Scale'].default_value = 1; br.inputs['Mortar Size'].default_value = .035; br.inputs['Mortar Smooth'].default_value = .6
        br.inputs['Brick Width'].default_value = placa[0]; br.inputs['Row Height'].default_value = placa[1]
        col = t.mix(1.0, col, br.outputs['Color'], 'MULTIPLY')
    grande = t.noise(pos, .05, 4, .6)
    col = t.mix(1.0, col, t.mix(grande, (1 - var,) * 3 + (1,), (1 + var * .6,) * 3 + (1,)), 'MULTIPLY')
    if ferr > 0:
        st = t.noise(t.vmul(uv, (.9, .045, 1)), 1.0, 5, .65)
        esc = t.m('MULTIPLY', t.mr(st, .56, .74), t.m('SUBTRACT', 1.0, topo))
        col = t.mix(t.m('MULTIPLY', esc, escorr), col, hexrgb('#5b3420'))
        mn = t.mr(t.noise(pos, .7, 6, .72), .63, .70)
        col = t.mix(t.m('MULTIPLY', mn, ferr), col, hexrgb('#6e3a1f'))
    if ao > 0:
        a = t.n('AmbientOcclusion'); a.inputs['Distance'].default_value = 1.2
        col = t.mix(t.m('MULTIPLY', t.m('SUBTRACT', 1.0, a.outputs['AO']), ao), col, hexrgb('#241c16'))
    t.set(b.inputs['Base Color'], col)
    rg = t.mr(t.noise(pos, .35, 4, .6), .3, .7, max(.05, rough - .10), rough + .14)
    t.l(rg, b.inputs['Roughness']); b.inputs['Metallic'].default_value = metal; b.inputs['Specular'].default_value = spec
    if placa:
        bp = t.n('Bump'); bp.inputs['Strength'].default_value = .22; bp.inputs['Distance'].default_value = .06
        t.l(br.outputs['Fac'], bp.inputs['Height']); bp.invert = True; t.l(bp.outputs[0], b.inputs['Normal'])
    m.diffuse_color = c
    return m


def liso(nome, cor, rough=.5, metal=0.0, emit=None, es=0.0, alpha=1.0, spec=.5):
    if nome in _MC:
        return _MC[nome]
    m = bpy.data.materials.new(nome); _MC[nome] = m; t = NT(m); b = t.n('BsdfPrincipled'); t.l(b.outputs[0], t.out.inputs[0])
    b.inputs['Base Color'].default_value = hexrgb(cor); b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal; b.inputs['Specular'].default_value = spec
    if emit:
        b.inputs['Emission'].default_value = hexrgb(emit); b.inputs['Emission Strength'].default_value = es
    if alpha < 1:
        b.inputs['Alpha'].default_value = alpha; m.blend_method = 'BLEND'; m.shadow_method = 'NONE'
    return m


def janelas(nome, acesas=.45, forca=2.2):
    """fita de vidro com caixilhos e parte das luzes acesas (padrão por célula)"""
    if nome in _MC:
        return _MC[nome]
    m = bpy.data.materials.new(nome); _MC[nome] = m; t = NT(m); b = t.n('BsdfPrincipled'); t.l(b.outputs[0], t.out.inputs[0])
    tc = t.n('TexCoord'); uv, sp, topo = _plano(t, tc.outputs['Object'], tc.outputs['Normal'])
    s = t.n('SeparateXYZ'); t.l(uv, s.inputs[0])
    u = t.m('DIVIDE', s.outputs[0], 1.5); fr = t.m('FRACT', u); cel = t.m('FLOOR', u)
    vidro = t.m('MULTIPLY', t.m('GREATER_THAN', fr, .2), t.m('LESS_THAN', fr, .8))
    wn = t.n('TexWhiteNoise', noise_dimensions='2D'); cb = t.n('CombineXYZ'); t.l(cel, cb.inputs[0]); t.l(t.m('FLOOR', t.m('DIVIDE', s.outputs[1], 3.0)), cb.inputs[1])
    t.l(cb.outputs[0], wn.inputs['Vector'])
    ac = t.m('MULTIPLY', vidro, t.m('LESS_THAN', wn.outputs['Value'], acesas))
    t.set(b.inputs['Base Color'], t.mix(vidro, hexrgb('#e9ebe9'), hexrgb('#16222b')))
    t.l(t.mr(vidro, 0, 1, .5, .08), b.inputs['Roughness'])
    b.inputs['Emission'].default_value = hexrgb('#ffc784'); t.l(t.m('MULTIPLY', ac, forca), b.inputs['Emission Strength'])
    return m


def materiais():
    return dict(
        casco=tinta('Casco', '#121c2b', .38, 0, (12, 3), .16, .45, .22, .45, faixa=[(3.4, '#d8d8d2'), (2.7, '#7c1f1a')]),
        convés=tinta('Conves', '#4d5a55', .7, 0, (8, 8), .14, 0, .5, .3), branco=tinta('Branco', '#e4e6e3', .4, 0, (6, 3), .05, .3, .10, .16),
        cinza=tinta('Cinza', '#8b9296', .48, .1, (6, 3), .10, .35, .25, .25), escuro=tinta('Escuro', '#2d343b', .5, .3, (5, 3), .12, .3, .2, .3),
        amarelo=tinta('AmareloTLS', '#e6a417', .38, 0, (5.5, 3), .07, .4, .16, .28), vermelho=tinta('Vermelho', '#b3261c', .4, 0, (5, 3), .08, .35, .2, .2),
        laranja=tinta('Laranja', '#e2581b', .4, 0, None, .06, .1, .1), aco=tinta('Aco', '#6c7378', .35, .75, (4, 2), .12, .3, .3, .25),
        jaqueta=tinta('Jaqueta', '#c4932a', .5, .1, None, .15, .6, .75, ao=.6), estrut=tinta('Estrut', '#9fa9ab', .5, .1, None, .10, .6, .6, ao=.6), modulo=tinta('Modulo', '#a9adaa', .5, .1, (4, 3), .10, .55, .4, .3),
        modulo2=tinta('Modulo2', '#b8a98a', .55, .1, (4, 3), .12, .6, .5, .3), modulo3=tinta('Modulo3', '#4f7486', .5, .1, (4, 3), .1, .5, .4, .3),
        cano=tinta('Cano', '#c9ccca', .32, .5, None, .1, 0, .25, ao=.4), cano2=tinta('Cano2', '#3f7f4f', .4, .1, None, .08, 0, .2), cano3=tinta('Cano3', '#a83a26', .4, .1, None, .08, 0, .2),
        corr=liso('Corrimao', '#f0b52c', .45), grade=tinta('Grade', '#5a6064', .6, .5, None, .12, 0, .4), cromo=liso('Cromo', '#e8ecef', .10, 1.0),
        preto=liso('Preto', '#101214', .5), borracha=liso('Borracha', '#17181a', .85), vidro=liso('Vidro', '#0f1b24', .05, 0, spec=.9),
        jan=janelas('Janelas'), lamp=liso('Lamp', '#fff3d8', .4, emit='#ffdca0', es=30.0), lampv=liso('LampV', '#ff3a2a', .4, emit='#ff2a1a', es=25.0),
        lampg=liso('LampG', '#39ff7a', .4, emit='#2dff74', es=18.0),
        heli=tinta('Heli', '#2f6b4c', .7, 0, None, .08, 0, 0), linhab=liso('LinhaB', '#f4f4ee', .6), concreto=tinta('Concreto', '#9b978d', .85, 0, (6, 4), .12, .5, .2, .2),
        cont=[tinta(f'Cont{i}', c, .5, 0, (.6, 20), .10, .3, .3, .35) for i, c in enumerate(('#a5342a', '#2b5f8f', '#d9dad5', '#2f7a63', '#d98a22'))],
        gramado=liso('Gramado', '#2f6f2c', .9, spec=.2), gramado2=liso('Gramado2', '#3f8436', .9, spec=.2),
        pista=tinta('Pista', '#34393f', .7, 0, (10, 10), .08, 0, .1), porta=tinta('CascoPA', '#7f8a92', .5, 0, (10, 3), .08, .3, .1, .2),
        jato=liso('Jato', '#aab4bb', .4, .2), helice=liso('Helice', '#c98b3c', .22, .9),
    )


# ================================================================ oceano
def _sdf_caixa(t, x, y, cx, cy, hx, hy):
    dx = t.m('SUBTRACT', t.m('ABSOLUTE', t.m('SUBTRACT', x, cx)), hx); dy = t.m('SUBTRACT', t.m('ABSOLUTE', t.m('SUBTRACT', y, cy)), hy)
    return t.m('MAXIMUM', dx, dy)


def mat_agua(nome='Agua', casco=True, extras=(), funda='#06222e', rasa='#17707a', espuma=1.0):
    m = bpy.data.materials.new(nome); t = NT(m); b = t.n('BsdfPrincipled'); t.l(b.outputs[0], t.out.inputs[0])
    g = t.n('NewGeometry'); pos = g.outputs['Position']; sp = t.n('SeparateXYZ'); t.l(pos, sp.inputs[0]); x, y, z = sp.outputs
    cam = t.n('CameraData'); dist = cam.outputs['View Distance']; perto = t.mr(dist, 40, 1600, 1, .30)
    # crista translúcida (luz atravessando a onda)
    cr = t.mr(z, .2, 3.4, 0, 1, True); lw = t.n('LayerWeight'); lw.inputs[0].default_value = .35
    col = t.mix(cr, hexrgb(funda), hexrgb(rasa))
    # espuma das ondas (atributo do modificador Ocean) quebrada por ruído
    at = t.n('Attribute', attribute_name='espuma'); fx = t.m('MULTIPLY', at.outputs['Fac'], 1.0)
    n1 = t.noise(pos, .35, 8, .68, .6); n2 = t.noise(pos, 1.6, 6, .7, .8)
    vo = t.n('TexVoronoi', feature='DISTANCE_TO_EDGE'); vo.inputs['Scale'].default_value = .95
    dv = t.n('VectorMath', operation='ADD'); nz = t.n('TexNoise'); nz.inputs['Scale'].default_value = .5; t.l(pos, nz.inputs['Vector']); t.l(pos, dv.inputs[0])
    sc = t.vmul(nz.outputs['Color'], (3, 3, 3)); t.l(sc, dv.inputs[1]); t.l(dv.outputs[0], vo.inputs['Vector'])
    rede = t.m('MULTIPLY', t.mr(vo.outputs['Distance'], 0, .22, 1, 0), t.mr(n2, .36, .60))                       # rendas de espuma
    esp = t.mr(t.m('ADD', fx, t.m('MULTIPLY', t.m('SUBTRACT', n1, .5), .8)), .50, 1.05, 0, 1, True)
    esp = t.m('MULTIPLY', esp, t.m('ADD', .35, t.m('MULTIPLY', rede, .75)))
    # rastros longos de vento
    ris = t.mr(t.noise(t.vmul(pos, (.018, .16, .1)), 1, 6, .7), .68, .82); esp = t.m('MAXIMUM', esp, t.m('MULTIPLY', t.m('MULTIPLY', ris, rede), .28))
    # espuma batendo no casco e nas pernas
    d = None
    if casco:
        ym = t.m('ABSOLUTE', y)
        d = t.m('MINIMUM', _sdf_caixa(t, x, y, (XP + XS) / 2, 0, (XS - XP) / 2, YO), _sdf_caixa(t, x, ym, (XS + XR) / 2 - 3, (YI + YO) / 2, (XR - XS) / 2 - 3, (YO - YI) / 2))
    vs_ = t.n('Value'); vs_.name = 'SEP'; vs_.outputs[0].default_value = 0; xe = t.m('SUBTRACT', x, vs_.outputs[0])
    for (cx, cy, r) in extras:
        q = t.n('VectorMath', operation='DISTANCE'); cb = t.n('CombineXYZ'); t.l(xe, cb.inputs[0]); t.l(y, cb.inputs[1]); t.l(cb.outputs[0], q.inputs[0]); q.inputs[1].default_value = (cx, cy, 0)
        dq = t.m('SUBTRACT', q.outputs['Value'], r); d = dq if d is None else t.m('MINIMUM', d, dq)
    if d is not None:
        bor = t.mr(t.m('ADD', d, t.m('MULTIPLY', t.m('SUBTRACT', n1, .5), 14)), 0, 7.5, 1, 0, True)
        bor = t.m('MULTIPLY', bor, t.m('ADD', .3, t.m('MULTIPLY', t.m('MAXIMUM', rede, t.mr(n2, .5, .62)), .8)))
        esp = t.m('MAXIMUM', esp, bor)
    ve = t.n('Value'); ve.name = 'ESPUMA'; ve.outputs[0].default_value = espuma; esp = t.m('MULTIPLY', esp, ve.outputs[0], clamp=True)
    col = t.mix(esp, col, hexrgb('#dfe6e6'))
    t.set(b.inputs['Base Color'], col)
    t.l(t.mr(esp, 0, .6, .07, .75), b.inputs['Roughness']); b.inputs['Specular'].default_value = .38; b.inputs['IOR'].default_value = 1.33
    b.inputs['Emission'].default_value = hexrgb('#0b5a5c'); t.l(t.m('ADD', .035, t.m('MULTIPLY', cr, .16)), b.inputs['Emission Strength'])
    # marolas finas (somem com a distância para não cintilar)
    w1 = t.noise(t.vmul(pos, (1, .55, 1)), .30, 7, .62, .4); w2 = t.noise(t.vmul(pos, (1.2, .7, 1)), 1.7, 4, .6)
    h = t.m('ADD', t.m('MULTIPLY', w1, 2.2), t.m('MULTIPLY', w2, .32))
    bp = t.n('Bump'); bp.inputs['Distance'].default_value = 1.0; t.l(t.m('MULTIPLY', perto, .34), bp.inputs['Strength']); t.l(h, bp.inputs['Height']); t.l(bp.outputs[0], b.inputs['Normal'])
    m.use_screen_refraction = False
    return m


def oceano(mat, tam=320, res=17, escala=2.6, vento=17.0, choppy=1.15, semente=4, raio=4, tempo=2.0, dir_=0.4):
    """ladrilho FFT (modificador Ocean) numa coleção, instanciado em volta + mar distante em anel"""
    col = bpy.data.collections.new('OceanoTile')
    me = bpy.data.meshes.new('OceanoTile'); ob = bpy.data.objects.new('OceanoTile', me); col.objects.link(ob)
    bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=1); bm.to_mesh(me); bm.free(); me.materials.append(mat)
    o = ob.modifiers.new('Ocean', 'OCEAN'); o.geometry_mode = 'GENERATE'; o.repeat_x = o.repeat_y = 1
    o.resolution = o.viewport_resolution = res; o.spatial_size = tam; o.size = 1.0; o.depth = 200; o.wave_scale = escala; o.wind_velocity = vento
    o.choppiness = choppy; o.wave_alignment = .35; o.wave_direction = dir_; o.random_seed = semente; o.wave_scale_min = .02
    o.use_foam = True; o.foam_layer_name = 'espuma'; o.foam_coverage = .12; o.use_normals = False; o.time = tempo
    sg = ob.modifiers.new('Suave', 'SMOOTH'); sg.iterations = 0
    raiz = empty('Mar')
    for i in range(-raio, raio + 1):
        for j in range(-raio, raio + 1):
            e = bpy.data.objects.new('MarI', None); e.instance_type = 'COLLECTION'; e.instance_collection = col; link(e); e.location = (i * tam, j * tam, 0); e.parent = raiz
    col2 = bpy.data.collections.new('OceanoTile2'); ob2 = ob.copy(); ob2.data = me.copy(); col2.objects.link(ob2); m2 = ob2.modifiers['Ocean']; m2.resolution = m2.viewport_resolution = 6
    raio2 = 10
    for i in range(-raio2, raio2 + 1):
        for j in range(-raio2, raio2 + 1):
            if max(abs(i), abs(j)) > raio:
                e = bpy.data.objects.new('MarI', None); e.instance_type = 'COLLECTION'; e.instance_collection = col2; link(e); e.location = (i * tam, j * tam, 0); e.parent = raiz
    raio = raio2
    R0 = (raio + .5) * tam - 4; vs, fs = [], []; anel = [R0, R0 * 1.6, R0 * 3, R0 * 7, 26000]
    for R in anel:
        vs += [(-R, -R, -.4), (R, -R, -.4), (R, R, -.4), (-R, R, -.4)]
    for k in range(len(anel) - 1):
        for c in range(4):
            fs.append((k * 4 + c, (k + 1) * 4 + c, (k + 1) * 4 + (c + 1) % 4, k * 4 + (c + 1) % 4))
    me2 = bpy.data.meshes.new('MarLonge'); me2.from_pydata(vs, [], fs); me2.materials.append(mat)
    lo = link(bpy.data.objects.new('MarLonge', me2)); lo.parent = raiz
    return raiz, (ob, ob2)


# ================================================================ casco em U
def casco(pai, M):
    def contorno(z):
        """U visto de cima, no nível z; proas afinam e lançam para a frente com a altura"""
        k = max(0, min(1, (z - FUNDO) / (DECK - FUNDO)))
        lanc = -12 * (1 - k) ** 1.5 if z > -9 else -12 * (1 - k) ** 1.5 + 7 * (1 - abs(z + 13) / 4)   # bulbo
        pr = XR + min(0, lanc); bo = 34 + 10 * (1 - k); yc = (YI + YO) / 2; e = 2.0 * (1 - k)
        P = [(XP + 3 * (1 - k) * 3, -YO + e), (XP + 60, -YO + e * .5)]
        def meia(s):
            q = []; n = 12
            for i in range(n + 1):   # borda externa -> ponta
                a = i / n; q.append((pr - bo + bo * math.sin(a * math.pi / 2), s * (yc + (YO - yc) * math.cos(a * math.pi / 2) ** .75)))
            for i in range(1, n + 1):  # ponta -> borda interna
                a = 1 - i / n; q.append((pr - bo + bo * math.sin(a * math.pi / 2), s * (yc - (yc - YI) * math.cos(a * math.pi / 2) ** .75)))
            return q
        P += meia(-1) + [(XS + 8, -YI), (XS, -YI + 8), (XS, YI - 8), (XS + 8, YI)] + meia(1)[::-1] + [(XP + 60, YO - e * .5), (XP + 9 * (1 - k), YO - e)]
        return P
    zs = [FUNDO, FUNDO + 1.5, -13, -10, -8, -5, -1, 3, 8, DECK, DECK + .01]
    bm = bmesh.new(); rows = [[bm.verts.new((x, y, z)) for x, y in contorno(z)] for z in zs]; n = len(rows[0])
    for r, s in zip(rows, rows[1:]):
        for i in range(n):
            f = bm.faces.new((r[i], r[(i + 1) % n], s[(i + 1) % n], s[i])); f.smooth = True
    from mathutils.geometry import tessellate_polygon
    for r, mi in ((rows[-1], 1), (rows[0], 0)):       # tampas: polígono côncavo em U (a fenda fica aberta)
        for tri in tessellate_polygon([[v.co.copy() for v in r]]):
            try:
                f = bm.faces.new([r[q] for q in tri]); f.material_index = mi
            except ValueError:
                pass
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new('Casco'); bm.to_mesh(me); bm.free(); me.materials.append(M['casco']); me.materials.append(M['convés'])
    me.use_auto_smooth = True; me.auto_smooth_angle = math.radians(35)
    ob = link(bpy.data.objects.new('Casco', me)); ob.parent = pai
    L = Lote('CascoDetalhes'); C = contorno(DECK)
    pts = [Vector((x, y, DECK)) for x, y in C]
    # borda falsa nas proas, verdugo e corrimão em todo o contorno
    for i in range(n):
        p, q = pts[i], pts[(i + 1) % n]; d = (q - p).length
        if d < .05:
            continue
        L.viga(p + Vector((0, 0, -.35)), q + Vector((0, 0, -.35)), .7, .7, M['escuro'])
        proa = p.x > XR - 36 and q.x > XR - 36
        if proa:
            L.viga(p + Vector((0, 0, 1.0)), q + Vector((0, 0, 1.0)), .25, 2.2, M['casco']); L.viga(p + Vector((0, 0, 2.15)), q + Vector((0, 0, 2.15)), .5, .18, M['branco'])
        else:
            L.corrimao([p, q], M['corr'], 1.2, 2.4, .05)
    # faixa clara contínua no costado e defensas
    for s in (-1, 1):
        for x in range(int(XP) + 12, int(XR) - 50, 16):
            L.box((x, s * (YO + .28), 5.5), (.55, .6, 11), M['escuro'], ch=.12)
        L.viga((XP + 5, s * (YO + .1), 9.2), (XR - 38, s * (YO + .1), 9.2), .35, .55, M['branco'])
        for x in (XP + 40, -60, 20):   # portas de costado iluminadas
            L.box((x, s * (YO + .06), 7.5), (9, .25, 5), M['escuro']); L.box((x, s * (YO + .22), 10.2), (3, .15, .3), M['lamp'])
        for k in range(8):   # réguas de calado
            for x in (XR - 52, 0, XP + 20):
                L.box((x, s * (YO + .12), 3.9 + k * .7), (.7 if k % 2 else .35, .06, .22), M['branco'])
        # âncora no escovém
        yc = s * (YI + YO) / 2
        for yy in (yc - 9, yc + 9):
            L.tubo((XR - 13, yy, 8.4), (XR - 9.5, yy, 8.0), 1.1, M['escuro'], 14)
    # luzes de borda
    for i in range(0, n):
        p, q = pts[i], pts[(i + 1) % n]; m_ = max(1, int((q - p).length / 14))
        for k in range(m_):
            c = p.lerp(q, k / m_); L.box((c.x, c.y, DECK + 1.35), (.28, .28, .28), M['lamp'])
    L.objeto(pai)
    return ob


# ================================================================ convés, superestrutura e guindastes
def guindaste(L, M, base, alt, comp, ang, rz, cor, w=3.0):
    """guindaste treliçado de pedestal: coluna, casa de máquinas, cabine, cavalete, lança, cabos e moitão"""
    x, y, z = base; d = Vector((math.cos(rz), math.sin(rz), 0)); lat = Vector((-d.y, d.x, 0)); o = Vector((x, y, z + alt))
    L.tubo((x, y, z), (x, y, z + alt), w * .8, M['branco'], 24); L.tubo((x, y, z + alt - .6), (x, y, z + alt), w * 1.1, M['escuro'], 24)
    L.box(o - d * w * .5 + Vector((0, 0, w * .6)), (w * 3.0, w * 2.0, w * 1.2), cor, rz=rz, ch=.15)
    L.box(o - d * w * 1.9 + Vector((0, 0, w * .55)), (w * 1.0, w * 2.2, w * 1.5), M['escuro'], rz=rz, ch=.15)
    L.box(o + d * w * .9 + lat * w * 1.3 + Vector((0, 0, w * .7)), (w * .8, w * .7, w * .9), M['vidro'], rz=rz, ch=.08)
    dl = d * math.cos(ang) + Vector((0, 0, math.sin(ang))); p0 = o + d * w * .9 + Vector((0, 0, w * .5)); p1 = p0 + dl * comp
    L.trelica(p0, p1, w * 1.1, w * .9, max(6, int(comp / (w * 1.1))), w * .075, cor, w * .04, w * .45, w * .4)
    top = o - d * w * .8 + Vector((0, 0, w * 3.4))
    for s in (-1, 1):
        for q in (o - d * w * 1.9 + Vector((0, 0, w * 1.2)), o + d * w * .3 + Vector((0, 0, w * 1.2))):
            L.tubo(q + lat * s * w * .7, top + lat * s * w * .3, w * .07, cor, 8)
        L.tubo(top + lat * s * w * .3, p1 + lat * s * w * .2, .07, M['preto'], 5)
    L.tubo(p1, p1 - Vector((0, 0, comp * .28)), .08, M['preto'], 5); c = p1 - Vector((0, 0, comp * .28)); L.box(c, (w * .4, w * .3, w * .7), M['amarelo'], ch=.08)
    L.box(p1 + Vector((0, 0, w * .4)), (.4, .4, .4), M['lampv'])


def superestrutura(pai, M):
    L = Lote('Superestrutura'); rnd = random.Random(7)
    x0, z = XS - 28, DECK          # logo atrás da fenda, atravessando o navio
    ny, nx, nand = 104.0, 24.0, 7
    for k in range(nand):
        w, d = ny - (k > 4) * 14, nx - k * .8; zz = z + 3.2 * k
        L.box((x0, 0, zz + 1.6), (d, w, 3.2), M['branco'], ch=.12)
        for sx in (-1, 1):
            L.box((x0 + sx * (d / 2 + .03), 0, zz + 1.9), (.12, w - 3, 1.25), M['jan'])
        for sy in (-1, 1):
            L.box((x0, sy * (w / 2 + .03), zz + 1.9), (d - 2, .12, 1.25), M['jan'])
        # varandas com corrimão
        dv = d / 2 + 1.3
        L.box((x0, 0, zz + 3.2), (d + 2.8, w + 2.8, .16), M['cinza'])
        L.corrimao([(x0 - dv, -w / 2 - 1.3, zz + 3.28), (x0 + dv, -w / 2 - 1.3, zz + 3.28), (x0 + dv, w / 2 + 1.3, zz + 3.28), (x0 - dv, w / 2 + 1.3, zz + 3.28)], M['branco'], 1.1, 2.6, .04, True)
        for sy in (-1, 1):
            yy = sy * (ny / 2 + 3.2); a, b = (x0 - 6, x0 + 3) if k % 2 else (x0 + 3, x0 - 6)
            if k < 5:
                L.escada((a, yy, zz), (b, yy, zz + 3.2), 1.1, M['grade'], M['corr'])
        for i in range(10):
            L.box((x0 + d / 2 + .5, -w / 2 + (i + .5) * w / 10, zz + 2.95), (.5, .8, .16), M['lamp'])
    zt = z + 3.2 * nand
    # passadiço (ponte) com asas até o costado e vidro inclinado
    L.box((x0 + 3, 0, zt + .5), (15, 112, 1.0), M['branco'], ch=.2); L.box((x0 + 3, 0, zt + 2.6), (13.4, 110, 3.4), M['branco'], ch=.15)
    L.viga((x0 + 10.0, -54, zt + 2.7), (x0 + 10.0, 54, zt + 2.7), .3, 1.7, M['vidro'])
    for i in range(73):
        L.box((x0 + 10.2, -54 + i * 1.5, zt + 2.7), (.14, .14, 1.8), M['branco'])
    L.box((x0 + 3, 0, zt + 4.6), (16, 113, .5), M['branco'], ch=.15)
    L.corrimao([(x0 - 4.6, -56, zt + 4.85), (x0 + 10.6, -56, zt + 4.85), (x0 + 10.6, 56, zt + 4.85), (x0 - 4.6, 56, zt + 4.85)], M['branco'], 1.1, 2.6, .04, True)
    # mastros, radares e domos de satélite
    zr = zt + 4.9
    for y, h in ((0, 20), (-34, 11), (34, 11)):
        L.trelica((x0 - 1, y, zr), (x0 - 1, y, zr + h), 2.6, 2.6, int(h / 2.2), .14, M['branco'], .07, 1.0, 1.0)
        for q in (.55, .8):
            L.box((x0 - 1, y, zr + h * q), (.6, 6.5 * (1.3 - q), .35), M['branco'], ch=.05); L.box((x0 + .6, y, zr + h * q + .5), (.3, 4.2 * (1.3 - q), .4), M['escuro'])
        L.tubo((x0 - 1, y, zr + h), (x0 - 1, y, zr + h + 5), .06, M['cinza'], 6); L.box((x0 - 1, y, zr + h + .4), (.45, .45, .45), M['lampv'])
    for y, r in ((-14, 2.2), (14, 2.2), (-22, 1.4), (22, 1.4), (-48, 1.5), (48, 1.5)):
        L.tubo((x0 - 1, y, zr), (x0 - 1, y, zr + 1.6), r * .45, M['cinza'], 12); L.esfera((x0 - 1, y, zr + 1.4 + r * .8), r, M['branco'], 20)
    # heliponto octogonal em balanço (boreste, sobre o costado)
    hx, hy, hz, R = x0 - 30, -YO + 6, zt - 3, 14.5
    oc = [Vector((hx + R * math.cos(math.pi / 8 + i * math.pi / 4), hy + R * math.sin(math.pi / 8 + i * math.pi / 4), hz)) for i in range(8)]
    L.add([tuple(p) for p in oc] + [tuple(p - Vector((0, 0, .7))) for p in oc], [tuple(range(8)), tuple(range(15, 7, -1))] + [(i, i + 8, (i + 1) % 8 + 8, (i + 1) % 8) for i in range(8)], M['heli'])
    for r_, w_ in ((10.6, .5),):
        nseg = 40
        for i in range(nseg):
            a, b = 2 * math.pi * i / nseg, 2 * math.pi * (i + 1) / nseg
            L.viga((hx + r_ * math.cos(a), hy + r_ * math.sin(a), hz + .03), (hx + r_ * math.cos(b), hy + r_ * math.sin(b), hz + .03), w_, .06, M['linhab'])
    for dx, dy, sx, sy in ((0, -1.5, 3.6, .7), (0, 1.5, 3.6, .7), (0, 0, .7, 3)):
        L.box((hx + dx, hy + dy, hz + .04), (sx, sy, .07), M['linhab'])
    for i in range(8):
        a, b = oc[i], oc[(i + 1) % 8]; ext = lambda p: p + (p - Vector((hx, hy, hz))).normalized() * 1.6 + Vector((0, 0, .3))
        L.viga(ext(a), ext(b), .1, .1, M['cinza']); L.viga(a, ext(a), .1, .1, M['cinza'])
        L.tubo(a.lerp(Vector((hx, hy, hz)), .25) - Vector((0, 0, .7)), (hx + 4 * math.cos(i * math.pi / 4), hy + 5 + 3 * math.sin(i * math.pi / 4), DECK), .32, M['branco'], 10)
        for q in (0, .33, .66):
            c = a.lerp(b, q); L.box(c + Vector((0, 0, .12)), (.3, .3, .24), M['lampg'])
    # botes salva-vidas laranja em turcos
    for s in (-1, 1):
        for i in range(4):
            bx, by, bz = x0 - 9 + i * 0 - 10 - i * 13, s * (YO - 2.5), DECK + 6
            if s < 0 and i in (0, 1):
                continue
            L.tanque((bx - 3.6, by, bz), (bx + 3.6, by, bz), 1.6, M['laranja'], 16); L.box((bx, by, bz + 1.5), (4.2, 1.9, 1.0), M['laranja'], ch=.3)
            for q in (-3.4, 3.4):
                L.viga((bx + q, by - s * 3, DECK), (bx + q, by - s * 3, bz + 3.6), .4, .5, M['branco']); L.viga((bx + q, by - s * 3, bz + 3.6), (bx + q, by, bz + 3.6), .4, .5, M['branco']); L.tubo((bx + q, by, bz + 3.5), (bx + q, by, bz + 1.4), .06, M['preto'], 5)
    L.objeto(pai)
    return Vector((x0, 0, zt))


def conves(pai, M):
    L = Lote('Conves'); rnd = random.Random(382)
    # chaminés em par
    for s in (-1, 1):
        cx, cy = -62, s * 47
        L.box((cx, cy, DECK + 9), (22, 13, 18), M['branco'], ch=.4); L.box((cx, cy, DECK + 19.5), (20, 11, 3.4), M['escuro'], ch=.4)
        for i in range(6):
            L.tubo((cx - 7.5 + i * 3, cy, DECK + 20), (cx - 7.9 + i * 3, cy, DECK + 26), .85, M['escuro'], 14)
        for zz in (5, 10, 15):
            for i in range(5):
                L.box((cx - 8 + i * 4, cy - s * 6.55, DECK + zz), (2.8, .2, 2.4), M['escuro'])
            L.corrimao([(cx - 12, cy - s * 7.6, DECK + zz + 2.6), (cx + 12, cy - s * 7.6, DECK + zz + 2.6)], M['corr'], 1.1, 2.4); L.box((cx, cy - s * 7.1, DECK + zz + 2.5), (24, 1.2, .12), M['grade'])
    # casaria do tubo (fábrica de dutos) no centro
    L.box((-22, 0, DECK + 5), (76, 34, 10), M['cinza'], ch=.4); L.box((-22, 0, DECK + 10.4), (78, 36, .6), M['escuro'], ch=.1)
    for i in range(17):
        for s in (-1, 1):
            L.box((-58 + i * 4.5, s * 17.15, DECK + 5), (.5, .5, 9.6), M['escuro'], ch=.06)
    for i in range(12):
        L.box((-54 + i * 6, rnd.choice((-9, 0, 9)), DECK + 11.8), (3.2, 3.2, 2.2), M['branco'], ch=.15); L.tubo((-54 + i * 6, 4, DECK + 10.6), (-54 + i * 6, 4, DECK + 12.8), .7, M['cano'], 12)
    # contêineres
    for bx, by in ((-100, 44), (-118, 44), (-100, -44), (-118, -44), (-84, 30), (12, 47), (12, -47), (-5, 47), (-5, -47), (-30, 47), (-30, -48)):
        for i in range(4):
            for j in range(rnd.randint(1, 3)):
                L.box((bx, by - 4.2 + i * 2.75, DECK + 1.35 + j * 2.62), (12.2, 2.44, 2.59), rnd.choice(M['cont']), ch=.05)
                for q in (-1, 1):
                    L.box((bx + q * 6.12, by - 4.2 + i * 2.75, DECK + 1.35 + j * 2.62), (.06, .08, 2.3), M['escuro'])
    # redes de tubulação e miudezas ao longo do convés
    for s in (-1, 1):
        for k in range(5):
            L.tubo((XP + 30, s * (54 + k * .7), DECK + .8), (XS - 45, s * (54 + k * .7), DECK + .8), .24, M[('cano', 'cano2', 'cano3', 'cano', 'cano')[k]], 8, tampa=False)
        for x in range(int(XP) + 30, int(XS) - 45, 7):
            L.box((x, s * 55.4, DECK + .35), (.25, 4, .5), M['escuro'])
        for i in range(60):
            x = rnd.uniform(XP + 15, XS - 50); y = s * rnd.uniform(21, 52); a, b, c = rnd.uniform(.8, 4), rnd.uniform(.8, 3), rnd.uniform(.6, 2.6)
            L.box((x, y, DECK + c / 2), (a, b, c), M[rnd.choice(('cinza', 'escuro', 'branco', 'modulo3', 'amarelo', 'vermelho'))], ch=.08)
        for x in range(int(XP) + 20, int(XR) - 20, 24):   # cabeços e postes de luz
            for q in (-.8, .8):
                L.tubo((x + q, s * 59.6, DECK), (x + q, s * 59.6, DECK + 1.1), .35, M['escuro'], 10)
            L.tubo((x + 6, s * 58.4, DECK), (x + 6, s * 58.4, DECK + 9), .14, M['branco'], 7); L.box((x + 6, s * 57.6, DECK + 9), (.6, 1.6, .3), M['lamp'])
    # JLS: duas vigas basculantes de 170 m deitadas na popa
    for s in (-1, 1):
        y = s * 24; p0, p1 = (XP - 28, y, DECK + 9), (XP - 28 + 170, y, DECK + 9)
        L.trelica(p0, p1, 7.5, 8.5, 19, .75, M['amarelo'], .42, nt=12)
        for q in (0, 1):
            L.box((XP + 6 + q * 9, y, DECK + 2.4), (5, 12, 4.8), M['escuro'], ch=.3)
        L.tubo((XP + 5, y - 7, DECK + 5), (XP + 5, y + 7, DECK + 5), 1.9, M['aco'], 24)
        L.box((XP + 100, y, DECK + 2.2), (4, 10, 4.4), M['escuro'], ch=.3); L.box((XP + 55, y, DECK + 2.2), (4, 10, 4.4), M['escuro'], ch=.3)
        L.box((XP - 28, y, DECK + 9), (5, 9.5, 10), M['vermelho'], ch=.4)
    # guindastes: o grande vermelho na popa/bombordo e os de convés
    guindaste(L, M, (XP + 26, 47, DECK), 20, 128, math.radians(24), math.radians(-14), M['vermelho'], 8.5)
    guindaste(L, M, (-84, -50, DECK), 16, 62, math.radians(38), math.radians(35), M['amarelo'], 3.8)
    guindaste(L, M, (6, 38, DECK), 15, 46, math.radians(32), math.radians(200), M['branco'], 2.8)
    guindaste(L, M, (6, -38, DECK), 15, 46, math.radians(40), math.radians(150), M['branco'], 2.8)
    L.objeto(pai)


# ================================================================ TLS: 16 vigas (8 pares)
PARES_X = [PX - 39, PX - 13, PX + 13, PX + 39]
YPEGA = 17.5         # onde a garra segura a perna do topside


def tls(pais, topos, M):
    """16 vigas-caixão horizontais: 4 pares por bordo. Cada par termina num garfo (yoke) que agarra a perna,
    apoiado em 4 cilindros de içamento. 'topo' = pai da parte que sobe com a plataforma."""
    zv = DECK + 5.2; am, es, ac = M['amarelo'], M['escuro'], M['aco']
    for s, pai, topo in zip((-1, 1), pais, topos):
        L, U = Lote('TLS'), Lote('TLS_sobe'); T = Lote('Trilhos')
        for y in (35, 41, 49, 57):      # trilhos longitudinais
            T.perfil_i((XS + 4, s * y, DECK + .7), (XR - 26, s * y, DECK + .7), 1.8, 1.4, es)
        T.objeto()
        for p, x in enumerate(PARES_X):
            for q in (-1, 1):
                xv = x + q * 4.3
                ya, yb = s * (YPEGA + 5.0), s * 60.0
                L.box((xv, (ya + yb) / 2, zv), (3.4, abs(yb - ya), 5.2), am, ch=.18)          # viga-caixão
                for k in range(14):                                                          # enrijecedores
                    yy = ya + (yb - ya) * (k + .5) / 14
                    for o in (-1, 1):
                        L.box((xv + o * 1.78, yy, zv), (.18, .28, 4.7), am)
                L.box((xv, (ya + yb) / 2, zv + 2.72), (2.6, abs(yb - ya) - 1, .14), M['grade'])
                L.corrimao([(xv + q * 1.55, ya, zv + 2.7), (xv + q * 1.55, yb, zv + 2.7)], M['corr'], 1.1, 2.0, .045)
                for y in (35, 41, 49, 57):                                                   # patins e rodas
                    L.box((xv, s * y, DECK + 2.05), (4.4, 3.4, 1.3), es, ch=.15)
                    for o in (-1, 1):
                        L.tubo((xv + o * 2.25, s * y, DECK + 2.0), (xv + o * 2.6, s * y, DECK + 2.0), .5, ac, 14)
                # cilindros de compensação de ondas: horizontais, na lateral da viga
                for o in (0, 1):
                    yy = s * (30 + o * 1.0); xx = xv + q * 2.55; zz = zv - 1.1 + o * 2.1
                    L.tubo((xx, s * 45, zz), (xx, s * 34, zz), .62, M['modulo3'], 20); L.tubo((xx, s * 34, zz), (xx, s * 25.5, zz), .36, M['cromo'], 18)
                    L.tubo((xx, s * 34.4, zz), (xx, s * 33.6, zz), .78, es, 20); L.box((xx - q * .4, s * 25.2, zz), (1.6, 1.0, 1.2), es, ch=.1); L.box((xx - q * .4, s * 45.4, zz), (1.6, 1.2, 1.4), es, ch=.1)
                # mangueiras hidráulicas em catenária
                for h in range(5):
                    a = Vector((xv - q * 1.2 + h * .14, s * 40, zv + 3.0)); b = Vector((xv - q * 1.2 + h * .14, s * 24, zv + 3.0)); ant = a
                    for i in range(1, 11):
                        t = i / 10; c = a.lerp(b, t); c.z += .28 * math.sin(t * math.pi * 4 + h) - .1; L.tubo(ant, c, .075, M['borracha'], 6, tampa=False); ant = c
                L.box((xv, ya - s * .1, zv), (3.7, .5, 5.5), es, ch=.12)
                # faixas zebradas na ponta
                for k in range(6):
                    L.box((xv - 1.5 + k * .62, ya - s * .38, zv + 2.2), (.31, .06, .6), M['preto'] if k % 2 else M['corr'])
            # cabeçote que une o par + 4 cilindros verticais de içamento
            yc = s * (YPEGA + 5.6)
            L.box((x, yc, zv - 1.2), (12.8, 6.4, 2.0), es, ch=.25); L.box((x, yc, zv + .1), (5.0, 6.0, .7), am, ch=.12)
            for ox in (-1.75, 1.75):
                for oy in (-1.75, 1.75):
                    L.tubo((x + ox, yc + oy, zv + .1), (x + ox, yc + oy, zv + 3.7), 1.02, M['modulo3'], 26); L.tubo((x + ox, yc + oy, zv + 3.5), (x + ox, yc + oy, zv + 4.0), 1.18, es, 26)
                    for a in range(10):
                        an = a * math.pi / 5; L.tubo((x + ox + 1.02 * math.cos(an), yc + oy + 1.02 * math.sin(an), zv + 4.0), (x + ox + 1.02 * math.cos(an), yc + oy + 1.02 * math.sin(an), zv + 4.14), .085, ac, 6)
                    U.tubo((x + ox, yc + oy, zv - .6), (x + ox, yc + oy, zv + 5.0), .72, M['cromo'], 26)
                    U.tubo((x + ox, yc + oy, zv + 4.75), (x + ox, yc + oy, zv + 5.1), .95, ac, 24)
            # garfo (yoke) em ferradura abraçando a perna
            zg = zv + 6.0
            U.box((x, yc + s * .3, zg), (6.6, 5.8, 1.9), am, ch=.25)
            for o in (-1, 1):
                U.box((x + o * 2.55, s * YPEGA - s * .2, zg), (1.35, 5.6, 1.9), am, ch=.2)
                U.box((x + o * 1.8, s * YPEGA, zg), (.35, 3.2, 1.6), M['borracha'], ch=.08)
                U.tubo((x + o * 3.4, s * YPEGA, zg), (x + o * 2.2, s * YPEGA, zg), .5, M['cromo'], 16)
                U.box((x + o * 2.55, s * (YPEGA - 3.1), zg), (1.36, .1, 1.4), M['vermelho'])
            # racks de acumuladores de nitrogênio atrás
            for i in range(9):
                for j in range(3):
                    L.tubo((x - 4.4 + i * 1.1, s * (52 + j * 1.1), zv + 2.9), (x - 4.4 + i * 1.1, s * (52 + j * 1.1), zv + 6.2), .42, M['branco'] if j else M['cano3'], 12); L.esfera((x - 4.4 + i * 1.1, s * (52 + j * 1.1), zv + 6.2), .42, M['branco'] if j else M['cano3'], 10)
            L.box((x, s * 53.1, zv + 4.2), (10.6, 3.9, .18), es); L.box((x, s * 53.1, zv + 2.75), (11, 4.4, .3), es)
            L.box((x + 8.7, s * 38, DECK + 4), (4.2, 5, 5), M['branco'], ch=.15); L.box((x + 8.7, s * 35.45, DECK + 4.8), (3.4, .1, 1.2), M['vidro'])
            for o in (-1, 1):
                L.tubo((x + o * 6.6, s * 33.5, DECK), (x + o * 6.6, s * 33.5, zv + 7), .13, M['branco'], 7); L.box((x + o * 6.6, s * 32.9, zv + 7), (.8, .9, .5), M['lamp'])
        L.objeto(pai); U.objeto(topo)
    return zv


# ================================================================ plataforma
ZCORTE = DECK + 6.0          # altura do corte das pernas
ZTOP = DECK + 15.6           # fundo do topside


def jaqueta(pai, M, fundo=-95):
    """jaqueta de aço treliçada: 8 pernas inclinadas, X em todas as faces, conexões, defensas e atracadouro"""
    L = Lote('Jaqueta'); m = M['jaqueta']
    zs = [ZCORTE, -4, -26, -52, fundo]
    def p(i, s, z):
        k = (ZCORTE - z) / 100; x = PARES_X[i] - PX; return Vector((PX + x * (1 + .16 * k), s * (YPEGA - .0) * (1 + .42 * k), z))
    for i in range(4):
        for s in (-1, 1):
            L.tubo(p(i, s, ZCORTE), p(i, s, fundo), 1.45, m, 24)
            L.tubo(p(i, s, ZCORTE - .6), p(i, s, ZCORTE), 1.62, M['aco'], 24)
            L.tubo(p(i, s, 3.2), p(i, s, -2.5), 1.56, M['escuro'], 24, tampa=False)   # zona de respingo
            for z in zs[1:]:
                L.tubo(p(i, s, z + 1.8), p(i, s, z - 1.8), 1.75, m, 20)
    for z0, z1 in zip(zs, zs[1:]):
        for s in (-1, 1):
            for i in range(3):
                if z0 == ZCORTE:
                    L.tubo(p(i, s, z0 - 6), p(i + 1, s, z1), .55, m, 12); L.tubo(p(i + 1, s, z0 - 6), p(i, s, z1), .55, m, 12)
                else:
                    L.tubo(p(i, s, z0), p(i + 1, s, z1), .62, m, 12); L.tubo(p(i + 1, s, z0), p(i, s, z1), .62, m, 12)
                L.tubo(p(i, s, z1), p(i + 1, s, z1), .7, m, 12)
        for i in range(4):
            a = z0 - 6 if z0 == ZCORTE else z0
            L.tubo(p(i, -1, a), p(i, 1, z1), .6, m, 12); L.tubo(p(i, 1, a), p(i, -1, z1), .6, m, 12); L.tubo(p(i, -1, z1), p(i, 1, z1), .7, m, 12)
    for i in range(3):   # travamento de topo e condutores
        for s in (-1, 1):
            L.tubo(p(i, s, ZCORTE - 6), p(i + 1, s, ZCORTE - 6), .55, m, 12)
    for a in range(4):
        for b in range(3):
            x, y = PX - 6 + a * 4, -4 + b * 4; L.tubo((x, y, fundo), (x, y, ZCORTE - 1), .48, M['cano3'] if (a + b) % 3 == 0 else M['aco'], 14)
    L.box((PX, 0, ZCORTE - 6), (18, 13, .4), M['grade']); L.corrimao([(PX - 9, -6.5, ZCORTE - 5.8), (PX + 9, -6.5, ZCORTE - 5.8), (PX + 9, 6.5, ZCORTE - 5.8), (PX - 9, 6.5, ZCORTE - 5.8)], M['corr'], fecha=True)
    # atracadouro de barcos na face externa
    x = PARES_X[3] + 3.4
    for y in (-7, -3.5, 0, 3.5, 7):
        L.tubo((x, y, -3), (x, y, 7), .3, M['corr'], 10)
    for z in (0, 3.5, 6.6):
        L.tubo((x, -8, z), (x, 8, z), .35, M['corr'], 10)
    L.objeto(pai)
    return [(p(i, s, 0).x, p(i, s, 0).y, 1.6) for i in range(4) for s in (-1, 1)]


def topside(pai, M, det=1.0):
    """parte de cima completa: tocos das pernas, treliça de base, 4 conveses, módulos, vasos, tubulação, torre, flare, heliponto"""
    L = Lote('Topside'); rnd = random.Random(31); W, H = 88.0, 44.0; hx, hy = W / 2, H / 2
    for x in PARES_X:                       # tocos cortados com anel de reforço (a garra pega embaixo do anel)
        for s in (-1, 1):
            L.tubo((x, s * YPEGA, ZCORTE + .05), (x, s * YPEGA, ZTOP), 1.45, M['jaqueta'], 24); L.tubo((x, s * YPEGA, ZCORTE + .05), (x, s * YPEGA, ZCORTE + .5), 1.62, M['aco'], 24)
            L.tubo((x, s * YPEGA, ZTOP - 3.2), (x, s * YPEGA, ZTOP - 2.2), 2.5, M['aco'], 24)
            for a in range(8):
                an = a * math.pi / 4; L.box((x + 1.95 * math.cos(an), s * YPEGA + 1.95 * math.sin(an), ZTOP - 1.2), (1.0, .14, 2.0), M['aco'], rz=an)
    alt = [ZTOP, ZTOP + 9, ZTOP + 17, ZTOP + 25]
    for k, z in enumerate(alt):
        ex = 1.5 if k in (1, 3) else 0
        L.box((PX, 0, z + .35), (W + ex * 2, H + ex * 2, .7), M['escuro'], ch=.08); L.box((PX, 0, z + .74), (W + ex * 2 - .6, H + ex * 2 - .6, .08), M['grade'])
        for s in (-1, 1):
            L.perfil_i((PX - hx - ex, s * (hy + ex), z), (PX + hx + ex, s * (hy + ex), z), .7, 1.5, M['estrut']); L.perfil_i((PX + s * (hx + ex), -hy - ex, z), (PX + s * (hx + ex), hy + ex, z), .7, 1.5, M['estrut'])
        for i in range(-7, 8):             # transversinas por baixo
            L.perfil_i((PX + i * 6, -hy, z - .5), (PX + i * 6, hy, z - .5), .5, 1.1, M['estrut'])
        c = [(PX - hx - ex, -hy - ex, z + .75), (PX + hx + ex, -hy - ex, z + .75), (PX + hx + ex, hy + ex, z + .75), (PX - hx - ex, hy + ex, z + .75)]
        L.corrimao(c, M['corr'], 1.2, 2.0, .05, True)
        for i in range(12):
            for s in (-1, 1):
                L.box((PX - hx + 4 + i * 7.3, s * (hy + ex - .3), z - .9), (1.1, .3, .25), M['lamp'])
    for k in range(3):                     # pórticos treliçados entre conveses
        z0, z1 = alt[k] + .7, alt[k + 1]
        for s in (-1, 1):
            nx = 8
            for i in range(nx + 1):
                x = PX - hx + 1 + i * (W - 2) / nx; L.tubo((x, s * (hy - .6), z0), (x, s * (hy - .6), z1), .42, M['estrut'], 10)
                if i < nx:
                    x2 = x + (W - 2) / nx; a, b = (x, x2) if i % 2 else (x2, x); L.tubo((a, s * (hy - .6), z0), (b, s * (hy - .6), z1), .3, M['estrut'], 8)
            for j in range(5):
                y = -hy + 1 + j * (H - 2) / 4; L.tubo((PX + s * (hx - .6), y, z0), (PX + s * (hx - .6), y, z1), .42, M['estrut'], 10)
                if j < 4:
                    y2 = y + (H - 2) / 4; a, b = (y, y2) if j % 2 else (y2, y); L.tubo((PX + s * (hx - .6), a, z0), (PX + s * (hx - .6), b, z1), .3, M['estrut'], 8)
        # recheio: módulos, vasos, painéis
        cor = ('modulo', 'modulo2', 'modulo3', 'branco', 'cinza')
        x = PX - hx + 3
        while x < PX + hx - 8:
            wx = rnd.uniform(6, 12); wx = min(wx, PX + hx - 3 - x)
            for s in (-1, 1):
                t = rnd.random(); yb = s * rnd.uniform(11, 14); h = z1 - z0 - 1.2
                if t < .55:
                    L.box((x + wx / 2, yb, z0 + h * .46), (wx - .8, rnd.uniform(7, 10), h * .9), M[rnd.choice(cor)], ch=.12)
                    ys = yb + s * 5.05
                    for q in range(int(wx / 1.4)):
                        L.box((x + .9 + q * 1.4, ys, z0 + h * .46), (.18, .25, h * .86), M['escuro'])
                    if rnd.random() < .6:
                        L.box((x + wx / 2, ys, z0 + h * .62), (wx * .6, .12, 1.1), M['jan'])
                    else:
                        L.box((x + wx / 2, ys, z0 + 1.7), (1.4, .16, 2.4), M['vermelho'])
                else:
                    r = rnd.uniform(1.3, 2.1); L.tanque((x + 1.8, yb, z0 + r + 1.1), (x + wx - 1.8, yb, z0 + r + 1.1), r, M[rnd.choice(('branco', 'cano', 'modulo2'))])
                    for q in (.25, .75):
                        L.box((x + wx * q, yb, z0 + .7), (.6, r * 1.8, 1.4), M['escuro'])
                    L.tubo((x + wx / 2, yb, z0 + 2 * r + 1), (x + wx / 2, yb, z1 - .3), .28, M['cano2'], 10)
            x += wx
        L.box((PX, 0, z0 + 3.4), (W - 12, 14, 6.6), M['escuro'])
        for s in (-1, 1):                  # feixes de tubulação na fachada
            for q in range(7):
                z = z1 - 1.6 - q * .42; mm = M[('cano', 'cano3', 'cano', 'cano2', 'cano', 'modulo3', 'cano')[q]]
                L.tubo((PX - hx + 2 + rnd.uniform(0, 12), s * (hy + .1), z), (PX + hx - 2 - rnd.uniform(0, 16), s * (hy + .1), z), rnd.uniform(.12, .2), mm, 8)
            for q in range(16):
                xx = PX - hx + rnd.uniform(2, W - 2); L.tubo((xx, s * (hy + .35), z0 - .5), (xx, s * (hy + .35), z1), rnd.uniform(.1, .26), M[rnd.choice(('cano', 'cano2', 'cano3', 'cano'))], 8)
            xe = PX + s * (hx - 12); a, b = (xe - 5, xe + 5) if k % 2 else (xe + 5, xe - 5)   # escadas externas
            L.escada((a, s * (hy + 2.3), z0), (b, s * (hy + 2.3), z1 + .7), 1.2, M['grade'], M['corr'])
            for q in (a, b):
                L.box((q, s * (hy + 2.2), z0 if q == a else z1 + .7), (2.6, 2.2, .14), M['grade'])
    zt = alt[3] + .8
    # ---------------- convés superior: alojamento + heliponto (lado +X), torre no meio, flare no lado -X
    ax = PX + hx - 13
    for k in range(5):
        L.box((ax, 0, zt + 1.6 + k * 3.2), (22, 34 - k * 1.0, 3.1), M['branco'], ch=.12)
        for s in (-1, 1):
            L.box((ax + s * 11.05, 0, zt + 1.9 + k * 3.2), (.12, 30 - k, 1.1), M['jan']); L.box((ax, s * (17.05 - k * .5), zt + 1.9 + k * 3.2), (19, .12, 1.1), M['jan'])
        L.box((ax, 0, zt + 3.2 + k * 3.2), (24, 36 - k, .15), M['cinza']); L.corrimao([(ax - 12, -18 + k * .5, zt + 3.27 + k * 3.2), (ax + 12, -18 + k * .5, zt + 3.27 + k * 3.2), (ax + 12, 18 - k * .5, zt + 3.27 + k * 3.2), (ax - 12, 18 - k * .5, zt + 3.27 + k * 3.2)], M['corr'], fecha=True, passo=2.6)
    hz, R = zt + 19.5, 12.5; hx_ = ax + 6
    oc = [Vector((hx_ + R * math.cos(math.pi / 8 + i * math.pi / 4), R * math.sin(math.pi / 8 + i * math.pi / 4), hz)) for i in range(8)]
    L.add([tuple(p) for p in oc] + [tuple(p - Vector((0, 0, .8))) for p in oc], [tuple(range(8)), tuple(range(15, 7, -1))] + [(i, i + 8, (i + 1) % 8 + 8, (i + 1) % 8) for i in range(8)], M['heli'])
    for i in range(36):
        a, b = 2 * math.pi * i / 36, 2 * math.pi * (i + 1) / 36; L.viga((hx_ + 9 * math.cos(a), 9 * math.sin(a), hz + .03), (hx_ + 9 * math.cos(b), 9 * math.sin(b), hz + .03), .45, .06, M['linhab'])
    for dx, dy, sx, sy in ((0, -1.4, 3.4, .6), (0, 1.4, 3.4, .6), (0, 0, .6, 2.8)):
        L.box((hx_ + dx, dy, hz + .04), (sx, sy, .07), M['linhab'])
    for i in range(8):
        a = oc[i]; e = a + (a - Vector((hx_, 0, hz))).normalized() * 1.6 + Vector((0, 0, .3)); f = oc[(i + 1) % 8]; f = f + (f - Vector((hx_, 0, hz))).normalized() * 1.6 + Vector((0, 0, .3))
        L.viga(a, e, .1, .1, M['cinza']); L.viga(e, f, .1, .1, M['cinza']); L.tubo(a.lerp(Vector((hx_, 0, hz)), .2) - Vector((0, 0, .8)), (ax + 8 * (1 if math.cos(math.pi / 8 + i * math.pi / 4) > 0 else -1), 10 * math.sin(math.pi / 8 + i * math.pi / 4), zt + 16), .28, M['branco'], 8)
        L.box(a + Vector((0, 0, .15)), (.35, .35, .3), M['lampg'])
    # torre de perfuração
    tx = PX - 6
    L.box((tx, 0, zt + 3), (17, 17, 6), M['modulo'], ch=.2); L.box((tx, 0, zt + 6.2), (19, 19, .5), M['escuro']); L.corrimao([(tx - 9.4, -9.4, zt + 6.4), (tx + 9.4, -9.4, zt + 6.4), (tx + 9.4, 9.4, zt + 6.4), (tx - 9.4, 9.4, zt + 6.4)], M['corr'], fecha=True)
    L.trelica((tx, 0, zt + 6.4), (tx, 0, zt + 58), 13, 13, 13, .42, M['vermelho'], .2, 4.6, 4.6, 10)
    L.box((tx, 0, zt + 58.6), (6.5, 6.5, 1.2), M['branco'], ch=.1); L.corrimao([(tx - 3.2, -3.2, zt + 59.2), (tx + 3.2, -3.2, zt + 59.2), (tx + 3.2, 3.2, zt + 59.2), (tx - 3.2, 3.2, zt + 59.2)], M['corr'], fecha=True)
    L.tubo((tx, 0, zt + 59), (tx, 0, zt + 66), .12, M['branco'], 6); L.box((tx, 0, zt + 66), (.7, .7, .7), M['lampv'])
    L.box((tx, 0, zt + 30), (2.2, 2.2, 3.6), M['amarelo'], ch=.2)
    for q in range(6):
        L.tubo((tx - .6 + q * .24, 0, zt + 32), (tx - .6 + q * .24, 0, zt + 58), .04, M['preto'], 4, tampa=False)
    L.box((tx + 5.5, 6.8, zt + 34), (5, 1.4, 2.6), M['branco'], ch=.1)     # plataforma do torrista
    # lança do flare
    f0 = Vector((PX - hx + 2, -12, zt + 1)); f1 = f0 + Vector((-46, -26, 44))
    L.trelica(f0, f1, 5, 5, 15, .3, M['vermelho'], .15, 1.8, 1.8); L.tubo(f0, f1 + (f1 - f0).normalized() * 4, .4, M['cano'], 10); L.tubo(f1 + (f1 - f0).normalized() * 3.5, f1 + (f1 - f0).normalized() * 6, .8, M['escuro'], 12)
    # módulos, chaminés de turbina, guindastes de pedestal
    for (mx, my, sx, sy, sz, c) in ((PX - 34, 9, 14, 16, 8, 'modulo3'), (PX - 34, -9, 12, 12, 6, 'modulo2'), (PX - 20, -15, 9, 9, 10, 'modulo'), (PX + 11, 14, 10, 11, 7, 'modulo2'), (PX + 11, -14, 10, 11, 9, 'modulo')):
        L.box((mx, my, zt + sz / 2), (sx, sy, sz), M[c], ch=.18); L.corrimao([(mx - sx / 2, my - sy / 2, zt + sz), (mx + sx / 2, my - sy / 2, zt + sz), (mx + sx / 2, my + sy / 2, zt + sz), (mx - sx / 2, my + sy / 2, zt + sz)], M['corr'], fecha=True)
        for q in range(4):
            L.box((mx - sx / 2 + (q + .5) * sx / 4, my, zt + sz + .8), (1.6, 2.4, 1.5), M['cinza'], ch=.1)
        for q in range(int(sx / 1.5)):
            for s in (-1, 1):
                L.box((mx - sx / 2 + .8 + q * 1.5, my + s * (sy / 2 + .08), zt + sz / 2), (.2, .2, sz * .94), M['escuro'])
    for q in range(3):
        L.tubo((PX - 38 + q * 4.2, 12, zt + 8), (PX - 38 + q * 4.2, 12, zt + 19), 1.15, M['aco'], 18); L.tubo((PX - 38 + q * 4.2, 12, zt + 18.6), (PX - 38 + q * 4.2, 12, zt + 19.4), 1.35, M['escuro'], 18)
    guindaste(L, M, (PX - 18, 19, zt), 10, 40, math.radians(48), math.radians(150), M['amarelo'], 2.4)
    guindaste(L, M, (PX + 16, -19, zt), 10, 36, math.radians(36), math.radians(-150), M['amarelo'], 2.4)
    for s in (-1, 1):                      # baleeiras
        for i in range(3):
            bx = PX + 14 + i * 9; L.tanque((bx - 2.6, s * (hy + 3.4), alt[2] + 2), (bx + 2.6, s * (hy + 3.4), alt[2] + 2), 1.3, M['laranja'], 14); L.box((bx, s * (hy + 3.4), alt[2] + 3.2), (3, 1.5, .8), M['laranja'], ch=.2)
            for q in (-2.6, 2.6):
                L.viga((bx + q, s * hy, alt[2] + 5), (bx + q, s * (hy + 3.6), alt[2] + 5), .3, .4, M['corr'])
    L.objeto(pai)
    return zt


# ================================================================ propulsores azimutais (12)
def propulsores(pai, M):
    L = Lote('Propulsores'); H = []; pos = []
    for s in (-1, 1):
        pos += [(XR - 34, s * 45.7), (XR - 74, s * 45.7), (XS - 20, s * 45), (XP + 78, s * 45), (XP + 40, s * 50), (XP + 20, s * 24)]
    for i, (x, y) in enumerate(pos):
        a = math.radians((25, -35, 60, 15, -50, 40)[i % 6]) * (1 if y > 0 else -1); d = Vector((math.cos(a), math.sin(a), 0)); c = Vector((x, y, FUNDO - 5.2))
        L.tubo((x, y, FUNDO + .2), (x, y, FUNDO - 1.2), 2.6, M['escuro'], 24); L.tubo((x, y, FUNDO), (x, y, FUNDO - 4.4), 1.15, M['cinza'], 20, .95)
        L.tanque(c - d * 2.4, c + d * 1.6, 1.15, M['cinza'], 20)
        # duto (nozzle) com perfil
        lat = Vector((-d.y, d.x, 0)); up = Vector((0, 0, 1)); n = 36; prof = [(-1.5, 2.45), (-1.2, 2.75), (.6, 2.8), (1.6, 2.5), (1.5, 2.38), (0, 2.25), (-1.4, 2.3)]
        o = c - d * 3.0; vs = [tuple(o + d * px + (lat * math.cos(2 * math.pi * k / n) + up * math.sin(2 * math.pi * k / n)) * r) for px, r in prof for k in range(n)]
        m_ = len(prof); L.add(vs, [(u * n + k, u * n + (k + 1) % n, ((u + 1) % m_) * n + (k + 1) % n, ((u + 1) % m_) * n + k) for u in range(m_) for k in range(n)], M['vermelho'], True)
        for q in range(4):
            an = q * math.pi / 2 + .5; v = lat * math.cos(an) + up * math.sin(an); L.viga(o + v * .9 + d * .9, o + v * 2.4 + d * .9, .6, .12, M['cinza'])
        P = Lote(f'Helice{i}')
        for q in range(4):
            an = q * math.pi / 2; vs = []
            for r, larg, tw in ((.5, .5, 1.1), (1.0, .95, .85), (1.6, 1.15, .62), (2.1, .8, .5), (2.24, .3, .45)):
                for e in (-1, 1):
                    t = an + e * larg / 2 / r * math.sin(tw + .5); vs.append((e * larg / 2 * math.sin(tw) * .9, r * math.cos(t), r * math.sin(t)))
            P.add(vs, [(k, k + 1, k + 3, k + 2) for k in range(0, 8, 2)], M['helice'], True); P.add(vs, [(k + 2, k + 3, k + 1, k) for k in range(0, 8, 2)], M['helice'], True)
        P.tanque((-.5, 0, 0), (.4, 0, 0), .55, M['helice'], 16)
        h = P.objeto(pai, tuple(o)); h.rotation_euler.z = a; H.append((h, o, d))
    L.objeto(pai)
    return H


# ================================================================ comparações de escala
def campo(pai, M, loc, rz=0.0, z=0.0):
    L = Lote('Campo')
    L.box((0, 0, -.9), (112, 74, 1.4), M['branco'], ch=.3)
    for i in range(10):
        L.box((-47.25 + i * 10.5, 0, -.1), (10.5, 68, .24), M['gramado'] if i % 2 else M['gramado2'])
    b = M['linhab']; t = .55
    for y in (-34, 34):
        L.box((0, y, .05), (105, t, .1), b)
    for x in (-52.5, 0, 52.5):
        L.box((x, 0, .05), (t, 68, .1), b)
    for i in range(40):
        a, c = 2 * math.pi * i / 40, 2 * math.pi * (i + 1) / 40; L.viga((9.15 * math.cos(a), 9.15 * math.sin(a), .06), (9.15 * math.cos(c), 9.15 * math.sin(c), .06), t, .1, b)
    for s in (-1, 1):
        for d, w in ((16.5, 40.3), (5.5, 18.3)):
            L.box((s * (52.5 - d), 0, .05), (t, w, .1), b)
            for q in (-1, 1):
                L.box((s * (52.5 - d / 2), q * w / 2, .05), (d, t, .1), b)
        for q in (-3.66, 3.66):
            L.tubo((s * 52.5, q, 0), (s * 52.5, q, 2.44), .15, b, 8)
        L.tubo((s * 52.5, -3.66, 2.44), (s * 52.5, 3.66, 2.44), .15, b, 8)
    o = L.objeto(pai, loc); o.rotation_euler.z = rz; return o


def porta_avioes(pai, M, loc, rz=0.0):
    """porta-aviões genérico (convés em ângulo, ilha, aviões estacionados), só para comparar a largura"""
    L = Lote('PortaAvioes'); zc = 17
    P = [(-165, -34), (-60, -38), (60, -36), (120, -24), (166, -14), (166, 14), (120, 20), (60, 36), (-30, 40), (-120, 34), (-165, 24)]
    n = len(P); L.add([(x, y, zc) for x, y in P] + [(x, y, zc - 2.4) for x, y in P], [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))] + [(i, i + n, (i + 1) % n + n, (i + 1) % n) for i in range(n)], M['pista'])
    Q = [(-160, -18), (110, -19), (166, 0), (110, 19), (-160, 18)]; k = len(Q)
    L.add([(x, y * 1.05, zc - 2.3) for x, y in Q] + [(x - (12 if x > 150 else 0), y * .92, -8) for x, y in Q], [(i, i + k, (i + 1) % k + k, (i + 1) % k) for i in range(k)], M['porta'])
    def ln(a, b, w=.8):
        L.viga((*a, zc + .06), (*b, zc + .06), w, .1, M['linhab'])
    ln((-160, 6), (70, 33)); ln((-160, -12), (90, 17)); 
    for i in range(16):
        t = i / 16; ln((-160 + 240 * t, -3 + 28 * t), (-153 + 240 * t, -2.2 + 28 * t), .6)
    ln((60, -14), (164, -8), .5); ln((60, -4), (164, 2), .5)
    L.box((20, -30, zc + 6), (26, 9, 12), M['porta'], ch=.4); L.box((22, -30, zc + 13.5), (18, 10, 3), M['vidro'], ch=.2); L.trelica((18, -30, zc + 15), (18, -30, zc + 36), 3, 3, 8, .16, M['porta'], .08, 1, 1)
    rnd = random.Random(3)
    for i in range(18):
        x, y, a = (-150 + i * 11.5, -28 + rnd.uniform(-1, 1), math.radians(55)) if i < 13 else (70 + (i - 13) * 11, 27 - (i - 13) * 2.2, math.radians(-120))
        if 2 < x < 40 and y < 0:
            continue
        c, s = math.cos(a), math.sin(a); R = lambda u, v: (x + u * c - v * s, y + u * s + v * c)
        L.tubo((*R(-7, 0), zc + 1.8), (*R(5, 0), zc + 1.8), .9, M['jato'], 8); L.tubo((*R(5, 0), zc + 1.8), (*R(9, 0), zc + 1.6), .9, M['jato'], 8, .1)
        for s2 in (-1, 1):
            v = [(*R(2, s2 * .8), zc + 1.8), (*R(-4, s2 * 6), zc + 1.8), (*R(-6, s2 * 6), zc + 1.8), (*R(-5, s2 * .8), zc + 1.8)]; L.add(v, [(0, 1, 2, 3), (3, 2, 1, 0)], M['jato'])
            L.viga((*R(-6, s2 * 1.2), zc + 2), (*R(-7.5, s2 * 2), zc + 4.6), 1.8, .12, M['jato'])
    o = L.objeto(pai, loc); o.rotation_euler.z = rz; return o


# ================================================================ respingos: nuvens de gotículas + cartões macios
def respingo_mat():
    if 'Respingo' in _MC:
        return _MC['Respingo']
    m = bpy.data.materials.new('Respingo'); _MC['Respingo'] = m; t = NT(m); tc = t.n('TexCoord'); oi = t.n('ObjectInfo')
    uv = tc.outputs['Generated']; v = t.n('VectorMath', operation='DISTANCE'); t.l(uv, v.inputs[0]); v.inputs[1].default_value = (.5, .5, .5)
    ad = t.n('VectorMath', operation='ADD'); t.l(uv, ad.inputs[0]); cb = t.n('CombineXYZ'); t.l(t.m('MULTIPLY', oi.outputs['Random'], 40), cb.inputs[0]); t.l(cb.outputs[0], ad.inputs[1])
    n = t.noise(ad.outputs[0], 4.0, 8, .72, .5)
    al = t.m('MULTIPLY', t.mr(v.outputs['Value'], .05, .5, 1, 0, True), t.mr(n, .42, .72))
    d = t.n('BsdfDiffuse'); d.inputs[0].default_value = (.92, .95, .96, 1); tl = t.n('BsdfTranslucent'); tl.inputs[0].default_value = (.9, .93, .95, 1); a = t.n('AddShader'); t.l(d.outputs[0], a.inputs[0]); t.l(tl.outputs[0], a.inputs[1])
    tr = t.n('BsdfTransparent'); mx = t.n('MixShader'); t.l(t.m('MULTIPLY', al, .5), mx.inputs[0]); t.l(tr.outputs[0], mx.inputs[1]); t.l(a.outputs[0], mx.inputs[2]); t.l(mx.outputs[0], t.out.inputs[0])
    m.blend_method = 'BLEND'; m.shadow_method = 'NONE'
    return m


def respingos(pai, cam, focos, seed=1):
    """focos = [(x, y, z, raio, altura, quantidade)]"""
    rnd = random.Random(seed); me = bpy.data.meshes.new('Cartao'); me.from_pydata([(-.5, -.5, 0), (.5, -.5, 0), (.5, .5, 0), (-.5, .5, 0)], [], [(0, 1, 2, 3)]); me.materials.append(respingo_mat())
    g = Lote('Gotas')
    for x, y, z, r, h, q in focos:
        for i in range(q):
            a, k = rnd.uniform(0, 6.28), rnd.random(); o = link(bpy.data.objects.new('Resp', me)); s = r * rnd.uniform(.7, 1.5) * (1 - .3 * k)
            o.location = (x + math.cos(a) * r * k * .7, y + math.sin(a) * r * k * .7, z + h * k * .8); o.scale = (s, s * rnd.uniform(.8, 1.5), 1); o.parent = pai
            c = o.constraints.new('DAMPED_TRACK'); c.target = cam; c.track_axis = 'TRACK_Z'
        for i in range(q * 14):
            a, k = rnd.uniform(0, 6.28), rnd.random() ** .7; p = (x + math.cos(a) * r * (.4 + k), y + math.sin(a) * r * (.4 + k), z + h * rnd.random() ** 1.3 * 1.25); s = rnd.uniform(.02, .075); g.esfera(p, s, MGOTA(), 6)
    o = g.objeto(pai); return o


def MGOTA():
    return liso('Gota', '#eef6f8', .2, 0, emit='#cfe4ea', es=.25)
