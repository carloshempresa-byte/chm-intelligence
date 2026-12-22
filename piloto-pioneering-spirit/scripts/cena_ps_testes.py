"""Pioneering Spirit — 6 quadros de teste.
Uso: blender -b --factory-startup -P cena_ps_testes.py -- <saida> [amostras] [escala_res] [quadros...]"""
import bpy, sys, os, math, random, time
from mathutils import Vector, Matrix
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from lowpoly_lib import hexrgb, link, empty, Mascot, helmet_band
bpy.ops.wm.read_factory_settings(use_empty=True)
import navio_lib as N
from navio_lib import *

a = sys.argv[sys.argv.index('--') + 1:]
OUT = os.path.abspath(a[0]); AM = int(a[1]) if len(a) > 1 else 24; RES = float(a[2]) if len(a) > 2 else 1.0; SO = a[3:]
CEU = os.path.join(HERE, '..', 'build', 'ceu.hdr'); FONT = os.path.join(HERE, '..', '..', 'identidade-visual', 'assets', 'Montserrat-Black.ttf')
os.makedirs(OUT, exist_ok=True); T0 = time.time()
sc = bpy.context.scene; r = sc.render; r.engine = 'BLENDER_EEVEE'
r.resolution_x, r.resolution_y = 1080, 1920; r.resolution_percentage = int(RES * 100); r.fps = 30
r.image_settings.file_format = 'PNG'; r.image_settings.color_mode = 'RGB'
e = sc.eevee; e.taa_render_samples = AM
e.use_soft_shadows = True; e.shadow_cascade_size = '4096'; e.shadow_cube_size = '1024'; e.use_shadow_high_bitdepth = True
e.use_gtao = True; e.gtao_distance = 6; e.gtao_factor = 1.2; e.use_gtao_bent_normals = True; e.use_gtao_bounce = True
e.use_bloom = True; e.bloom_threshold = 1.0; e.bloom_intensity = .06; e.bloom_radius = 6; e.bloom_color = hexrgb('#ffe0b8')[:3]
e.use_ssr = True; e.use_ssr_refraction = False; e.ssr_quality = .5; e.ssr_max_roughness = .5; e.ssr_thickness = 2.5; e.ssr_border_fade = .1
e.use_volumetric_lights = False
sc.view_settings.view_transform = 'Filmic'; sc.view_settings.look = 'High Contrast'

# ---------------------------------------------------------------- mundo: panorama de nuvens volumétricas
w = bpy.data.worlds.new('Ceu'); sc.world = w; w.use_nodes = True; nt = w.node_tree; bg = nt.nodes['Background']
tc = nt.nodes.new('ShaderNodeTexCoord'); mp = nt.nodes.new('ShaderNodeMapping'); env = nt.nodes.new('ShaderNodeTexEnvironment')
env.image = bpy.data.images.load(CEU); env.interpolation = 'Cubic'; nt.links.new(tc.outputs['Generated'], mp.inputs[0]); nt.links.new(mp.outputs[0], env.inputs[0])
hs = nt.nodes.new('ShaderNodeHueSaturation'); nt.links.new(env.outputs[0], hs.inputs['Color']); mxw = nt.nodes.new('ShaderNodeMixRGB'); mxw.inputs[0].default_value = 0; nt.links.new(hs.outputs[0], mxw.inputs[1]); nt.links.new(mxw.outputs[0], bg.inputs[0])
sd = bpy.data.lights.new('Sol', 'SUN'); sd.angle = math.radians(1.2); sd.shadow_cascade_count = 4; sd.shadow_cascade_fade = .1; sd.use_contact_shadow = True; sd.contact_shadow_distance = 1.0; sd.contact_shadow_thickness = .3
sol = link(bpy.data.objects.new('Sol', sd))
rd = bpy.data.lights.new('Recorte', 'SUN'); rd.use_shadow = False; rec = link(bpy.data.objects.new('Recorte', rd))


