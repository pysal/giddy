import libpysal as ps
import mapclassify as mc
import numpy as np
import pandas as pd

from ..markov import Markov
from ..mobility import markov_mobility

YEARS = [str(y) for y in range(1929, 2010)]


class TestShorrock:
    def test___init__(self):
        pci = pd.read_csv(ps.examples.get_path("usjoin.csv"))[YEARS]
        q5 = pci.apply(lambda col: mc.Quantiles(col).yb)
        m = Markov(q5)
        np.testing.assert_array_almost_equal(
            markov_mobility(m.p, measure="P"), 0.19758992000997844
        )


class TestMarkovMobility:
    def test___init__(self):
        pi = np.array([0.1, 0.2, 0.2, 0.4, 0.1])
        pci = pd.read_csv(ps.examples.get_path("usjoin.csv"))[YEARS]
        q5 = pci.apply(lambda col: mc.Quantiles(col).yb)
        m = Markov(q5)
        np.testing.assert_array_almost_equal(
            markov_mobility(m.p, measure="P"), 0.19758992000997844
        )
        np.testing.assert_array_almost_equal(
            markov_mobility(m.p, measure="D"), 0.60684854623695594
        )
        np.testing.assert_array_almost_equal(
            markov_mobility(m.p, measure="L2"), 0.039782002308159647
        )
        np.testing.assert_array_almost_equal(
            markov_mobility(m.p, measure="B1", ini=pi), 0.2277675878319787
        )
        np.testing.assert_array_almost_equal(
            markov_mobility(m.p, measure="B2", ini=pi), 0.046366601194789261
        )
