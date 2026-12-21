"""Instellingen, projectprofielen en het keuzemenu van de verkoopplattegrondskill."""
import argparse, copy, datetime, difflib, re, sys
from pathlib import Path
import yaml

SKILL=Path(__file__).resolve().parent
GEBRUIKER=Path.home()/'.archikon'
NIVEAUS=['snel','interactief','expert']
STURING={'ai':'AI','programmatisch':'script','vector':'tekening','indicatief':'richtwaarde'}
GROEPEN={
    'materialen':['vloer','keuken','badkamer','grafisch.wandkleur','buiten.verharding'],
    'inrichting':['interieur','meubilair','aankleding'],
    'licht':['licht','schaduw'],
    'stijl':['presentatie','referenties','interieur','grafisch'],
    'alles':None,
}

def fout(tekst):
    raise SystemExit(tekst)

def lees(pad,leeg=None):
    if not Path(pad).is_file():
        return {} if leeg is None else leeg
    return yaml.safe_load(Path(pad).read_text(encoding='utf8')) or ({} if leeg is None else leeg)

def schrijf(pad,data):
    pad=Path(pad)
    pad.parent.mkdir(parents=True,exist_ok=True)
    pad.write_text(yaml.safe_dump(data,allow_unicode=True,sort_keys=False,width=120),encoding='utf8')

def slug(naam):
    s=re.sub(r'[^a-z0-9]+','-',str(naam).lower()).strip('-')
    return s or fout('Ongeldige naam.')

def haal(d,sleutel,standaard=None):
    for deel in sleutel.split('.'):
        if not isinstance(d,dict) or deel not in d:
            return standaard
        d=d[deel]
    return d

def plaats(d,sleutel,waarde):
    *pad,laatste=sleutel.split('.')
    for deel in pad:
        d=d.setdefault(deel,{})
        if not isinstance(d,dict):
            fout(f'{sleutel} kan niet onder een enkele waarde worden gezet.')
    d[laatste]=waarde

def verwijder(d,sleutel):
    *pad,laatste=sleutel.split('.')
    for deel in pad:
        d=d.get(deel) if isinstance(d,dict) else None
        if d is None:
            return False
    return d.pop(laatste,'__geen__')!='__geen__'

def meng(basis,extra):
    uit=copy.deepcopy(basis)
    for k,v in (extra or {}).items():
        if isinstance(v,dict) and isinstance(uit.get(k),dict):
            uit[k]=meng(uit[k],v)
        else:
            uit[k]=copy.deepcopy(v)
    return uit

def plat(d,voor=''):
    uit={}
    for k,v in (d or {}).items():
        sleutel=f'{voor}{k}'
        if isinstance(v,dict):
            uit.update(plat(v,sleutel+'.'))
        else:
            uit[sleutel]=v
    return uit

# ---------- catalogus ----------
_cat=None
def catalogus():
    global _cat
    if _cat is None:
        _cat=lees(SKILL/'catalogus.yaml')
        _cat['index']={}
        for sectie in _cat['secties']:
            for inst in sectie['instellingen']:
                inst['sectie']=sectie['id']
                _cat['index'][inst['sleutel']]=inst
        for inst in _cat['index'].values():
            if 'opties_van' in inst:
                inst['opties']=_cat['index'][inst['opties_van']]['opties']
            inst.setdefault('type','keuze' if 'opties' in inst else 'tekst')
    return _cat

def instelling(sleutel):
    index=catalogus()['index']
    if sleutel not in index:
        lijkt=difflib.get_close_matches(sleutel,index,3,0.5)
        fout(f'Onbekende instelling "{sleutel}".'+(f' Bedoel je: {", ".join(lijkt)}?' if lijkt else ''))
    return index[sleutel]

def _vorm(s):
    return re.sub(r'[^a-z0-9]+','',str(s).lower())

