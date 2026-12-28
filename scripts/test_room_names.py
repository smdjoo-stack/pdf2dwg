"""Room-name correction tests: python scripts/test_room_names.py (exit 0 = pass)."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.argv = ['pdf2dwg']
import pdf2dwg as P  # noqa: E402

W = P.Word
def fixed(words):
    alone = P.standalone_words(words)
    return [P.room_name(w.value) if i in alone else w.value for i, w in enumerate(words)]

# the two corrections seen on the bench still fire on a standalone word
assert fixed([W('연관', (100, 100, 40, 20), 90, False)]) == ['현관']
assert fixed([W('히비', (100, 100, 40, 20), 90, False)]) == ['로비']
# a sentence read as one item (RapidOCR line) stays unchanged
assert fixed([W('현장 확인 후 시공', (100, 100, 200, 20), 90, False)]) == ['현장 확인 후 시공']
# the same sentence read word by word (Tesseract) stays unchanged
line = [W('현장', (100, 100, 40, 20), 90, False), W('확인', (148, 100, 40, 20), 90, False),
        W('후', (196, 100, 20, 20), 90, False), W('시공', (224, 100, 40, 20), 90, False)]
assert fixed(line) == ['현장', '확인', '후', '시공']
# a correct name, a number and a Latin word are never changed
assert fixed([W('거실', (0, 0, 40, 20), 90, False), W('2,200', (500, 0, 60, 20), 90, False),
              W('STUDIO', (0, 500, 80, 20), 90, False)]) == ['거실', '2,200', 'STUDIO']
print('room-name tests: 5 groups passed')
