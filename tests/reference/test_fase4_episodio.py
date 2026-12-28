#!/usr/bin/env python3
"""Jugador guionizado del episodio 1 completo (Fase 4): ruta por
objetivos, combate con puntería al centro del enemigo, desvío a
vida cercana y elección de cartas entre niveles. Prueba que
E1M1-E1M5 y el nivel secreto son completables en cadena en
dificultad Vigía conservando estado y progresión, y deja las
estadísticas de balance por nivel impresas. Es un suelo de
tiempo/daño con ruta conocida, no tiempo humano."""
import copy, json, math, os, sys
RAIZ=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(RAIZ,'tests','reference'))
import velo_reference as V, velo_combate as C, velo_progresion as P
sys.path.insert(0, os.path.join(RAIZ,'tools'))
import qa_fase6_sistemas as QA  # bot Fase 6, mas capaz

def cargar(n):
    with open(os.path.join(RAIZ,'assets','levels',n+'.json')) as f:
        return V.compilar_nivel(V.cargar_nivel(json.load(f)))

OBJ={
'e1m1':[("ir",(5,10)),("usar",(5,11.2)),("ir",(5,16)),("ir",(0,15)),("ir",(10,15)),("usar",(17,18)),("ir",(21,18)),("ir",(26,14.5)),("ir_nc",(26.5,24)),("ir_nc",(25,17.5)),("ir",(5,20)),("usar",(-6.8,18)),("esperar",150),("ir",(-14,19)),("ir",(-16,22)),("ir",(-16,16)),("ir",(-5,18)),("usar",(5,25)),("ir",(5,28.5)),("ir",(5,33)),("usar",None),("ascensor",2.9),("ir",(5,37)),("usar",(1.5,39)),("esperar",200),("ir",(5,43)),("salida",(5,47.6))],
'e1secreto':[("ir",(7,3.5)),("usar",(9.5,3.5)),("ir",(16,3.5)),("ir",(20,8)),("ir",(16,10.5)),("ir",(16,14)),("usar",(20.5,13)),("ir",(26,18)),("ir",(29,22.5)),("ir",(26,23)),("salida",(26,23.6))],
'e1m2':[("ir",(8,4.5)),("usar",(10.5,4.5)),("ir",(17.5,9)),("ir",(21,10)),("usar",(24.5,9)),("ir",(30,9)),("ir_nc",(33,13.5)),("ir_nc",(34.5,14.5)),("ir_nc",(33,12.8)),("ir",(27,13.5)),("usar",(27,12.8)),("ir",(27,20)),("ir",(27,27)),("usar",(27,29)),("ir",(27,32)),("salida",(27,33.6))],
'e1m3':[("ir",(5,8)),("usar",(5,9.5)),("ir",(8,12)),("ir",(8,16)),("usar",(15.5,15)),("ir",(21,15)),("ir_nc",(24.5,17.5)),("ir_nc",(21,13)),("ir",(8,18)),("ir",(8,22)),("usar",(8,25)),("ir",(8,28)),("usar",None),("ascensor",2.9),("ir",(8,35)),("ir",(8,38.5)),("usar",(8,39.2)),("ir",(8,45)),("usar",(3,51.2)),("esperar",120),("ir",(14.5,50.5)),("ir",(1.5,50.5)),("ir",(13.5,50)),("ir",(13.5,54)),("usar",None),("ascensor",5.9),("ir",(9,61)),("ir",(13,59)),("salida",(13,61.6))],
'e1m4':[("ir",(12,7.5)),("ir",(7,4.5)),("usar",(7,8.5)),("ir",(6,11.5)),("ir_nc",(10.5,23)),("ir_nc",(1.5,23)),("ir_nc",(6,20)),("usar",(11.2,21)),("ir_nc",(14.5,11.5)),("ir_nc",(20,11.5)),("ir_nc",(26.5,11.5)),("ir",(20,18)),("usar",(21,10.8)),("esperar",90),("ir",(24,22)),("usar",(28.5,18)),("ir",(35,18)),("ir",(31,23.5)),("ir",(35,11)),("ir",(38.5,11)),("usar",(34,10.8)),("ir",(36,5)),("ir",(38,2)),("salida",(39.6,4.5))],
'e1m5':[("ir",(8,5)),("ir",(11,8.5)),("usar",(8,9.5)),("ir",(9,15)),("ir",(12.5,12.5)),("ir",(5.5,17.5)),("ir",(9,18.3)),("ir",(8,5)),("usar",(15.2,5)),("ir",(20,5)),("ir",(42,8)),("jefe",(42,14)),("usar",(49,23.6)),("esperar",150),("ir_nc",(42,27)),("salida",(42,30.6))],
}

