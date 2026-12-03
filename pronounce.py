"""How the voices say tricky words. This is the ONE place for it: every voice engine (Chatterbox, Kokoro, Piper),
every speaker (Emma the narrator and every character) and every video goes through here.

Gwithva is said GWITH-vah: the word "with" with a G in front (the soft "th" in "this"), then "vah" as in British "vase".
Stress on the first part.

Only the text sent to a voice is changed. Captions and scripts always keep the normal spelling (see caption()).
Tests: tests/test_pronounce.py (run in the render workflow before every video)."""
import re

# Kokoro takes exact sounds as phonemes, written [word](/ipa/). Stress mark goes just before the stressed vowel.
GWITHVA_IPA = 'ɡwˈɪðvɑː'       # "th" as in "this" (the agreed sound)
GWITHVA_IPA_THIN = 'ɡwˈɪθvɑː'  # "th" as in "thin": the backup if the version above ever sounds off
# Chatterbox and Piper have no phoneme input, so they get the name spelled the way it sounds.
GWITHVA_SPELLED = 'Gwith-vah'

# Other words the voices get wrong (same for every engine).
OTHER = [(r'\bAirbnb\b', 'Air B and B'), (r'\bDBS\b', 'D B S'), (r'\b10pm\b', 'ten P M')]

# [word](/ipa/) phoneme markup, as Kokoro reads it.
MARKUP = re.compile(r'\[([^\]]+)\]\(/[^)]*\)')
# Gwithva in any capitals, plus Gwithva's, gwithva.app, gwithva dot app and gwithva.app/get.
NAME = re.compile(r"\bgwithva(?:(?P<app>\.app|\s+dot\s+app)\b(?:/(?P<path>[a-z]+)\b)?|(?P<pos>['’]s)\b)?\b", re.I)


def caption(text):
    """What the viewer reads: phoneme markup removed, normal spelling kept (Gwithva, gwithva.app)."""
    return MARKUP.sub(r'\1', text)


def _name(m, word, word_pos):
    if m.group('pos'): return word_pos
    if m.group('app'): return word + ' dot app' + (' slash ' + m.group('path') if m.group('path') else '')
    return word


def _other(text):
    for pat, rep in OTHER: text = re.sub(pat, rep, text, flags=re.I)
    return text


def for_kokoro(text, ipa=GWITHVA_IPA):
    """Text for Kokoro: Gwithva gets its exact phonemes. Phonemes the writer gave for other words are kept;
    any the writer gave for Gwithva itself are replaced, so the name always sounds the same."""
    word = f'[Gwithva](/{ipa}/)'; word_pos = f"[Gwithva's](/{ipa}z/)"
    fix = lambda s: NAME.sub(lambda m: _name(m, word, word_pos), _other(s))
    out, plain, last = [], '', 0
    for mk in MARKUP.finditer(text):
        plain += text[last:mk.start()]; last = mk.end()
        if NAME.fullmatch(mk.group(1)): plain += mk.group(1); continue  # writer's own Gwithva phonemes: use ours
        out += [fix(plain), mk.group(0)]; plain = ''                    # writer's phonemes for other words: kept
    return ''.join(out) + fix(plain + text[last:])


def for_spelled(text, spelled=GWITHVA_SPELLED):
    """Text for engines without phoneme input (Chatterbox, Piper): the name spelled the way it sounds."""
    t = caption(text)
    return _other(NAME.sub(lambda m: _name(m, spelled, spelled + 'z'), t))
