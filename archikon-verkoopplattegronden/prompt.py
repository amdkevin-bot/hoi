"""Bouwt uit de instellingen één consistente Engelse beeldprompt, gelijk voor elke provider."""
import datetime, math
from instellingen import catalogus, haal, plat, fout

WINDROOS=['top','upper right','right','lower right','bottom','lower left','left','upper left']
NAT=('badkamer','toilet','douche','wc','wasruimte')

BASIS=(
 "IMAGE 1 is the only geometry source. Any further images are style samples only. "
 "Create one residential sales floor plan: an exact orthographic view from straight above, full original frame, same orientation, "
 "white paper around the plan. Keep every exterior and interior wall, opening, window, door, sliding door, stair, column, kitchen run, "
 "sanitary fixture, built-in cupboard, balcony and terrace outline in its source position, size and proportion. "
 "Never mirror, crop, rotate, shift or rescale the plan. Never add, remove or move walls and doors. "
 "Never invent building parts that are not drawn: no extra balcony, terrace, loggia, outdoor paving, step or canopy. A door that swings outward "
 "over white paper stays a door over white paper. Every window and glazed opening in every facade stays glazed, also in side facades; "
 "never turn a facade with windows into a solid wall. "
 "Draw only the sanitary fixtures and appliances that are drawn in the source, same number and type: never add a shower, bathtub, basin, toilet, "
 "washing machine or drying rack. Storage rooms, meter cupboards, shafts and technical rooms stay empty apart from what is drawn, "
 "and their floors follow the adjoining dry rooms unless stated otherwise. "
 "No perspective and no visible vertical wall faces. Opaque walls block sunlight.")

def zonnestand(breedte,lengte,datum,tijd):
    """Azimut (vanaf noord, met de klok mee) en hoogte van de zon in graden."""
    from zoneinfo import ZoneInfo
    try:
        moment=datetime.datetime.fromisoformat(f'{datum}T{tijd}').replace(tzinfo=ZoneInfo('Europe/Amsterdam'))
    except ValueError:
        fout('Geef licht.datum als JJJJ-MM-DD en licht.tijd als UU:MM.')
    utc=moment.astimezone(datetime.timezone.utc)
    dag=utc.timetuple().tm_yday
    uur=utc.hour+utc.minute/60
    g=2*math.pi/365*(dag-1+(uur-12)/24)
    eot=229.18*(0.000075+0.001868*math.cos(g)-0.032077*math.sin(g)-0.014615*math.cos(2*g)-0.040849*math.sin(2*g))
    decl=(0.006918-0.399912*math.cos(g)+0.070257*math.sin(g)-0.006758*math.cos(2*g)+0.000907*math.sin(2*g)
          -0.002697*math.cos(3*g)+0.00148*math.sin(3*g))
    zonnetijd=uur*60+eot+4*lengte
    uurhoek=math.radians(zonnetijd/4-180)
    lat=math.radians(breedte)
    hoogte=math.asin(math.sin(lat)*math.sin(decl)+math.cos(lat)*math.cos(decl)*math.cos(uurhoek))
    azimut=math.atan2(math.sin(uurhoek),math.cos(uurhoek)*math.sin(lat)-math.tan(decl)*math.cos(lat))+math.pi
    return math.degrees(azimut)%360,math.degrees(hoogte)