def normaliseer(sleutel,waarde):
    """Zet een Nederlandse waarde om naar de opgeslagen vorm en controleert haar."""
    inst=instelling(sleutel)
    soort=inst['type']
    tekst=str(waarde).strip()
    if tekst.lower() in ('','leeg','standaard','null'):
        return None
    if soort=='aanuit':
        if tekst.lower() in ('aan','ja','true','1','wel'):
            return True
        if tekst.lower() in ('uit','nee','false','0','geen','niet'):
            return False
        fout(f'{inst["titel"]}: kies aan of uit.')
    if soort=='getal':
        try:
            getal=float(tekst.replace(',','.').rstrip('%'))
        except ValueError:
            fout(f'{inst["titel"]}: geef een getal.')
        if not inst.get('min',-1e9)<=getal<=inst.get('max',1e9):
            fout(f'{inst["titel"]}: kies een waarde van {inst.get("min")} tot {inst.get("max")}.')
        return int(getal) if getal==int(getal) else getal
    if soort=='keuze':
        for key,optie in inst['opties'].items():
            if _vorm(tekst) in (_vorm(key),_vorm(optie.get('nl',''))):
                return key
        if sleutel in ('licht.richting','licht.zonhoogte'):
            try:
                getal=float(tekst.replace(',','.').replace('graden','').replace('°',''))
                grens=360 if sleutel=='licht.richting' else 90
                if 0<=getal<=grens:
                    return getal
            except ValueError:
                pass
        dichtbij=difflib.get_close_matches(_vorm(tekst),[_vorm(o.get('nl','')) for o in inst['opties'].values()],1,0.75)
        if dichtbij:
            for key,optie in inst['opties'].items():
                if _vorm(optie.get('nl',''))==dichtbij[0]:
                    return key
        if inst.get('vrij'):
            return tekst
        keuzes=', '.join(o.get('nl',k) for k,o in inst['opties'].items())
        fout(f'{inst["titel"]}: "{tekst}" is geen geldige keuze. Kies uit: {keuzes}.')
    return tekst

def toon_waarde(sleutel,waarde):
    inst=catalogus()['index'].get(sleutel)
    if waarde is None or waarde=='':
        return '–'
    if isinstance(waarde,bool):
        return 'Aan' if waarde else 'Uit'
    if sleutel=='referenties':
        return ', '.join(f'{Path(r["bestand"]).name} {r.get("gewicht",0)}%' for r in waarde) or '–'
    if inst and 'opties' in inst and waarde in inst['opties']:
        return inst['opties'][waarde].get('nl',waarde)
    if sleutel=='licht.richting' and isinstance(waarde,(int,float)):
        return f'{waarde:g}° (0 = van boven, met de klok mee)'
    if sleutel=='licht.zonhoogte':
        return f'{waarde}°'
    return f'{waarde:g}' if isinstance(waarde,float) else str(waarde)

# ---------- project ----------
class Project:
    def __init__(self,map_):
        self.wortel=Path(map_).resolve()
        self.map=self.wortel/'.archikon'

    def pad_type(self,type_):
        return self.map/'woningtypen'/f'{slug(type_)}.yaml'

    def project(self):
        return lees(self.map/'project.yaml')

    def type(self,type_):
        return lees(self.pad_type(type_))

    def typen(self):
        return sorted(p.stem for p in (self.map/'woningtypen').glob('*.yaml')) if (self.map/'woningtypen').is_dir() else []

    def bewaar_project(self,data):
        data.setdefault('naam',self.wortel.name)
        schrijf(self.map/'project.yaml',data)
        register=lees(GEBRUIKER/'projecten.yaml')
        register[slug(data['naam'])]=str(self.wortel)
        schrijf(GEBRUIKER/'projecten.yaml',register)

    def bewaar_type(self,type_,data):
        schrijf(self.pad_type(type_),data)
        if not (self.map/'project.yaml').is_file():
            self.bewaar_project({})

    def oplossen(self,type_=None,verdieping=None):
        """Geeft (instellingen, herkomst per sleutel, verdiepingsgegevens)."""
        lagen=[('standaard',lees(SKILL/'defaults.yaml')),('project',self.project().get('instellingen'))]
        vloer={}
        if type_:
            t=self.type(type_)
            lagen.append(('woningtype',t.get('instellingen')))
            if verdieping:
                vloer=haal(t,f'verdiepingen.{slug(verdieping)}',{}) or {}
                lagen.append(('verdieping',vloer.get('instellingen')))
        samen,herkomst={},{}
        for naam,laag in lagen:
            samen=meng(samen,laag)
            for sleutel in plat(laag):
                herkomst[sleutel]=naam
            if laag and 'referenties' in laag:
                herkomst['referenties']=naam
        return samen,herkomst,vloer