def luz(az, el=9, forca=6.0, cor='#ffb878', mundo=1.0, sat=1.0, rec_f=0.0, rec_az=0.0, rec_cor='#a9c8f0'):
    """az = azimute do sol em graus (0 = +X). O panorama gira junto."""
    mp.inputs['Rotation'].default_value = (0, 0, -math.radians(az)); bg.inputs[1].default_value = mundo; hs.inputs['Saturation'].default_value = sat
    d = Vector((math.cos(math.radians(az)) * math.cos(math.radians(el)), math.sin(math.radians(az)) * math.cos(math.radians(el)), math.sin(math.radians(el))))
    sol.rotation_euler = d.to_track_quat('Z', 'Y').to_euler(); sd.energy = forca; sd.color = hexrgb(cor)[:3]
    d = Vector((math.cos(math.radians(rec_az)), math.sin(math.radians(rec_az)), .45)); rec.rotation_euler = d.to_track_quat('Z', 'Y').to_euler(); rd.energy = rec_f; rd.color = hexrgb(rec_cor)[:3]


# ---------------------------------------------------------------- compositor: bruma por distância + vinheta
vl = sc.view_layers[0]; vl.use_pass_z = True; sc.use_nodes = True; cn = sc.node_tree; cn.nodes.clear()
rl = cn.nodes.new('CompositorNodeRLayers'); co = cn.nodes.new('CompositorNodeComposite')
def cm(op, x, y):
    m = cn.nodes.new('CompositorNodeMath'); m.operation = op
    for i, v in ((0, x), (1, y)):
        if isinstance(v, (int, float)):
            m.inputs[i].default_value = v
        else:
            cn.links.new(v, m.inputs[i])
    return m.outputs[0]
z = rl.outputs['Depth']; FD = cm('MULTIPLY', z, -1 / 4000); fd_node = FD.node
fog = cm('SUBTRACT', 1.0, cm('EXPONENT', FD, 0)); CEUF = cm('LESS_THAN', z, 60000.0); ceu_node = CEUF.node
fm = cm('MULTIPLY', cm('MULTIPLY', fog, CEUF), 1.0); fmax = fm.node
mf = cn.nodes.new('CompositorNodeMixRGB'); cn.links.new(fm, mf.inputs[0]); cn.links.new(rl.outputs[0], mf.inputs[1])
el = cn.nodes.new('CompositorNodeEllipseMask'); el.width = 1.1; el.height = 1.05; bl = cn.nodes.new('CompositorNodeBlur'); bl.size_x = bl.size_y = int(260 * RES); bl.filter_type = 'FAST_GAUSS'
cn.links.new(el.outputs[0], bl.inputs[0]); vg = cn.nodes.new('CompositorNodeMixRGB'); vg.blend_type = 'MULTIPLY'; vg.inputs[0].default_value = .4
cn.links.new(mf.outputs[0], vg.inputs[1]); cn.links.new(cm('ADD', bl.outputs[0], .3), vg.inputs[2]); cn.links.new(vg.outputs[0], co.inputs[0])


def bruma(dist, cor, maxi=1.0):
    fd_node.inputs[1].default_value = -1 / dist; mf.inputs[2].default_value = hexrgb(cor); fmax.inputs[1].default_value = maxi


# ---------------------------------------------------------------- cena
M = materiais()
NAV = empty('Navio'); TB = [empty('TLS_B'), empty('TLS_E')]; TU = [empty('TLSU_B'), empty('TLSU_E')]; TOPO = empty('Topo'); JAQ = empty('Jaq'); PROP = empty('Prop')
casco(NAV, M); PONTE = superestrutura(NAV, M); conves(NAV, M); tls(TB, TU, M); PERNAS = jaqueta(JAQ, M); ZT = topside(TOPO, M); HEL = propulsores(PROP, M)
print('modelos', round(time.time() - T0, 1), 's; faces', sum(len(o.data.polygons) for o in bpy.data.objects if o.type == 'MESH'), flush=True)
EXTR = [tuple(p) for p in PERNAS]
AG = mat_agua('Agua', True, EXTR); MAR, TILES = oceano(AG); OCS = [q.modifiers['Ocean'] for q in TILES]
masc = Mascot('Carlin', (0, 0, 0)); helmet_band(masc, 'Eng. Carlin', FONT, liso('Faixa', '#ffffff', .4), liso('FaixaTxt', '#1d4f86', .4))
MASC_OBS = [o for o in bpy.data.objects if o.name.startswith(('Carlin', 'helmet', 'band', 'Faixa')) or o.parent and o.parent.name.startswith('Carlin')]
cd = bpy.data.cameras.new('Cam'); cd.sensor_fit = 'VERTICAL'; cd.sensor_height = 24; cd.clip_start = .3; cd.clip_end = 90000
cam = link(bpy.data.objects.new('Cam', cd)); sc.camera = cam