def lichtrichting(inst):
    """Geeft (hoek op het beeld waar het licht vandaan komt of None, zonhoogte in graden, toelichting)."""
    richting=haal(inst,'licht.richting','auto')
    opties=catalogus()['index']['licht.richting']['opties']
    hoogte=haal(inst,'licht.zonhoogte',35)
    if isinstance(hoogte,str):
        hoogte=catalogus()['index']['licht.zonhoogte']['opties'].get(hoogte,{}).get('graden',35)
    toelichting=''
    if richting=='auto':
        hoek=None
    elif richting=='hoek':
        hoek=haal(inst,'licht.hoek')
        if hoek is None:
            fout('Zonrichting staat op vrije hoek, maar licht.hoek is niet ingesteld.')
    elif richting=='geografisch':
        nodig={k:haal(inst,f'licht.{k}') for k in ('noord_hoek','datum','tijd')}
        if None in nodig.values():
            fout('Voor de werkelijke oriëntatie zijn nodig: de noordrichting op het beeld (licht.noord_hoek), '
                 'een datum (licht.datum) en een tijd (licht.tijd).')
        azimut,hoogte=zonnestand(haal(inst,'licht.breedtegraad'),haal(inst,'licht.lengtegraad'),nodig['datum'],nodig['tijd'])
        if hoogte<=2:
            fout(f'Op {nodig["datum"]} om {nodig["tijd"]} staat de zon onder of op de horizon. Kies een ander tijdstip.')
        hoek=(nodig['noord_hoek']+azimut)%360
        toelichting=f'berekend: azimut {azimut:.0f}°, zonhoogte {hoogte:.0f}°'
    else:
        hoek=opties[richting]['hoek']
    return hoek,float(hoogte),toelichting

def zin_licht(inst):
    geen_zon=(haal(inst,'licht.intensiteit')=='geen' or haal(inst,'schaduw.alleen_contact')
              or haal(inst,'licht.karakter') in ('bewolkt','kunstlicht','geen'))
    hoek,hoogte,_=lichtrichting(inst)
    regels=[]
    if geen_zon:
        regels.append("No direct sunlight and no sunlight patches on floors. Use even soft ambient light only.")
        if haal(inst,'schaduw.alleen_contact'):
            regels.append("The only shadows are soft contact shadows directly where objects and walls touch the floor. No cast shadows with a direction.")
    else:
        if hoek is None:
            regels.append("Choose one single coherent sun direction that enters through the largest existing glazing, and use it everywhere.")
        else:
            van=WINDROOS[round(hoek/45)%8]
            naar=WINDROOS[round(((hoek+180)%360)/45)%8]
            regels.append(f"Sunlight comes from the {van} of the image ({hoek:.0f} degrees clockwise from image top). "
                          f"Sunlight patches start at exterior glazing and extend toward the {naar}. "
                          f"Every cast shadow falls toward the {naar}, without exception, inside and outside.")
        if haal(inst,'schaduw.lengte','volgt_zonhoogte')=='volgt_zonhoogte':
            factor=1/math.tan(math.radians(max(5,min(85,hoogte))))
            regels.append(f"Sun elevation about {hoogte:.0f} degrees: a shadow is about {factor:.1f} times as long as the object is high "
                          f"(a 0.75 m high table throws a shadow of about {0.75*factor:.1f} m at plan scale).")
        regels.append("Sunlight enters only through existing exterior glazing.")
    return regels,bool(geen_zon)

def zin(sleutel,waarde):
    """Promptzin voor één instelling, of None."""
    inst=catalogus()['index'].get(sleutel)
    if inst is None or waarde is None or waarde=='':
        return None
    if inst['type']=='aanuit':
        return (inst.get('en_aan') if waarde else inst.get('en_uit')) or None
    if 'prompt' not in inst:
        return None
    optie=(inst.get('opties') or {}).get(waarde) if isinstance(waarde,str) else None
    if optie is not None:
        tekst=optie.get('en')
        if not tekst:
            return None
    else:
        tekst=str(waarde)
    return inst['prompt'].format(str(tekst).rstrip('. '))+'.'

