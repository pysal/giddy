import libpysal as ps
import numpy as np
import pandas as pd
import pytest

from .. import directional


class TestRose:
    def setup_method(self):
        # the file ends with 5 lines of notes, so read only the 60 data rows
        spi = pd.read_csv(ps.examples.get_path("spi_download.csv"), nrows=60)
        spi.columns = spi.columns.str.strip()
        years = [str(y) for y in range(1969, 2009)]
        spi = spi.set_index("AreaName")[years]
        # keep the contiguous 48 states
        out = [
            "United States 3/",
            "Alaska 3/",
            "District of Columbia",
            "Hawaii 3/",
            "New England",
            "Mideast",
            "Great Lakes",
            "Plains",
            "Southeast",
            "Southwest",
            "Rocky Mountain",
            "Far West 3/",
        ]
        self.rel = spi.drop(out) / spi.loc["United States 3/"]
        gal = ps.io.open(ps.examples.get_path("states48.gal"))
        self.w = gal.read()
        self.w.transform = "r"
        self.Y = self.rel[["1969", "2008"]].to_numpy()

    def test_rose(self):
        k = 4
        np.random.seed(100)
        r4 = directional.Rose(self.Y, self.w, k)
        exp = [0.0, 1.57079633, 3.14159265, 4.71238898, 6.28318531]
        obs = list(r4.cuts)
        for i in range(k + 1):
            assert pytest.approx(exp[i]) == obs[i]
        assert list(r4.counts) == [32, 5, 9, 2]

        import matplotlib.pyplot as plt

        # plot
        fig, _ = r4.plot()
        plt.close(fig)
        # plot with attribute coloring
        fig, _ = r4.plot(attribute=self.Y[:, 0])
        plt.close(fig)

        # plot
        fig, _ = r4.plot_vectors()
        plt.close(fig)
        # customize plot
        fig, _ = r4.plot_vectors(arrows=False)
        plt.close(fig)

    def test_pandas_input(self):
        np.random.seed(100)
        r4 = directional.Rose(self.rel[["1969", "2008"]], self.w, k=4)
        np.testing.assert_array_equal(r4.Y, self.Y)
        assert list(r4.counts) == [32, 5, 9, 2]