def olhar(p, q, lente, rol=0.0, up=None):
    cam.location = p; d = Vector(q) - Vector(p); m = d.to_track_quat('-Z', 'Y').to_matrix()
    if up:
        zc = -d.normalized(); xc = Vector(up).cross(zc).normalized(); m = Matrix((xc, zc.cross(xc), zc)).transposed()
    m = m @ Matrix.Rotation(math.radians(rol), 3, 'Z'); cam.rotation_euler = m.to_euler(); cd.lens = lente


def foco(d=None, f=4.0):
    cd.dof.use_dof = d is not None
    if d:
        cd.dof.focus_distance = d; cd.dof.aperture_fstop = f


def filhos(o):
    return [o] + [x for c in o.children for x in filhos(c)]


def mostrar(o, v):
    for x in filhos(o):
        x.hide_render = not v


EXTRA = []
def limpar():
    for o in EXTRA:
        for x in filhos(o):
            bpy.data.objects.remove(x)
    EXTRA.clear()


def novo():
    x = empty('Extra'); EXTRA.append(x); return x


def base(lift=0.0, sep=0.0, mar=(2.6, 17, 2.0)):
    """lift = quanto a plataforma subiu; sep = distância do navio até a jaqueta (chegando)"""
    limpar(); foco(None)
    for o in (NAV, *TB, *TU, TOPO, JAQ, MAR):
        mostrar(o, True)
    mostrar(PROP, False); mostrar(masc.pos, False)
    TOPO.location = (sep, 0, lift); JAQ.location = (sep, 0, 0); AG.node_tree.nodes['SEP'].outputs[0].default_value = sep; ceu_node.inputs[1].default_value = 60000
    AG.node_tree.nodes['ESPUMA'].outputs[0].default_value = 1.0; rc = 13.5 if sep else 0
    for k, q in enumerate((-1, 1)):
        TB[k].location = (0, q * rc, 0); TU[k].location = (0, q * rc, lift)
    mxw.inputs[0].default_value = 0; sc.view_settings.exposure = 0
    for OC in OCS:
        OC.wave_scale, OC.wind_velocity, OC.time = mar


def carlin(loc, rz, esc=1.0):
    mostrar(masc.pos, True); masc.pos.location = loc; masc.pos.rotation_euler.z = rz; masc.pos.scale = (esc,) * 3


def q01():  # gancho: rente à água, entre as proas, contra a luz
    base(4.0, mar=(5.5, 20, 5.0)); luz(196, 9, 5.5, '#ffae6a', 1.0, 1.1, 1.8, 20, '#9fc3f0'); bruma(3200, '#d9a47c', .8)
    olhar((XR + 112, -47, 7), (PX + 6, 3, 57), 19, -2.5)
    respingos(novo(), cam, [(XR - 6, -46, -1, 10, 10, 22), (XR - 6, 46, -1, 10, 10, 20)] + [(PARES_X[3] + 2, s * 18, 0, 4, 5, 6) for s in (-1, 1)])


def q02():  # abraço: a plataforma entra na fenda em U
    base(0, sep=92, mar=(3.4, 18, 2.0)); luz(-70, 11, 6.5, '#ffbe84', 1.0, 1.05, .8, 60); bruma(6500, '#a9b3b5', .8)
    olhar((XR + 215, -150, 395), (XR - 92, -4, 0), 25, 0)
    respingos(novo(), cam, [(XR - 4, -46, -1, 8, 7, 14), (XR - 4, 46, -1, 8, 7, 14)])