def zin_vloer(inst,voor='Dry rooms'):
    opties=catalogus()['index']
    materiaal=haal(inst,'vloer.materiaal')
    if materiaal is None and haal(inst,'vloer.houtkleur') is None and haal(inst,'vloer.patroon') is None:
        return None
    m=opties['vloer.materiaal']['opties'].get(materiaal,{})
    delen=[m.get('en',materiaal) if materiaal else 'floor as in the other dry rooms']
    kleur=haal(inst,'vloer.houtkleur')
    if kleur and (m.get('soort','hout')=='hout' or not materiaal):
        delen.append('colour '+opties['vloer.houtkleur']['opties'].get(kleur,{}).get('en',str(kleur)))
    patroon=haal(inst,'vloer.patroon')
    if patroon:
        delen.append(opties['vloer.patroon']['opties'].get(patroon,{}).get('en',str(patroon)))
    return f"{voor} floor: {', '.join(delen)}."

def groep(inst,voorvoegsel,sla_over=()):
    uit=[]
    for sleutel,waarde in plat(inst).items():
        if sleutel.startswith(voorvoegsel) and sleutel not in sla_over:
            z=zin(sleutel,waarde)
            if z:
                uit.append(z)
    return uit

def zin_object(naam,o,px_per_m=None,breedte_px=None):
    typen=catalogus()['objecttypen']
    wat=typen.get(o.get('type',''),o.get('type') or naam.replace('-',' '))
    actie=o.get('actie','behouden')
    kop={'behouden':f'keep the drawn {wat} exactly in place','vervangen':f'replace the drawn {naam.replace("-"," ")} by a {wat} at the same position',
         'verwijderen':f'remove the drawn {naam.replace("-"," ")} and leave free floor','toevoegen':f'add one {wat}'}[actie]
    extra=[]
    if o.get('afmetingen_mm'):
        maten=o['afmetingen_mm']
        tekst=' x '.join(f'{m} mm' for m in maten)
        if px_per_m and breedte_px:
            tekst+=f' (about {maten[0]/1000*px_per_m/breedte_px*100:.0f}% of the image width long)'
        extra.append('true size '+tekst)
    for veld,label in (('positie','position'),('kleur','colour'),('materiaal','material'),('stoffering','upholstery'),
                       ('houtsoort','wood'),('afwerking','finish'),('vorm','shape'),('stijl','style'),('zitplaatsen','seats'),
                       ('omschrijving','note')):
        if o.get(veld):
            extra.append(f'{label} {o[veld]}')
    return kop+(': '+', '.join(extra) if extra else '')+'.'