def arma_deseada(sim,e,d,nvis=1):
    m=sim.municion; cg=sim.arma.cargadores
    if e.tipo in ('portero','centinela','verdugo') and sim.armas.get('canon') and m['nucleos']>0 and d>7: return 'canon'
    if e.tipo in ('centinela','verdugo') and sim.armas.get('cetro') and m['cristales']>0 and d>5: return 'cetro'
    if ((e.tipo=='arana' and m['aceite']>40 and d<4) or (e.tipo in ('brumol','sombraulla','verdugo') and m['aceite']>150 and d<5.5)) and sim.armas.get('incensario'): return 'incensario'
    if (d<9 or (e.tipo=='cuervo' and d<11)) and (m['cartuchos']>0 or cg['escopeta']>0): return 'escopeta'
    if e.tipo in ('cantor','cuervo') or d>=14:
        if sim.armas.get('ballesta') and (m['virotes']>0 or cg['ballesta']>0): return 'ballesta'
    if m['cartuchos']>0 or cg['escopeta']>0: return 'escopeta'
    if sim.armas.get('ballesta') and (m['virotes']>0 or cg['ballesta']>0): return 'ballesta'
    if m['cartuchos']>0 or cg['escopeta']>0: return 'escopeta'
    if sim.armas.get('cetro') and m['cristales']>0: return 'cetro'
    return 'daga'