def q03():  # escala: vista alta, navio x campos de futebol x porta-aviões (popas alinhadas)
    base(4.0, mar=(1.5, 13, 3.0)); AG.node_tree.nodes['ESPUMA'].outputs[0].default_value = .5; luz(-58, 17, 6.5, '#ffd3a8', 1.15, .8, .8, 150); bruma(6000, '#93a9b5', .6)
    g = novo()
    for i in range(4):
        campo(g, M, (XP + 52.5 + i * 105, -112, 9))
    porta_avioes(g, M, (XP + 166, 116, 0))
    olhar((-640, 0, 800), (22, 0, 0), 37.5, 0, up=(0, 0, 1))


def q04():  # close no TLS, Carlin no convés para dar escala
    base(0); luz(28, 15, 6.0, '#ffc592', 1.1, 1.0, 1.0, 75); bruma(4000, '#cfa88c', .7)
    x = PARES_X[1]; olhar((x + 18.6, 33.2, DECK + 3.0), (x - .6, 22.6, DECK + 6.7), 17.5, 0); foco(17, 2.8)
    carlin((x + 11.2, 30.9, DECK), math.radians(112), 1.0)


def q05():  # fast lift: o vão se abrindo entre as pernas
    base(4.0, mar=(4.0, 18, 7.0)); luz(150, 10, 6.5, '#ffb070', 1.0, 1.1, 1.8, -40, '#a9c8f0'); bruma(3000, '#d6a27a', .75)
    olhar((PARES_X[3] + 15, 1.5, ZCORTE - 1.0), (PARES_X[2] - 2, 13.8, ZCORTE + 4.2), 19, 1.5)
    g = novo(); f = []
    for x in PARES_X:
        for s in (-1, 1):
            f.append((x, s * YPEGA, ZCORTE - .4, 1.5, 3.2, 3)); f.append((x, s * YPEGA, 0, 4, 5, 6))
    respingos(g, cam, f)


def q06():  # DP3: por baixo d'água, 12 propulsores e nenhuma âncora
    base(0); mostrar(PROP, True)
    for o in (MAR, JAQ, TOPO):
        mostrar(o, False)
    luz(-60, 60, 5.0, '#d2f4f8', 0.0, 1.0, 5.5, -40, '#8fe0ea'); mxw.inputs[0].default_value = 1; mxw.inputs[2].default_value = hexrgb('#3aa6bc'); bg.inputs[1].default_value = 1.2; bruma(230, '#0e6680', 1.0); ceu_node.inputs[1].default_value = 1e13
    submarino(novo()); olhar((XR + 14, -88, -39), (XR - 62, -33, -18), 20, 3)
    rec.rotation_euler = Vector((.6, -.5, -.6)).to_track_quat('Z', 'Y').to_euler()


