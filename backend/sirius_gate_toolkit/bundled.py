"""Only reviewed, bundled sources may run locally without Bubblewrap."""

from hashlib import sha256

BUNDLED = {
    'balance_seal.py': '970dbbd84c98531b1e297734ebdc0998807a00188fef5965cc5b6a275ec03a9a',
    'beacon_geometry.py': '7f0f59c908d93597d4880571e7f630883c4dcf6e96ec9ffd387f0f4aac770fca',
    'game_theory.py': '9bc42b91c05108988a4d6c333449f9cbfbb02ea764e62660f04bd99f3f0af127',
    'mirror_lab.py': '22b4a2c8219f0ca60dd5d6337ffbb524f061ba20e8a90029215d8bbe0d514460',
    'modular_clocks.py': 'bf530d4938588e30cd0e7975b83c062be48b1c5690d78a0ac159721d18919d9e',
}


def is_bundled(source: str, name: str) -> bool:
    digest = sha256(source.replace('\r\n', '\n').encode('utf-8')).hexdigest()
    return BUNDLED.get(name) == digest