def zoek_project(naam):
    register=lees(GEBRUIKER/'projecten.yaml')
    if slug(naam) in register:
        return Project(register[slug(naam)])
    lijkt=difflib.get_close_matches(slug(naam),register,1,0.5)
    if lijkt:
        return Project(register[lijkt[0]])
    if Path(naam).is_dir():
        return Project(naam)
    fout(f'Project "{naam}" is niet bekend. Bekende projecten: {", ".join(register) or "geen"}.')

# ---------- kosten ----------
def providers(inst):
    import os
    keuze=haal(inst,'model.provider','google')
    if keuze=='beide':
        return ['google','openai']
    if keuze=='auto':
        if os.getenv('GEMINI_API_KEY'):
            return ['google']
        return ['openai'] if os.getenv('OPENAI_API_KEY') else ['google']
    return [keuze]

def kosten(inst):
    """Geschatte kosten in USD: (per beeld per provider, totaal voor deze opdracht)."""
    prijzen=catalogus()['prijzen_usd']
    kwaliteit=haal(inst,'model.kwaliteit','normaal')
    per={p:prijzen[p][kwaliteit] for p in providers(inst)}
    return per,sum(per.values())*int(haal(inst,'model.varianten',1))

def besteed(project):
    return sum(r.get('usd',0) for r in lees(project.map/'kosten.yaml',[]))

def boek(project,regel):
    logboek=lees(project.map/'kosten.yaml',[])
    logboek.append({'tijd':datetime.datetime.now().isoformat(timespec='seconds'),**regel})
    schrijf(project.map/'kosten.yaml',logboek)