def submarino(g):
    """superfície vista de baixo, raios de sol, bolhas e jatos dos propulsores"""
    m = bpy.data.materials.get('SupBaixo')
    if not m:
        m = bpy.data.materials.new('SupBaixo'); t = N.NT(m); p = t.n('NewGeometry').outputs['Position']
        v = t.n('TexVoronoi', feature='SMOOTH_F1'); v.inputs['Scale'].default_value = .055; ad = t.n('VectorMath', operation='ADD'); ns = t.n('TexNoise'); ns.inputs['Scale'].default_value = .05; ns.inputs['Detail'].default_value = 4; t.l(p, ns.inputs['Vector'])
        t.l(p, ad.inputs[0]); t.l(t.vmul(ns.outputs['Color'], (22, 22, 0)), ad.inputs[1]); t.l(ad.outputs[0], v.inputs['Vector'])
        k = t.mr(v.outputs['Distance'], .15, .85, 0, 1); k = t.m('POWER', k, 2.4); em = t.n('Emission'); t.set(em.inputs[0], t.mix(k, hexrgb('#1b7f97'), hexrgb('#d6fbff'))); t.set(em.inputs[1], t.m('ADD', .9, t.m('MULTIPLY', k, 4.5))); t.l(em.outputs[0], t.out.inputs[0])
        f = bpy.data.materials.new('Raio'); t = N.NT(f); u = t.n('TexCoord').outputs['UV']; s = t.n('SeparateXYZ'); t.l(u, s.inputs[0]); l = t.m('SUBTRACT', 1.0, t.m('ABSOLUTE', t.m('MULTIPLY', t.m('SUBTRACT', s.outputs[0], .5), 2.0)))
        al = t.m('MULTIPLY', t.m('POWER', l, 2.0), t.m('MULTIPLY', t.m('POWER', s.outputs[1], 1.2), t.mr(s.outputs[1], .8, 1.0, 1, 0, True))); em = t.n('Emission'); em.inputs[0].default_value = hexrgb('#a8f0f8'); em.inputs[1].default_value = 1.0; tr = t.n('BsdfTransparent'); mx = t.n('MixShader'); t.l(t.m('MULTIPLY', al, .30), mx.inputs[0]); t.l(tr.outputs[0], mx.inputs[1]); t.l(em.outputs[0], mx.inputs[2]); t.l(mx.outputs[0], t.out.inputs[0]); f.blend_method = 'BLEND'; f.shadow_method = 'NONE'
        f.use_backface_culling = False
    me = bpy.data.meshes.new('Sup'); me.from_pydata([(-1500, -1500, 0), (1500, -1500, 0), (1500, 1500, 0), (-1500, 1500, 0)], [], [(0, 1, 2, 3)]); me.materials.append(m); o = link(bpy.data.objects.new('Sup', me)); o.parent = g; o.visible_shadow = False if hasattr(o, 'visible_shadow') else None
    m.shadow_method = 'NONE'; m.use_backface_culling = False
    rnd = random.Random(12); f = bpy.data.materials['Raio']
    for i in range(34):
        x, y, L_, wd = XR + rnd.uniform(-170, 0), rnd.uniform(-110, -66), rnd.uniform(50, 110), rnd.uniform(2, 8)
        me = bpy.data.meshes.new('Raio'); d = Vector((-.32, -.42, -1)).normalized() * L_; side = Vector((.6, -.8, 0)) * wd
        a_ = Vector((x, y, -.5)); me.from_pydata([a_ - side * .5, a_ + side * .5, a_ + side * 1.1 + d, a_ - side * 1.1 + d], [], [(0, 1, 2, 3)]); uv = me.uv_layers.new(); 
        for k, c in enumerate(((0, 1), (1, 1), (1, 0), (0, 0))):
            uv.data[k].uv = c
        me.materials.append(f); link(bpy.data.objects.new('Raio', me)).parent = g
    b = Lote('Bolhas'); mb = liso('Bolha', '#dffaff', .1, 0, emit='#8fe3ee', es=.6); foc = []
    for h, o_, d in HEL:
        for i in range(150):
            k = rnd.random(); s = 1 + k * 3.2; p = o_ - d * (2 + k * 34) + Vector((rnd.gauss(0, .8), rnd.gauss(0, .8), rnd.gauss(0, .8) + k * k * 5)) * s; b.esfera(p, rnd.uniform(.05, .22) * (1 + k * .6), mb, 6)
        for k in range(9):
            p = o_ - d * (3 + k * 3.6); foc.append((p.x, p.y, p.z + k * k * .06, 2.0 + k * .62, .8, 2))
    b.objeto(g); respingos(g, cam, foc, 5)


QD = {'01_gancho_arranca_plataforma': q01, '02_abraco_casco_em_U': q02, '03_escala_campos_porta_avioes': q03, '04_vigas_tls_close': q04, '05_fast_lift_vao_abrindo': q05, '06_dp3_propulsores_sem_ancora': q06}
for nome, fn in QD.items():
    if SO and not any(nome.startswith(s) for s in SO):
        continue
    t = time.time(); fn(); r.filepath = os.path.join(OUT, nome + '.png'); bpy.ops.render.render(write_still=True); print('QUADRO', nome, round(time.time() - t, 1), 's', flush=True)
    for k in range(int(os.environ.get('TEMPO', 0))):    # mede quadros seguidos, com mar e câmera em movimento
        t = time.time(); cam.location.x += .3
        for q in OCS:
            q.time += 1 / 30
        r.filepath = os.path.join(OUT, 'tempo_%s_%d.png' % (nome[:2], k)); bpy.ops.render.render(write_still=True); print('TEMPO', nome[:2], k, AM, round(time.time() - t, 1), 's', flush=True)
if os.environ.get('SALVAR'):
    bpy.ops.wm.save_as_mainfile(filepath=os.environ['SALVAR'])
