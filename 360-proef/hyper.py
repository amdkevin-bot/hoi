"""Vrijere versie: architectuur vast, licht/kleur/aankleding vrij.
python3 hyper.py <werkmap> <naam> <2K|4K> [referentiebeeld]"""
import sys, os, numpy as np
from nano_banana import *

PROMPT_VRIJ = """Create a real photograph of this room, as shot by a top architectural interior photographer on a full-frame 360 camera for a design magazine. The first image is only a crude 3D massing model of the room; the result must not look like a 3D render at all.

LOCKED, exactly as in the first image: equirectangular 360 projection (2:1, with its curved lines) between plain grey bars above and below; camera position; walls, ceiling, corners; window and sliding door openings with the same number and position of frames and mullions; kitchen cabinets with the same door divisions, worktop, hob, sink and tap; position, size and overall shape of the dining table, chairs, two pendant lamps, wall art, floating sideboard, plant, coffee table, sofa and rug; direction of the sunlight and position of the sun patches. Left and right edges join seamlessly. No extra furniture, no people, no text.

FREE, and please change these boldly:
- Light and colour: get rid of the orange cast and flat ambient light. Neutral daylight white balance, clean white plaster walls, cool soft skylight against crisp warm sun, wide dynamic range, deep natural contact shadows under and behind every object, light bouncing off the floor, subtle falloff into the corners, glass with faint reflections.
- Sofa: a real, lived-in designer sofa in heavy olive green bouclé or wool, with piping, seams, soft creases, sagging seat cushions and slightly dented down-filled linen pillows with wrinkles.
- Floor: wide matt oiled European oak planks, varied tone per plank, knots, fine grain, tiny gaps, soft sheen near the windows. Table tops in solid oak with visible grain and straight machined edges, same outline as the model; chairs with worn cognac leather and blackened steel.
- Rug: thick hand-woven cream wool with visible loops, slight unevenness and a soft edge.
- Kitchen: matt dark green fronts with fine shadow gaps, honed natural stone worktop with subtle veining, glass hob with reflections, brushed black tap.
- Walls and ceiling: real painted plaster, very slight irregularity. Pendant lamps in powder-coated metal with a warm glowing bulb.
- Plant: a real fiddle-leaf or rubber plant with glossy, imperfect leaves in a handmade ceramic pot with soil.
- Small styling only on existing surfaces: ceramic bowl with a glaze, a cloth-bound book, a stoneware mug.
- Garden: a real Dutch garden in early summer: weathered brick wall at the same height, lush lawn, trees behind the wall, concrete terrace tiles, slightly brighter than the room as in a real photo.
Mind these: no upstand or splashback behind the worktop, plain wall there; a plain flat hob without extractor; the artwork keeps its orange square; no ceiling roses at the lamp cords; no skirting board where the model has none; ceiling is clean, smooth, bright white paint without stains.
Sharp, high detail, natural photographic grain, no CGI smoothness."""

if __name__ == '__main__':
    map_, naam, maat = sys.argv[1:4]; b = lees(BASIS).astype(float)
    wand = np.median(b[640:900, 300:560].reshape(-1, 3), 0); b = (np.clip(b * (wand.mean() / wand) ** .9, 0, 255)).astype('uint8')  # oranje zweem uit de invoer
    draai = b.shape[1] * 340 // 2576  # naad op de lege wand naast de keuken
    beelden, p = [met_balken(np.roll(b, -draai, 1))], PROMPT_VRIJ
    if len(sys.argv) > 4:
        ref = cv2.resize(lees(sys.argv[4]), (b.shape[1], b.shape[0]), interpolation=cv2.INTER_AREA); beelden.append(met_balken(np.roll(ref, -draai, 1))); p += "\n\nThe second image is an earlier photo of this same room: match its light, colours and materials, but take all geometry from the first image and correct the points under 'Mind these'."
    r = vraag(map_, naam, PRO, maat, '16:9', p, beelden); bewaar(np.roll(zonder_balken(r, (5504, 2752)), 5504 * 340 // 2576, 1), os.path.join(map_, naam + '.jpg'))
