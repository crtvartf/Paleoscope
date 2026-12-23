"""eras.to_bp: calendar years written in a claim become years before 2000 CE; BP values never move."""
import unittest
from unittest.mock import patch

from paleoscope import eras

OBS = ('observation', -1, -1)

# (young, old, text, expected). Every place, person and site name here is fictional.
CASES = [
    # An explicit era or a date cue attached to a four-digit year converts.
    (1170, 1170, 'In 1170 an earthquake ruined the walls of Zzyzx Hall.', ('phase', 830, 830)),
    (60, 60, 'The hall was finished around AD 60.', ('phase', 1940, 1940)),
    (1539, 1576, 'A church was built in 1539 and another begun in 1576 CE.', ('phase', 424, 461)),
    (1586, 1586, 'The first recorded visitor came to Zzyzx in 1586.', ('phase', 414, 414)),
    (1915, 1915, 'Zzyzx was auctioned on 21 September 1915.', ('phase', 85, 85)),
    (700, 1100, 'A settlement dated 1100–700 BCE lay below the mound.', ('phase', 2700, 3100)),
    (2300, 2300, 'Stones were raised in 2300 BC.', ('phase', 4300, 4300)),
    # A calendar range in natural order (young = the later year) keeps its date, ordered.
    (1250, 1170, 'The hall was rebuilt between 1170 and 1250 CE.', ('phase', 750, 830)),
    # BP in any spelling is never converted.
    (1300, 1300, 'Radiocarbon: 1300 ± 40 BP for the hearth at Zzyzx.', ('phase', 1300, 1300)),
    (1500, 1500, 'The floor is dated to 1500 cal. yr BP.', ('phase', 1500, 1500)),
    (1500, 1500, 'The hall is around 1500 years old.', ('phase', 1500, 1500)),
    (1200, 1200, 'The roof has stood over the 1200 years since construction.', ('phase', 1200, 1200)),
    (1500, 1500, 'Charcoal gave 1500 radiocarbon years for the pit.', ('phase', 1500, 1500)),
    (1700, 1700, 'The layer is dated 1700 b2k.', ('phase', 1700, 1700)),
    (9000, 9000, 'Charcoal dated to 9000 BP lay in the pit.', ('phase', 9000, 9000)),
    (9000, 9000, 'Charcoal dated 9000 cal BP lay in the pit.', ('phase', 9000, 9000)),
    (9000, 9000, 'People camped here 9000 years ago.', ('phase', 9000, 9000)),
    (9000, 9000, 'The terrace formed about 9000 years before present.', ('phase', 9000, 9000)),
    (1000, 1400, 'A span of 600 to 1000 AD, i.e. 1400 to 1000 years before 2000.', ('phase', 1000, 1400)),
    (4400, 4600, 'Its main phase is dated to 2600–2400 BC.', ('phase', 4400, 4600)),
    # When in doubt the value stays: bare numbers, counts, and one-sided ranges.
    (1170, 1170, 'The 1170 earthquake ruined the walls.', ('phase', 1170, 1170)),
    (1500, 1500, 'The flood ruined 1500 houses.', ('phase', 1500, 1500)),
    (1500, 1500, 'A flood killed 1500 people.', ('phase', 1500, 1500)),
    (1500, 1500, 'It ruined 1500 houses in 1318.', ('phase', 1500, 1500)),
    (1000, 1400, 'A span of 600 to 1000 AD is reported.', ('phase', 1000, 1400)),
    # Ambiguous: the value and its converted counterpart are both written.
    (1200, 1200, 'The town flourished from AD 800 to 1200.', ('phase', 1200, 1200)),
    (800, 800, 'The town flourished from AD 800 to 1200.', ('phase', 800, 800)),
    (1100, 1100, 'Founded in AD 1100, the town was abandoned by AD 900.', ('phase', 1100, 1100)),
    # Modern history: wholly after 1950 is an undated observation.
    (1984, 1984, 'UNESCO inscribed Zzyzx Hall as a World Heritage Site in 1984.', OBS),
    (2013, 2013, 'The road beside the hall was closed in June 2013.', OBS),
    (1995, 1995, 'A management authority for the hall was founded in 1995.', OBS),
    (8, 8, 'Zzyzx Hall was declared a heritage site in 1992.', OBS),
    (1, 1, 'A 2019 survey mapped the strata at Zzyzx.', OBS),
    (3, 5, 'Digs ran from 2005 to 2007.', OBS),
    # Starting before 1950 and ending after 2000: still a phase, young clamped to 0.
    (1900, 2010, 'The quarry was worked from 1900 to 2010.', ('phase', 0, 100)),
    (1852, 2020, 'Digging began in 1852 and resumed in 2020.', ('phase', 0, 148)),
    # Phases reaching 1950 or earlier stay as they are.
    (50, 50, 'An earthquake on 21 May 1950 damaged the town.', ('phase', 50, 50)),
    (42, 203, 'The trilithon collapsed in 1797 and was restored in 1958.', ('phase', 42, 203)),
    (300, 311, 'The ruins were described in 1689 and 1700.', ('phase', 300, 311)),
]


class ToBp(unittest.TestCase):
    def test_every_case(self):
        for young, old, text, expected in CASES:
            with self.subTest(text=text, young=young, old=old):
                self.assertEqual(eras.to_bp('phase', young, old, text), expected)

    def test_converting_twice_equals_converting_once(self):
        for young, old, text, _ in CASES:
            with self.subTest(text=text, young=young, old=old):
                once = eras.to_bp('phase', young, old, text)
                self.assertEqual(eras.to_bp(*once, text), once)

    def test_other_kinds_and_bad_bounds(self):
        self.assertEqual(eras.to_bp('observation', -1, -1, 'In 1984 it was listed.'), OBS)
        self.assertEqual(eras.to_bp('interpretation', -1, -1, 'Built in 1170.'), ('interpretation', -1, -1))
        self.assertEqual(eras.to_bp('phase', -1, 5, 'Odd.'), OBS)
        self.assertEqual(eras.to_bp('phase', '1170', 1170, 'In 1170.'), OBS)

    def test_reference_year_is_one_named_constant(self):
        self.assertEqual((eras.REFERENCE_YEAR, eras.MODERN_AFTER), (2000, 1950))
        with patch.object(eras, 'REFERENCE_YEAR', 1950):
            self.assertEqual(eras.to_bp('phase', 1170, 1170, 'In 1170 an earthquake ruined the walls.'),
                             ('phase', 780, 780))
            self.assertEqual(eras.to_bp('phase', 2300, 2300, 'Stones were raised in 2300 BC.'), ('phase', 4250, 4250))


if __name__ == '__main__':
    unittest.main()