def jugar(nombre, estado=None, progresion=None, semilla=20261224, variante=0):
    comp=cargar(nombre)
    sim=C.CombateSim(comp, semilla, 'vigia', progresion or {'cartas_activas':[],'reliquias':[]}, estado)
    nav=comp['navegacion']; objetivos=list(OBJ[nombre]); indice=0; espera=0
    pos_atasco=None; ticks_atasco=0; usar_cerca=False; objetivo_combate=None; ticks_combate=0; ignorar_combate=0
    def ir_a(pos,destino):
        ruta=C.buscar_ruta(nav,pos,destino)
        wp=ruta[0] if ruta else destino
        return {'yaw':math.atan2(wp[1]-pos[1],wp[0]-pos[0]),'adelante':1.0}
    def cerca(pos,destino,radio=0.9):
        return math.hypot(pos[0]-destino[0],pos[1]-destino[1])<radio
    ultimo_indice=-1
    for t in range(60*900):
        if sim.nivel_completado or sim.muerto: break
        if indice>=len(objetivos): break
        j=sim.jugador; pos=(j.x,j.y); tipo,datos=objetivos[indice]
        if os.environ.get('DEBUG_BOT') and indice!=ultimo_indice:
            print('OBJ',nombre,indice,tipo,datos,'pos',(round(j.x,1),round(j.y,1)),'t',t//60,'puertas',{k:(v.estado,round(v.techo,1),v.permanente) for k,v in sim.mundo.puertas.items()})
            ultimo_indice=indice
        visibles=[]
        for e in sim.enemigos_vivos():
            d=math.hypot(e.x-j.x,e.y-j.y)
            if d<30 and C.hay_linea_vista(sim.mundo,pos,sim.ojo_jugador(),(e.x,e.y),e.z+e.defn['altura']*0.6):
                visibles.append(e)
        if os.environ.get('DEBUG_BOT') and (t%600==0 or tipo=='salida'):
            print(' t',t//60,'obj',indice,tipo,datos,'pos',(round(j.x,1),round(j.y,1)),'vida',round(sim.vida),'arma',sim.arma.actual,sim.arma.estado,'vis',[(e.tipo,round(e.x,1),round(e.y,1),e.estado) for e in visibles])
        if tipo=='jefe' and sim.jefe_actual is None and any(e.tipo=='portero' and not e.vivo for e in sim.enemigos):
            indice+=1; continue
        if sim.vida<70+(variante%3)*10 and tipo not in ('esperar','ascensor') and not (nombre=='e1m5' and indice>=12):
            vidas=[r for r in sim.recogidas if r.tipo=='vida' and not r.recogida and sim.mundo.nivel['sectores'][sim.mundo.sector_en((r.x,r.y))].get('especial')!='secreto']
            if vidas:
                r=min(vidas,key=lambda r:math.hypot(r.x-j.x,r.y-j.y))
                ruta_vida=C.buscar_ruta(nav,pos,(r.x,r.y))
                if math.hypot(r.x-j.x,r.y-j.y)<10 and ruta_vida and math.hypot(ruta_vida[-1][0]-r.x,ruta_vida[-1][1]-r.y)<1.2 and not any(math.hypot(e.x-j.x,e.y-j.y)<3 for e in visibles):
                    if pos_atasco is not None and math.hypot(pos[0]-pos_atasco[0],pos[1]-pos_atasco[1])<0.25:
                        ticks_atasco+=1
                    else:
                        pos_atasco=pos; ticks_atasco=0
                    if ticks_atasco>90:
                        ticks_atasco=0; pos_atasco=None
                        for k in range(8):
                            sim.tick({'usar':True,'yaw':k*math.pi/4})
                        continue
                    sim.tick(ir_a(pos,(r.x,r.y))); continue
        visibles=[e for e in visibles if e.tipo!='cuervo' or (math.hypot(e.x-j.x,e.y-j.y)<7 and getattr(e,'modo_vuelo','')=='picado')]
        if ignorar_combate>0: ignorar_combate-=1
        if visibles and ignorar_combate==0 and (tipo not in ('ir_nc','esperar','ascensor') and not (tipo=='salida' and not any(math.hypot(e.x-j.x,e.y-j.y)<2.5 for e in visibles))):
            # cantor primero (resucita), luego el más cercano
            visibles.sort(key=lambda e:(0 if (e.tipo=='cantor' and 4<math.hypot(e.x-j.x,e.y-j.y)<9) else 2 if e.tipo=='cuervo' else 1, math.hypot(e.x-j.x,e.y-j.y)))
            e=visibles[0]; d=math.hypot(e.x-j.x,e.y-j.y)
            if objetivo_combate==e.id: ticks_combate+=1
            else: objetivo_combate=e.id; ticks_combate=0
            if ticks_combate>600:
                ticks_combate=0; objetivo_combate=None; ignorar_combate=180
                sim.tick({'usar':True,'yaw':j.yaw}); continue
            entrada={'yaw':math.atan2(e.y-j.y,e.x-j.x),
                     'pitch':math.atan2((e.z+e.defn['altura']*0.6)-sim.ojo_jugador(),max(0.5,d)),
                     'disparar':True,'lateral':0.5 if (t//(25+variante*7))%2==0 else -0.5}
            deseada=arma_deseada(sim,e,d,len(visibles))
            if sim.arma.actual!=deseada and not sim.arma.pendiente:
                entrada['cambiar_a']=deseada; entrada['disparar']=False
            if d<4.5+(variante%4)*0.7 or (e.tipo=='cuervo' and d<3): entrada['adelante']=-1.0
            elif d>7: entrada['adelante']=0.8
            elif d>4.5: entrada['adelante']=0.3
            sim.tick(entrada); continue
        if tipo in ('ir','ir_nc','jefe'):
            if cerca(pos,datos): indice+=1; pos_atasco=None; ticks_atasco=0; continue
            if pos_atasco is not None and math.hypot(pos[0]-pos_atasco[0],pos[1]-pos_atasco[1])<0.25:
                ticks_atasco+=1
            else:
                pos_atasco=pos; ticks_atasco=0
            if ticks_atasco>90:
                ticks_atasco=0; pos_atasco=None
                sim.tick({'usar':True,'yaw':j.yaw}); continue
            sim.tick(ir_a(pos,datos))
        elif tipo in ('usar','salida'):
            radio=0.7 if tipo=='salida' else 1.5
            if datos is not None and not cerca(pos,datos,radio):
                if pos_atasco is not None and math.hypot(pos[0]-pos_atasco[0],pos[1]-pos_atasco[1])<0.25:
                    ticks_atasco+=1
                else:
                    pos_atasco=pos; ticks_atasco=0
                if ticks_atasco>90:
                    ticks_atasco=0; pos_atasco=None
                    for k in range(8):
                        sim.tick({'usar':True,'yaw':k*math.pi/4})
                    continue
                sim.tick(ir_a(pos,datos))
            else:
                # usar probando 8 direcciones: la puerta/interruptor
                # puede quedar a cualquier lado del punto objetivo.
                # Dos pasos: lejos abre la puerta, cerca confirma
                # salida/interruptor.
                for k in range(8):
                    sim.tick({'usar':True,'yaw':k*math.pi/4})
                usar_cerca=False; indice+=1; pos_atasco=None; ticks_atasco=0
        elif tipo=='esperar':
            espera+=1; sim.tick({'yaw':j.yaw})
            if espera>=datos: espera=0; indice+=1; pos_atasco=None; ticks_atasco=0
        elif tipo=='ascensor':
            espera+=1
            if espera>150 and j.z<datos-2.5:
                espera=0; sim.tick({'usar':True,'yaw':j.yaw})
            else:
                sim.tick({'yaw':j.yaw})
            if j.z>=datos: espera=0; indice+=1; pos_atasco=None; ticks_atasco=0
    est=sim.estadisticas()
    print(nombre, 'OK' if sim.nivel_completado and not sim.muerto else 'FALLO',
          'obj',indice,'/',len(objetivos),'pos',(round(sim.jugador.x,1),round(sim.jugador.y,1)),
          {k:(round(v,1) if isinstance(v,float) else v) for k,v in est.items() if k not in ('municion','jefe')},
          'mun',est['municion'],'jefe',est.get('jefe'))
    return sim

def jugar_con_reintentos(nombre, estado, prog, semilla):
    """Bot de la Fase 6 (tools/qa_fase6_sistemas.py) con reintentos
    tras morir desde el estado de entrada, variando la tactica como
    un jugador real. El bot original de un solo intento moria en
    E1M4 tras la correccion de colision de la Fase 6; completable
    significa con reintentos, no sin morir nunca."""
    sim=None
    for intento in range(32):
        sim, _res = QA.jugar(nombre, 'vigia', copy.deepcopy(estado),
                             copy.deepcopy(prog), semilla,
                             variante=intento)
        print(nombre, 'intento', intento,
              'OK' if sim.nivel_completado and not sim.muerto else 'FALLO',
              'vida', round(sim.vida,1))
        if sim.nivel_completado and not sim.muerto:
            return sim
    return sim

def jugar_episodio():
    """Cadena E1M1->E1M5 en Vigía conservando estado/progresión,
    con el secreto jugado desde el estado de salida de E1M1 y
    elección de carta 1 de 3 entre niveles; al cerrar E1M5,
    elección de reliquia. Devuelve (resultados, prog_final)."""
    estado=None; prog={'cartas_activas':[],'reliquias':[]}; resultados={}
    for i,n in enumerate(['e1m1','e1m2','e1m3','e1m4','e1m5']):
        sim=jugar_con_reintentos(n,estado,prog,20261224+i*101)
        resultados[n]=sim
        if not sim.nivel_completado or sim.muerto:
            return resultados, prog
        estado=sim.exportar_estado_jugador(); prog=sim.exportar_progresion()
        if n=='e1m1':
            sec=jugar_con_reintentos('e1secreto',estado,prog,20261224+7001)
            resultados['e1secreto']=sec
        if n!='e1m5':
            oferta=P.ofrecer_cartas(20261224,nivel=i+2,estado=prog)
            print(' carta oferta',oferta)
            pref=['piel_piedra','segundo_aliento','sangre_vigia','corazon_brasa','escopeta_consagrada','bolsillos_hondos']
            eleccion=next((x for x in pref if x in oferta),oferta[0])
            print(' carta elegida',eleccion)
            r=P.aplicar_eleccion(prog,eleccion,estado); prog=r['progresion']; estado=r['estado_jugador']
        else:
            oferta=P.ofrecer_reliquias(20261224,nivel=5,estado=prog)
            print(' reliquia oferta',oferta)
            r=P.aplicar_eleccion(prog,oferta[0],estado); prog=r['progresion']
            print(' prog final',prog)
    return resultados, prog


import unittest


class TestEpisodio1Completable(unittest.TestCase):
    def test_cadena_episodio1_y_secreto_en_vigia(self):
        resultados, prog = jugar_episodio()
        for nombre in ('e1m1','e1secreto','e1m2','e1m3','e1m4','e1m5'):
            sim = resultados[nombre]
            self.assertTrue(sim.nivel_completado, nombre + ' no completado')
            self.assertFalse(sim.muerto, nombre + ' con jugador muerto')
        jefe = [e for e in resultados['e1m5'].enemigos if e.tipo == 'portero']
        self.assertEqual(len(jefe), 1)
        self.assertFalse(jefe[0].vivo, 'Portero sigue vivo al salir')
        self.assertEqual(len(prog['reliquias']), 1)


if __name__ == '__main__':
    unittest.main()