# ---------- menu ----------
def menu(project,type_,verdieping,modus=None):
    inst,herkomst,vloer=project.oplossen(type_,verdieping)
    modus=modus or haal(inst,'uitvoer.modus','interactief')
    grens=NIVEAUS.index(modus)
    regels=[f'ARCHIKON VERKOOPPLATTEGROND · {project.project().get("naam",project.wortel.name)}'
            +(f' · type {type_}' if type_ else '')+(f' · {verdieping}' if verdieping else '')+f' · modus {modus}']
    bron=vloer.get('bron')
    if bron:
        regels.append(f'Bron: {bron.get("bestand")} · pagina {bron.get("pagina",1)} · uitsnede {bron.get("crop",[0,0,1,1])}'
                      +(f' · schaal 1:{bron["schaal"]:g}' if bron.get('schaal') else ' · schaal onbekend'))
    regels.append('')
    nummer=0
    for sectie in catalogus()['secties']:
        zichtbaar=[i for i in sectie['instellingen'] if NIVEAUS.index(i['modus'])<=grens
                   or herkomst.get(i['sleutel'],'standaard')!='standaard']
        if not zichtbaar:
            continue
        nummer+=1
        regels.append(f'{nummer}. {sectie["titel"].upper()}')
        for n,i in enumerate(zichtbaar,1):
            waarde=toon_waarde(i['sleutel'],haal(inst,i['sleutel']))
            bron_=herkomst.get(i['sleutel'],'standaard')
            merk='' if bron_=='standaard' else f' ({bron_})'
            sturing=i['sturing']
            if i['sleutel']=='schaduw.buiten_contour' and haal(inst,'schaduw.buiten_contour_methode')=='programmatisch':
                sturing='programmatisch'
            regels.append(f'   {nummer}.{n:<2} {i["titel"]:<58.58} {waarde}{merk}  [{STURING[sturing]}]')
    ruimtes=vloer.get('ruimtes') or {}
    if ruimtes:
        regels+=['',f'RUIMTES ({len(ruimtes)})']
        for key,r in ruimtes.items():
            eigen=', '.join(f'{catalogus()["index"][k]["titel"] if k in catalogus()["index"] else k}: {toon_waarde(k,v)}'
                            for k,v in plat(r.get('instellingen')).items())
            objecten=', '.join(f'{o} ({d.get("actie","behouden")})' for o,d in (r.get('objecten') or {}).items())
            regels.append(f'   {r.get("naam",key)}'+(f' · {r["oppervlakte"]}' if r.get('oppervlakte') else '')
                          +(' · natte ruimte' if r.get('nat') else '')
                          +(f' · {eigen}' if eigen else '')+(f' · objecten: {objecten}' if objecten else ''))
    per,totaal=kosten(inst)
    regels+=['',f'Geschatte kosten: {int(haal(inst,"model.varianten",1))} variant(en) × '
             +' + '.join(f'{p} ${v:.3f}' for p,v in per.items())+f' = ${totaal:.2f}'
             +f' · limiet per beeld ${haal(inst,"model.max_kosten_per_beeld")} · per project ${haal(inst,"model.max_kosten_per_project")}'
             +f' · al besteed ${besteed(project):.2f}',
             '[AI] via de beeldprompt · [script] exact afgedwongen · [tekening] uit de originele tekening · [richtwaarde] indicatief',
             'Wijzig in gewone taal, bijvoorbeeld: "visgraat in de woonkamer, zon van linksonder, ruimtenamen aan".']
    return '\n'.join(regels)

# ---------- opdrachten ----------
def doel(project,a,maak=True):
    """Geeft (data, opslaan, dict waarin instellingen staan) voor het gekozen niveau."""
    if a.ruimte or a.verdieping or a.type:
        if not a.type:
            fout('Geef --type op.')
        data=project.type(a.type)
        houder=data
        if a.verdieping or a.ruimte:
            if not a.verdieping:
                fout('Geef --verdieping op.')
            houder=data.setdefault('verdiepingen',{}).setdefault(slug(a.verdieping),{})
            if a.ruimte:
                ruimtes=houder.setdefault('ruimtes',{})
                if slug(a.ruimte) not in ruimtes:
                    fout(f'Ruimte "{a.ruimte}" bestaat nog niet. Bekend: {", ".join(ruimtes) or "geen"}.')
                houder=ruimtes[slug(a.ruimte)]
        return data,lambda:project.bewaar_type(a.type,data),houder
    data=project.project()
    return data,lambda:project.bewaar_project(data),data

def paren(lijst):
    uit=[]
    for item in lijst:
        if '=' not in item:
            fout(f'Schrijf "{item}" als sleutel=waarde.')
        k,v=item.split('=',1)
        uit.append((k.strip(),v.strip()))
    return uit

def cmd_zet(project,a):
    data,opslaan,houder=doel(project,a)
    inst=houder.setdefault('instellingen',{})
    for sleutel,ruw in paren(a.waarden):
        waarde=normaliseer(sleutel,ruw)
        if sleutel=='licht.richting' and isinstance(waarde,(int,float)):
            plaats(inst,'licht.hoek',waarde)
            waarde='hoek'
        if waarde is None:
            verwijder(inst,sleutel)
            print(f'{instelling(sleutel)["titel"]}: terug naar het bovenliggende niveau')
        else:
            plaats(inst,sleutel,waarde)
            print(f'{instelling(sleutel)["titel"]}: {toon_waarde(sleutel,waarde)}  [{STURING[instelling(sleutel)["sturing"]]}]')
    opslaan()

