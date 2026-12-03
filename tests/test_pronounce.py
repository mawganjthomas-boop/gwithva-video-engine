"""Checks that every voice says Gwithva properly and captions keep the normal spelling.
Run: python tests/test_pronounce.py   (the render workflow runs this before every video)."""
import os, re, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from pronounce import for_kokoro, for_spelled, caption, GWITHVA_IPA, GWITHVA_SPELLED

K = f'[Gwithva](/{GWITHVA_IPA}/)'
S = GWITHVA_SPELLED


def test_kokoro_name_any_capitals():
    for w in ('Gwithva', 'gwithva', 'GWITHVA', 'GwithVA'):
        assert for_kokoro(f'Open {w} now.') == f'Open {K} now.', w


def test_kokoro_possessive_and_address():
    assert for_kokoro("Gwithva's diary") == f"[Gwithva's](/{GWITHVA_IPA}z/) diary"
    assert for_kokoro("Gwithva’s diary") == f"[Gwithva's](/{GWITHVA_IPA}z/) diary"
    assert for_kokoro('at gwithva.app.') == f'at {K} dot app.'
    assert for_kokoro('at gwithva dot app') == f'at {K} dot app'
    assert for_kokoro('at Gwithva.app/get') == f'at {K} dot app slash get'


def test_kokoro_never_wraps_twice():
    out = for_kokoro('Gwithva. Download Gwithva free at gwithva dot app.')
    assert out == f'{K}. Download {K} free at {K} dot app.'
    assert '[[' not in out and out.count('](/') == 3
    assert for_kokoro(out) == out  # running it again changes nothing


def test_kokoro_writer_phonemes():
    # the writer's own phonemes for Gwithva are replaced, so the name always sounds the same
    assert for_kokoro('[Gwithva](/ɡwˈɪθvə/) is free') == f'{K} is free'
    # the writer's phonemes for other words are kept, and Gwithva in the same line is still fixed
    assert for_kokoro('[Truro](/tɹˈʊəɹəʊ/) cleaners use Gwithva') == f'[Truro](/tɹˈʊəɹəʊ/) cleaners use {K}'


def test_kokoro_leaves_other_words_alone():
    assert for_kokoro('Gwithvah and gwithvas and withva') == 'Gwithvah and gwithvas and withva'
    assert for_kokoro('Airbnb at 10pm') == 'Air B and B at ten P M'


def test_spelled_engines():  # Chatterbox and Piper
    assert for_spelled('Gwithva. Download Gwithva free at gwithva dot app.') == f'{S}. Download {S} free at {S} dot app.'
    assert for_spelled("GWITHVA's app at gwithva.app/get") == f"{S}z app at {S} dot app slash get"
    assert for_spelled(f'{K} rocks') == f'{S} rocks'
    assert '](/' not in for_spelled('[Truro](/tɹˈʊəɹəʊ/) and Gwithva')


def test_captions_keep_normal_spelling():
    assert caption(for_kokoro('Download Gwithva free at gwithva.app')) == 'Download Gwithva free at Gwithva dot app'
    assert caption('Download Gwithva free at gwithva.app') == 'Download Gwithva free at gwithva.app'
    assert caption("[Gwithva's](/x/) diary") == "Gwithva's diary"


def test_render_engine_uses_the_shared_rule():
    """Every voice path in the engine must go through pronounce.py (no second copy of the rule)."""
    src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'render_blocks.py'), encoding='utf-8').read()
    assert 'text = for_kokoro(text)' in src          # Kokoro (Emma and every character)
    assert 'text = for_spelled(text)' in src         # Piper fallback
    assert 'return for_spelled(' in src              # Chatterbox (the expressive voice)
    assert not re.search(r'[ɡg]wˈɪ|Gwith[- ]vah', src), 'pronunciation must only be written in pronounce.py'


if __name__ == '__main__':
    tests = [v for k, v in sorted(globals().items()) if k.startswith('test_')]
    for t in tests: t()
    print(f'pronounce: {len(tests)} checks passed')
