#!/usr/bin/env python3
"""Convert Next SEKAI level data (.nsld, gzip or plain JSON) to Yume .ych charts.

WARNING: only convert charts you made yourself. Do not use this tool to convert
someone else's chart in order to re-upload it or share it without the creator's permission.
DO NOT use this tool to convert official charts from Project Sekai.
This project was coded with MILD help from Claude due to my lack of knowledge of Python. If you don't like that, don't use this tool. No one is forcing you.
LIMITATION: only note divisions up to 16 are supported; finer divisions may not convert accurately.
NOT SUPPORTED: this editor does NOT support any features of Dynamic Stages, or colored guides.

  python nsld_to_ych.py song.nsld [more files...] [--title T] [--artist A]
         [--designer D] [--audio song.mp3] [--audio-offset 0]
         [--template existing.ych] [--no-timescales] [--mirror] [-o OUTDIR]
"""
import argparse, collections, gzip, json, math, os, time

def rnd(x): return math.floor(x + 0.5)

def load(path):
    raw = open(path, 'rb').read()
    if raw[:2] == b'\x1f\x8b': raw = gzip.decompress(raw)
    d = json.loads(raw)
    if 'entities' not in d: raise ValueError('no "entities" found: not level data')
    return d

def convert(data, title='', artist='', designer='', audio='', audio_offset=0,
            template=None, timescales=True, mirror=False):
    E = data['entities']
    V = [{x['name']: x.get('value', x.get('ref')) for x in e.get('data', [])} for e in E]
    N = {e['name']: i for i, e in enumerate(E) if 'name' in e}
    A = lambda i: E[i]['archetype']
    tick = lambda b: rnd(b * 480)
    D = {0: 'up', 1: 'right', 2: 'left'} if mirror else {0: 'up', 1: 'left', 2: 'right'}
    st = collections.Counter()

    def geo(i):
        s = V[i]['size']; lane = -V[i]['lane'] if mirror else V[i]['lane']
        w = max(1, min(12, rnd(2 * s)))
        return max(0, min(12 - w, rnd(lane - s + 6))), w

    is_guide = lambda i: 'activeHead' not in V[i] or (V[N[V[i]['head']]].get('segmentKind') or 0) >= 100
    nxt, inc = {}, set()
    for i in range(len(E)):
        if A(i) == 'Connector' and not is_guide(i):
            h, t = N[V[i]['head']], N[V[i]['tail']]; nxt[h] = t; inc.add(t)

    CURVE = {2: 'easeIn', 3: 'easeOut'}
    curve = lambda i: CURVE.get(V[i].get('connectorEase', 1), 'linear')
    used, notes = set(), []
    for h in nxt:
        if h in inc: continue
        path = [h]
        while path[-1] in nxt: path.append(nxt[path[-1]])
        used.update(path)
        tl = path[-1]
        crit = A(h).startswith('Critical') or V[h].get('segmentKind') == 2
        hT, tT = tick(V[h]['#BEAT']), tick(V[tl]['#BEAT'])
        if V[tl]['#BEAT'] <= V[h]['#BEAT']:
            l, w = geo(h)
            notes.append(dict(tick=hT, lane=l, width=w, kind='tap', crit=crit, flick=None))
            st['zero-length holds turned into taps'] += 1; continue
        flick = 'Flick' in A(tl); emptyT = A(tl) == 'AnchorNote'; emptyH = A(h) == 'AnchorNote'
        nodes, seen = [], set()
        for k, i in enumerate(path):
            t = tick(V[i]['#BEAT']); l, w = geo(i)
            if 0 < k < len(path) - 1 and (t in seen or t <= hT or t >= tT): continue
            seen.add(t)
            if k == 0:
                nd = dict(tick=t, lane=l, width=w, type='head', category='hidden' if emptyH else 'slide')
            elif k == len(path) - 1:
                cat = 'hidden' if emptyT else ('traceFlick' if flick and 'Trace' in A(tl) else 'flick' if flick else 'slide')
                nd = dict(tick=t, lane=l, width=w, type='tail', category=cat)
            elif 'TickNote' in A(i) and A(i) != 'TransientHiddenTickNote':
                nd = dict(tick=t, lane=l, width=w, type='visible', category='waypoint'); st['visible slide ticks'] += 1
            else:
                nd = dict(tick=t, lane=l, width=w, type='hidden', category='hidden')
            nd['curve'] = curve(i) if k < len(path) - 1 else 'linear'
            if nd['curve'] != 'linear': st['eased segments'] += 1
            if k == len(path) - 1 and flick: nd['flickDir'] = D[V[tl]['direction']]
            nodes.append(nd)
        st['holds ending with no note'] += emptyT; st['holds starting with no note'] += emptyH
        notes.append(dict(kind='slide', crit=crit, nodes=nodes,
                          tailFlick=D[V[tl]['direction']] if flick else None,
                          traceHead='Trace' in A(h), traceTail='Trace' in A(tl)))

    # guides: head / hidden control points / tail
    gnx, ginc = {}, set()
    for i in range(len(E)):
        if A(i) == 'Connector' and is_guide(i):
            h, t = N[V[i]['head']], N[V[i]['tail']]; gnx[h] = t; ginc.add(t)
    for h in gnx:
        if h in ginc: continue
        path = [h]
        while path[-1] in gnx and gnx[path[-1]] not in path: path.append(gnx[path[-1]])
        pts, last = [], -1
        for k, i in enumerate(path):
            t = tick(V[i]['#BEAT']); l, w = geo(i)
            if t <= last: continue
            last = t; pts.append(dict(tick=t, lane=l, width=w, curve=curve(i)))
        if len(pts) < 2: st['degenerate guides skipped'] += 1; continue
        pts[-1]['curve'] = 'linear'
        for k, q in enumerate(pts):
            q['type'], q['category'] = ('head', 'guide') if k == 0 else ('tail', 'guideEnd') if k == len(pts) - 1 else ('hidden', 'guideHidden')
        notes.append(dict(kind='guide', crit=V[h].get('segmentKind') == 105, nodes=pts)); st['guides'] += 1

    for i in range(len(E)):
        a = A(i)
        if not a.endswith('Note') or i in used: continue
        if a in ('AnchorNote', 'TransientHiddenTickNote') or 'Head' in a or 'Tail' in a or 'TickNote' in a:
            if 'TickNote' in a and a != 'TransientHiddenTickNote': st['visible slide ticks skipped'] += 1
            continue
        l, w = geo(i); tr, fl = 'Trace' in a, 'Flick' in a
        n = dict(tick=tick(V[i]['#BEAT']), lane=l, width=w, kind='tap', crit=a.startswith('Critical'),
                 flick=D[V[i]['direction']] if fl else None)
        if tr: n['category'] = 'traceFlick' if fl else 'trace'
        notes.append(n)
    notes.sort(key=lambda n: n['tick'] if 'tick' in n else n['nodes'][0]['tick'])

    bpms = sorted(({'tick': tick(V[i]['#BEAT']), 'bpm': round(V[i]['#BPM'], 3)}
                   for i in range(len(E)) if A(i) == '#BPM_CHANGE'), key=lambda b: b['tick'])
    if not bpms or bpms[0]['tick'] != 0: bpms.insert(0, {'tick': 0, 'bpm': bpms[0]['bpm'] if bpms else 120})
    speeds = [{'tick': 0, 'speed': 1}]
    if timescales:
        sp = sorted(({'tick': tick(V[i]['#BEAT']), 'speed': round(V[i]['#TIMESCALE'], 4)}
                     for i in range(len(E)) if A(i) == '#TIMESCALE_CHANGE'), key=lambda s: s['tick'])
        sp = [s for k, s in enumerate(sp) if k == 0 or s['tick'] != sp[k - 1]['tick']]
        if sp:
            if sp[0]['tick'] != 0: sp.insert(0, {'tick': 0, 'speed': 1})
            speeds = sp; st['time scale changes'] = len(sp)

    T = template or {}
    now = int(time.time() * 1000)
    out = {'format': 'yume.chart', 'version': 1, 'title': title or T.get('title', ''),
           'artist': artist or T.get('artist', ''), 'designer': designer or T.get('designer', ''),
           'audio': audio or T.get('audio', ''), 'audioOffset': audio_offset or T.get('audioOffset', 0),
           'ticksPerBeat': 480, 'beatsPerMeasure': 4, 'bpms': bpms, 'speeds': speeds, 'barLengths': [],
           'audioAdjust': T.get('audioAdjust', {'leadAt': now, 'leadInSeconds': 2, 'gainDb': 0, 'at': now}),
           'notes': notes}
    st['notes written'] = len(notes)
    return out, st

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('files', nargs='+'); ap.add_argument('-o', '--outdir', default='.')
    ap.add_argument('--title'); ap.add_argument('--artist', default=''); ap.add_argument('--designer', default='')
    ap.add_argument('--audio', default=''); ap.add_argument('--audio-offset', type=float, default=0)
    ap.add_argument('--template'); ap.add_argument('--no-timescales', action='store_true')
    ap.add_argument('--mirror', action='store_true')
    a = ap.parse_args()
    print('NOTE: do NOT use this tool to convert official Project Sekai charts.\n'
          'NOTE: this project was coded with help from Claude. If you don\'t like that, don\'t use it.')
    print('NOTE: only convert charts you made yourself (never to re-upload or share others\' charts).\n'
          'NOTE: only divisions up to 16 are supported.\n'
          'NOTE: Dynamic Stages and colored guides are NOT supported by this editor.\n')
    tpl = json.load(open(a.template)) if a.template else None
    os.makedirs(a.outdir, exist_ok=True)
    for f in a.files:
        base = os.path.splitext(os.path.basename(f))[0]
        try:
            out, st = convert(load(f), a.title or base, a.artist, a.designer, a.audio, a.audio_offset,
                              tpl, not a.no_timescales, a.mirror)
        except Exception as e:
            print(f'{f}: FAILED - {e}'); continue
        dest = os.path.join(a.outdir, base + '.ych')
        json.dump(out, open(dest, 'w'), separators=(',', ':'))
        print(f'{f} -> {dest}: ' + ', '.join(f'{v} {k}' for k, v in st.items() if v))

if __name__ == '__main__':
    main()