def cmd_ruimte(project,a):
    if not (a.type and a.verdieping):
        fout('Geef --type en --verdieping op.')
    data=project.type(a.type)
    ruimtes=data.setdefault('verdiepingen',{}).setdefault(slug(a.verdieping),{}).setdefault('ruimtes',{})
    key=slug(a.naam)
    if a.verwijder:
        ruimtes.pop(key,None)
    else:
        r=ruimtes.setdefault(key,{'naam':a.naam[:1].upper()+a.naam[1:]})
        for veld in ('oppervlakte','positie'):
            if getattr(a,veld):
                r[veld]=getattr(a,veld)
        if a.weergavenaam:
            r['naam']=a.weergavenaam
        if a.label:
            if not all(0<=v<=1 for v in a.label):
                fout('Labelpositie is een fractie van 0 tot 1 (x y).')
            r['label']=a.label
        if a.nat is not None:
            r['nat']=a.nat=='ja'
    project.bewaar_type(a.type,data)
    print(f'Ruimtes: {", ".join(ruimtes) or "geen"}')

def cmd_object(project,a):
    if not (a.type and a.verdieping and a.ruimte):
        fout('Geef --type, --verdieping en --ruimte op.')
    data,opslaan,houder=doel(project,a)
    objecten=houder.setdefault('objecten',{})
    key=slug(a.naam)
    if a.verwijder:
        objecten.pop(key,None)
    else:
        o=objecten.setdefault(key,{})
        for k,v in paren(a.waarden):
            if k=='actie' and v not in ('behouden','vervangen','verwijderen','toevoegen'):
                fout('actie is behouden, vervangen, verwijderen of toevoegen.')
            if k=='type':
                typen=catalogus()['objecttypen']
                treffer=[t for t in typen if _vorm(t)==_vorm(v)] or difflib.get_close_matches(_vorm(v),[_vorm(t) for t in typen],1,0.7)
                v=next((t for t in typen if _vorm(t)==_vorm(treffer[0])),v) if treffer else v
            if k=='afmetingen_mm':
                maten=[int(m) for m in re.findall(r'\d+',v)]
                if len(maten) not in (2,3) or min(maten)<100:
                    fout('afmetingen_mm als lengte x breedte in millimeters, bijvoorbeeld 2400x950.')
                v=maten
            o[k]=v
    opslaan()
    print(yaml.safe_dump({key:objecten.get(key,'verwijderd')},allow_unicode=True,sort_keys=False).strip())

def cmd_bron(project,a):
    if not (a.type and a.verdieping):
        fout('Geef --type en --verdieping op.')
    data=project.type(a.type)
    v=data.setdefault('verdiepingen',{}).setdefault(slug(a.verdieping),{})
    bron=v.setdefault('bron',{})
    if a.bestand:
        pad=Path(a.bestand).resolve()
        if not pad.is_file():
            fout(f'Bestand niet gevonden: {pad}')
        try:
            bron['bestand']=str(pad.relative_to(project.wortel))
        except ValueError:
            bron['bestand']=str(pad)
    for veld in ('pagina','crop','schaal'):
        if getattr(a,veld) is not None:
            bron[veld]=getattr(a,veld)
    if a.verberg:
        bron['verbergen']=a.verberg
    if a.wis:
        bron['wis']=a.wis
    if a.notities:
        v['notities']=Path(a.notities).read_text(encoding='utf-8-sig').strip()
    project.bewaar_type(a.type,data)
    print(yaml.safe_dump(bron,allow_unicode=True,sort_keys=False).strip())