def bouw(inst,vloer=None,px_per_m=None,breedte_px=None,notities=None):
    """inst = opgeloste instellingen, vloer = verdiepingsgegevens met ruimtes en notities."""
    vloer=vloer or {}
    index=catalogus()['index']
    d=[BASIS,'']
    # presentatie en referenties
    stijl=zin('presentatie.stijl',haal(inst,'presentatie.stijl'))
    d.append('PRESENTATION')
    d.append(stijl)
    tweede,aandeel=haal(inst,'presentatie.meng_met'),haal(inst,'presentatie.meng_percentage',0)
    if tweede and aandeel:
        en=index['presentatie.stijl']['opties'].get(tweede,{}).get('en',str(tweede))
        d.append(f"Blend in a second style for roughly {aandeel:.0f}% of the character: {en}.")
    refs=haal(inst,'referenties') or []
    if refs:
        d.append("Style samples, in the order of the images after IMAGE 1. Take only material, colour, light and level of detail from them. "
                 "Never copy their layout, rooms, furniture positions, people or lettering.")
        for n,r in enumerate(refs,2):
            if r.get('alleen')=='wand':
                d.append(f"IMAGE {n}: wall sample only. Take from it nothing but how the cut walls are filled and outlined. Ignore its floors, furniture, light, plants, lettering and any wall height.")
                continue
            if r.get('alleen')=='presentatie':
                d.append(f"IMAGE {n}: presentation sample. Follow its drawing technique closely: flatness, line weight, tonal range and the way walls cast shadows. Never copy its layout, rooms, furniture positions, people or lettering.")
                continue
            if r.get('alleen')=='meubels':
                d.append(f"IMAGE {n}: furniture sample only. Take from it nothing but the colour palette, materials and shapes of the furniture and rugs. Ignore its layout, walls, floors, light and lettering.")
                continue
            g=r.get('gewicht',0)
            rol='dominant influence' if g>=50 else 'strong influence' if g>=30 else 'secondary influence' if g>=15 else 'light accent only'
            d.append(f"IMAGE {n}: {rol} (about {g:.0f}% of the look){': '+r['kenmerken'] if r.get('kenmerken') else ''}.")
    # materialen
    d+=['','MATERIALS',zin_vloer(inst)]
    d+=groep(inst,'vloer.',('vloer.materiaal','vloer.houtkleur','vloer.patroon'))
    d.append("Wet rooms (bathroom, toilet, shower, laundry) get the wet room finish below, with a clean transition at thresholds.")
    d+=groep(inst,'badkamer.')
    d+=groep(inst,'keuken.')
    # inrichting
    d+=['','FURNITURE AND STYLING',zin('meubilair.modus',haal(inst,'meubilair.modus')),zin('interieur.stijl',haal(inst,'interieur.stijl'))]
    d+=groep(inst,'meubilair.',('meubilair.modus',))
    d+=groep(inst,'aankleding.')
    if haal(inst,'meubilair.modus')!='nieuw':
        d.append("Never add furniture, lamps, screens or objects on empty floor, except where a room instruction below explicitly adds one. Never shrink furniture to make rooms look larger.")
    d.append("All objects and people at true scale relative to the plan.")
    # licht en schaduw
    lichtregels,geen_zon=zin_licht(inst)
    d+=['','LIGHT AND SHADOW']+lichtregels
    d+=groep(inst,'licht.',('licht.richting',)+(('licht.intensiteit','licht.openingen') if geen_zon else ()))
    buiten_script=haal(inst,'schaduw.buiten_contour_methode')=='programmatisch'
    d+=groep(inst,'schaduw.',('schaduw.buiten_contour',) if buiten_script else ())
    if buiten_script:
        d.append("Draw no shadow, glow or tint on the white paper outside the building outline. The paper stays pure white.")
    # buiten
    buiten=groep(inst,'buiten.')
    if buiten:
        d+=['','OUTDOOR SPACE, only inside drawn balcony, terrace and garden limits']+buiten
    # grafisch
    d+=['','GRAPHICS']+groep(inst,'grafisch.')
    d.append("The wall colour above overrides the wall colours seen in the style samples.")
    d.append("Background: pure white paper. Keep the white margin around the plan.")
    d.append("Draw no text at all: no room names, areas, dimensions, numbers, labels, logo or north arrow. Remove any lettering that is in IMAGE 1.")
    # ruimtes
    ruimtes=vloer.get('ruimtes') or {}
    regels=[]
    for key,r in ruimtes.items():
        eigen=r.get('instellingen') or {}
        delen=[z for z in [zin_vloer(eigen,'This room')]+[zin(s,w) for s,w in plat(eigen).items()
               if s not in ('vloer.materiaal','vloer.houtkleur','vloer.patroon')] if z]
        delen+=[zin_object(n,o,px_per_m,breedte_px) for n,o in (r.get('objecten') or {}).items()]
        if delen or r.get('positie'):
            nat=' (wet room)' if r.get('nat') or any(w in key for w in NAT) else ''
            regels.append(f"- {r.get('naam',key)}{nat}{', '+r['positie'] if r.get('positie') else ''}: {' '.join(delen) or 'follow the general settings.'}")
    if regels:
        d+=['','ROOMS, these room instructions override the general settings above']+regels
    feiten=notities or vloer.get('notities')
    if feiten:
        d+=['','PROJECT FACTS about IMAGE 1, these override everything above',feiten.strip()]
    return '\n'.join(x for x in d if x is not None)