def cmd_referenties(project,a):
    data,opslaan,houder=doel(project,a)
    inst=houder.setdefault('instellingen',{})
    huidig=copy.deepcopy(project.oplossen(a.type,a.verdieping)[0].get('referenties') or [])
    if a.wis:
        huidig=[]
    if a.bestand:
        pad=Path(a.bestand).resolve()
        if not pad.is_file():
            fout(f'Bestand niet gevonden: {pad}')
        huidig.append({'bestand':str(pad),'gewicht':a.gewicht or 0,'kenmerken':a.kenmerken or ''})
    for k,v in paren(a.waarden):
        n=int(k)-1
        if not 0<=n<len(huidig):
            fout(f'Referentie {k} bestaat niet. Er zijn er {len(huidig)}.')
        huidig[n]['gewicht']=normaliseer('presentatie.meng_percentage',v)
    huidig=[r for r in huidig if not (a.waarden and r.get('gewicht',0)==0)] or huidig
    totaal=sum(r.get('gewicht',0) for r in huidig)
    if totaal and totaal!=100:
        for r in huidig:
            r['gewicht']=round(r.get('gewicht',0)*100/totaal)
        print('Aandelen omgerekend naar samen 100%.')
    if len(huidig)>6:
        fout('Maximaal zes referenties.')
    inst['referenties']=huidig
    opslaan()
    for n,r in enumerate(huidig,1):
        print(f'Referentie {n}: {Path(r["bestand"]).name} · {r.get("gewicht",0)}% · {r.get("kenmerken") or "geen kenmerken beschreven"}')
    print('Percentages zijn creatieve aanwijzingen, geen gegarandeerde modelgewichten.')

def kies_secties(inst,namen):
    sleutels=[]
    for naam in namen:
        sleutels+=GROEPEN.get(naam,[naam]) or list(inst)
    uit={}
    for s in sleutels:
        waarde=haal(inst,s)
        if waarde is not None:
            plaats(uit,s,copy.deepcopy(waarde))
    return uit

def cmd_preset(project,a):
    map_=GEBRUIKER/'presets'
    if a.actie=='lijst':
        namen=sorted({p.stem for m in (map_,SKILL/'presets') if m.is_dir() for p in m.glob('*.yaml')})
        print('Presets: '+(', '.join(namen) or 'geen'))
        return
    if not a.naam:
        fout('Geef een presetnaam.')
    if a.actie=='opslaan':
        inst,herkomst,_=project.oplossen(a.type,a.verdieping)
        eigen={}
        for sleutel,bron in herkomst.items():
            if bron!='standaard':
                plaats(eigen,sleutel,copy.deepcopy(haal(inst,sleutel)))
        schrijf(map_/f'{slug(a.naam)}.yaml',{'naam':a.naam,'instellingen':eigen})
        print(f'Preset "{a.naam}" opgeslagen met {len(plat(eigen))} afwijkingen van de Archikon-standaard.')
    else:
        pad=next((m/f'{slug(a.naam)}.yaml' for m in (map_,SKILL/'presets') if (m/f'{slug(a.naam)}.yaml').is_file()),None)
        if not pad:
            fout(f'Preset "{a.naam}" bestaat niet.')
        data,opslaan,houder=doel(project,a)
        houder['instellingen']=meng(houder.get('instellingen') or {},lees(pad).get('instellingen'))
        opslaan()
        print(f'Preset "{a.naam}" toegepast.')

def cmd_kopieer(project,a):
    bron=zoek_project(a.van_project) if a.van_project else project
    inst,_,vloer=bron.oplossen(a.van_type,a.van_verdieping)
    deel=kies_secties(inst,a.secties or ['alles'])
    if not a.secties:
        deel=kies_secties(inst,[s['id'] for s in catalogus()['secties'] if s['id'] not in ('model','uitvoer')]+['referenties'])
    data,opslaan,houder=doel(project,a)
    houder['instellingen']=meng(houder.get('instellingen') or {},deel)
    if a.met_ruimtes and a.verdieping and vloer.get('ruimtes'):
        doelruimtes=houder.setdefault('ruimtes',{})
        for key,r in vloer['ruimtes'].items():
            if key in doelruimtes:
                for veld in ('instellingen','objecten'):
                    if r.get(veld):
                        doelruimtes[key][veld]=copy.deepcopy(r[veld])
    opslaan()
    print(f'{len(plat(deel))} instellingen overgenomen van {bron.project().get("naam",bron.wortel.name)}'
          +(f' type {a.van_type}' if a.van_type else '')+'.')

def cmd_herstel(project,a):
    data,opslaan,houder=doel(project,a)
    if a.secties:
        for s in a.secties:
            for sleutel in GROEPEN.get(s,[s]) or []:
                verwijder(houder.get('instellingen') or {},sleutel)
    else:
        houder['instellingen']={}
    opslaan()
    print('Teruggezet naar de Archikon-standaard'+(f' voor: {", ".join(a.secties)}' if a.secties else '')+'.')

def cmd_opties(a):
    inst=instelling(a.sleutel)
    print(f'{inst["titel"]} [{STURING[inst["sturing"]]}]')
    for n,(key,o) in enumerate((inst.get('opties') or {}).items(),1):
        print(f'  {n}. {o.get("nl",key)}')
    if inst['type']!='keuze' or inst.get('vrij'):
        print({'aanuit':'  aan of uit','getal':f'  getal van {inst.get("min")} tot {inst.get("max")}'}.get(inst['type'],'  of een eigen omschrijving, kleurcode (HEX, RGB, RAL, NCS) of referentie'))

def cmd_kies(project,a):
    blad=lees(a.blad)
    if not blad.get('opties'):
        fout('Dit is geen keuzeblad.')
    if not 1<=a.nummer<=len(blad['opties']):
        fout(f'Kies een nummer van 1 tot {len(blad["opties"])}.')
    a.waarden=[f'{k}={v}' for k,v in blad['opties'][a.nummer-1]['instellingen'].items()]
    cmd_zet(project,a)

def startvragen():
    """De stijlvragen van het begin, elk met genummerde opties en de instellingen die een keuze zet."""
    vragen=[]
    for v in catalogus()['startmenu']:
        opties=v.get('opties')
        if not opties:
            opties=[{'nl':o.get('nl',k),'zet':{v['sleutel']:k}} for k,o in instelling(v['sleutel'])['opties'].items()]
        vragen.append({**v,'opties':opties})
    return vragen

def cmd_start(project,a):
    vragen=startvragen()
    if not a.antwoord:
        inst=project.oplossen(a.type,a.verdieping)[0]
        print('STIJLKEUZE VOORAF · antwoord met vijf nummers, bijvoorbeeld "1 1 2 1 3"')
        for n,v in enumerate(vragen,1):
            print(f'\n{n}. {v["vraag"]}')
            for m,o in enumerate(v['opties'],1):
                actief=all(haal(inst,k)==normaliseer(k,w) for k,w in o['zet'].items())
                print(f'   {m}. {o["nl"]}'+('   (huidig)' if actief else ''))
            if v.get('vrij'):
                print(f'      {v["vrij"]}')
        return
    if len(a.antwoord)!=len(vragen):
        fout(f'Geef {len(vragen)} antwoorden, één per vraag. Gebruik - om een vraag over te slaan.')
    waarden=[]
    for v,antwoord in zip(vragen,a.antwoord):
        if antwoord in ('-','0'):
            continue
        if antwoord.isdigit() and 1<=int(antwoord)<=len(v['opties']):
            waarden+=[f'{k}={w}' for k,w in v['opties'][int(antwoord)-1]['zet'].items()]
        elif v.get('vrij_sleutel') or v.get('sleutel'):
            waarden.append(f'{v.get("vrij_sleutel") or v["sleutel"]}={antwoord}')
        else:
            fout(f'Vraag "{v["vraag"]}": kies een nummer van 1 tot {len(v["opties"])}.')
    if any(w.startswith('licht.richting=') for w in waarden):
        waarden.append('schaduw.alleen_contact=uit')
    a.waarden=waarden
    cmd_zet(project,a)

def main():
    for stream in (sys.stdout,sys.stderr):
        stream.reconfigure(encoding='utf-8',errors='replace')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--project',default='.',help='projectmap')
    p.add_argument('--type',help='woningtype')
    p.add_argument('--verdieping')
    p.add_argument('--ruimte')
    sub=p.add_subparsers(dest='cmd',required=True)
    s=sub.add_parser('menu'); s.add_argument('--modus',choices=NIVEAUS)
    sub.add_parser('toon')
    s=sub.add_parser('zet'); s.add_argument('waarden',nargs='+')
    s=sub.add_parser('opties'); s.add_argument('sleutel')
    s=sub.add_parser('ruimte'); s.add_argument('naam'); s.add_argument('--weergavenaam'); s.add_argument('--oppervlakte')
    s.add_argument('--positie',help='Engelse omschrijving van de plek op het beeld'); s.add_argument('--label',type=float,nargs=2)
    s.add_argument('--nat',choices=['ja','nee']); s.add_argument('--verwijder',action='store_true')
    s=sub.add_parser('object'); s.add_argument('naam'); s.add_argument('waarden',nargs='*'); s.add_argument('--verwijder',action='store_true')
    s=sub.add_parser('bron'); s.add_argument('--bestand'); s.add_argument('--pagina',type=int); s.add_argument('--crop',type=float,nargs=4)
    s.add_argument('--schaal',type=float); s.add_argument('--verberg',action='append'); s.add_argument('--notities')
    s.add_argument('--wis',type=float,nargs=4,action='append',help='vlak wit maken (PDF), links boven rechts onder als fracties van de pagina')
    s=sub.add_parser('referenties'); s.add_argument('waarden',nargs='*'); s.add_argument('--bestand'); s.add_argument('--gewicht',type=float)
    s.add_argument('--kenmerken'); s.add_argument('--wis',action='store_true')
    s=sub.add_parser('preset'); s.add_argument('actie',choices=['opslaan','toepassen','lijst']); s.add_argument('naam',nargs='?')
    s=sub.add_parser('kopieer'); s.add_argument('--van-project'); s.add_argument('--van-type'); s.add_argument('--van-verdieping')
    s.add_argument('--secties',nargs='*'); s.add_argument('--met-ruimtes',action='store_true')
    s=sub.add_parser('herstel'); s.add_argument('--secties',nargs='*')
    s=sub.add_parser('kies'); s.add_argument('blad'); s.add_argument('nummer',type=int)
    s=sub.add_parser('start'); s.add_argument('antwoord',nargs='*')
    sub.add_parser('projecten'); sub.add_parser('kosten')
    a=p.parse_args()
    project=Project(a.project)
    if a.cmd=='menu':
        print(menu(project,a.type,a.verdieping,a.modus))
    elif a.cmd=='toon':
        inst,_,vloer=project.oplossen(a.type,a.verdieping)
        print(yaml.safe_dump({'instellingen':inst,'verdieping':vloer},allow_unicode=True,sort_keys=False,width=120))
    elif a.cmd=='opties':
        cmd_opties(a)
    elif a.cmd=='projecten':
        for naam,pad in lees(GEBRUIKER/'projecten.yaml').items():
            print(f'{naam}: {pad}')
    elif a.cmd=='kosten':
        inst=project.oplossen(a.type,a.verdieping)[0]
        per,totaal=kosten(inst)
        print(f'Schatting voor deze opdracht: ${totaal:.2f} · al besteed in dit project: ${besteed(project):.2f}'
              f' · projectlimiet ${haal(inst,"model.max_kosten_per_project")}')
        for r in lees(project.map/'kosten.yaml',[]):
            print(f'  {r["tijd"]} {r.get("provider")} {r.get("kwaliteit")} ${r.get("usd",0):.3f} {r.get("omschrijving","")}')
    else:
        {'zet':cmd_zet,'ruimte':cmd_ruimte,'object':cmd_object,'bron':cmd_bron,'referenties':cmd_referenties,
         'preset':cmd_preset,'kopieer':cmd_kopieer,'herstel':cmd_herstel,'kies':cmd_kies,'start':cmd_start}[a.cmd](project,a)

if __name__=='__main__':
    main()
