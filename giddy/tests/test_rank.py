import libpysal as ps
import numpy as np
import pandas as pd
import pytest
from libpysal.weights import block_weights

from .. import rank

VNAMES = [f"pcgdp{dec}" for dec in range(1940, 2010, 10)]


def _mexico_df():
    # indexed by state name, so nothing can rely on a 0..n-1 index
    return pd.read_csv(ps.examples.get_path("mexico.csv")).set_index("State")


class TestTheta:
    def setup_method(self):
        self.df = _mexico_df()
        self.y = self.df[VNAMES].to_numpy()
        self.regime = self.df["esquivel99"].to_numpy()

    def test_defaults(self):
        np.random.seed(10)
        t = rank.Theta(self.y, self.regime, 999)
        k = self.y.shape[1]
        obs = t.theta.tolist()
        exp = [[0.41538462, 0.28070175, 0.61363636, 0.62222222, 0.33333333, 0.47222222]]
        for i in range(k - 1):
            assert pytest.approx(exp[0][i]) == obs[0][i]
        obs = t.pvalue_left.tolist()
        exp = [0.307, 0.077, 0.823, 0.552, 0.045, 0.735]
        for i in range(k - 1):
            assert pytest.approx(exp[i]) == obs[i]
        obs = t.total.tolist()
        exp = [130.0, 114.0, 88.0, 90.0, 90.0, 72.0]
        for i in range(k - 1):
            assert pytest.approx(exp[i]) == obs[i]
        assert t.max_total == 512

    def test_pandas_input(self):
        np.random.seed(10)
        expected = rank.Theta(self.y, self.regime, 99)
        np.random.seed(10)
        t = rank.Theta(self.df[VNAMES], self.df["esquivel99"], 99)
        np.testing.assert_array_almost_equal(t.theta, expected.theta)
        np.testing.assert_array_almost_equal(t.pvalue_left, expected.pvalue_left)


class TestSpatialTau:
    def setup_method(self):
        self.df = _mexico_df()
        self.y = self.df[VNAMES].to_numpy()
        self.w = ps.weights.block_weights(self.df["esquivel99"].to_numpy())

    def test_defaults(self):
        np.random.seed(12345)
        k = self.y.shape[1]
        obs = [
            rank.SpatialTau(self.y[:, i], self.y[:, i + 1], self.w, 99)
            for i in range(k - 1)
        ]
        tau_s = [0.397, 0.492, 0.651, 0.714, 0.683, 0.810]
        ev_tau_s = [0.659, 0.706, 0.772, 0.752, 0.705, 0.819]
        p_vals = [0.010, 0.010, 0.020, 0.210, 0.270, 0.280]
        for i in range(k - 1):
            assert pytest.approx(tau_s[i], 3) == obs[i].tau_spatial
            assert pytest.approx(ev_tau_s[i], 3) == obs[i].taus.mean()
            assert pytest.approx(p_vals[i], 3) == obs[i].tau_spatial_psim
        st12 = rank.SpatialTau(self.y[:, 1], self.y[:, 2], self.w)
        st21 = rank.SpatialTau(self.y[:, 2], self.y[:, 1], self.w)
        assert pytest.approx(st12.tau_spatial) == st21.tau_spatial

    def test_pandas_input(self):
        x, y = self.df["pcgdp1940"], self.df["pcgdp1950"]
        np.random.seed(12345)
        expected = rank.SpatialTau(self.y[:, 0], self.y[:, 1], self.w, 99)
        np.random.seed(12345)
        st = rank.SpatialTau(x, y, self.w, 99)
        assert st.tau_spatial == expected.tau_spatial
        np.testing.assert_array_equal(st.taus, expected.taus)
        assert st.tau_spatial_psim == expected.tau_spatial_psim


class TestTau:
    def test_defaults(self):
        x1 = [12, 2, 1, 12, 2]
        x2 = [1, 4, 7, 1, 0]
        kt = rank.Tau(x1, x2)
        assert pytest.approx(kt.tau, 5) == -0.47140452079103173
        assert pytest.approx(kt.tau_p, 5) == 0.24821309157521476
        x1 = [0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1]
        x2 = [1, 4, 7, 1, 1, 3, 1, 6, 7, 7, 3, 6, 2, 7, 2, 8]
        kt12 = rank.Tau(x1, x2)
        kt21 = rank.Tau(x2, x1)
        assert kt12.tau == kt21.tau
        assert pytest.approx(kt12.tau) == 0.15494494670022804

    def test_pandas_input(self):
        x1 = pd.Series([12, 2, 1, 12, 2], index=list("abcde"))
        x2 = pd.Series([1, 4, 7, 1, 0], index=list("abcde"))
        kt = rank.Tau(x1, x2)
        assert pytest.approx(kt.tau, 5) == -0.47140452079103173

    def test_any_array_like(self):
        kt = rank.Tau((v for v in [12, 2, 1, 12, 2]), (1, 4, 7, 1, 0))
        assert pytest.approx(kt.tau, 5) == -0.47140452079103173

    def test_dataframe_rejected(self):
        df = pd.DataFrame({"a": [12, 2, 1, 12, 2], "b": [1, 4, 7, 1, 0]})
        with pytest.raises(TypeError, match="DataFrame input is not supported"):
            rank.Tau(df, df["b"])


class _MexicoRelative:
    """Relative incomes (state / national mean) for 1940 and 1950, as arrays."""

    def setup_method(self):
        self.df = _mexico_df()
        r = self.df[VNAMES] / self.df[VNAMES].mean(axis=0)
        self.r = r
        self.x = r["pcgdp1940"].to_numpy()
        self.y = r["pcgdp1950"].to_numpy()
        self.regime = self.df["esquivel99"].to_numpy()
        self.w = ps.weights.block_weights(self.regime)


class TestTauLocal(_MexicoRelative):
    def test_defaults(self):
        res = rank.Tau_Local(self.x, self.y)
        exp = np.array(
            [-0.03225806, 0.93548387, 0.80645161, 0.74193548, 0.93548387,
             0.74193548, 0.67741935, 0.41935484, 1.0, 0.5483871,
             0.74193548, 0.93548387, 0.67741935, 0.74193548, 0.80645161,
             0.74193548, 0.5483871, 0.67741935, 0.74193548, 0.74193548,
             0.5483871, -0.16129032, 0.93548387, 0.61290323, 0.67741935,
             0.48387097, 0.93548387, 0.61290323, 0.74193548, 0.41935484,
             0.61290323, 0.61290323]
        )  # fmt: skip
        np.testing.assert_array_almost_equal(res.tau_local, exp)
        assert res.n == 32
        assert res.S.shape == (32, 32)
        # the local values average to the classic (global) tau
        assert pytest.approx(res.tau) == 0.6612903225806451
        assert pytest.approx(res.tau) == rank.Tau(self.x, self.y).tau

    def test_pandas_input(self):
        expected = rank.Tau_Local(self.x, self.y)
        res = rank.Tau_Local(self.r["pcgdp1940"], self.r["pcgdp1950"])
        np.testing.assert_array_equal(res.tau_local, expected.tau_local)
        assert res.tau == expected.tau


class TestTauLocalNeighbor(_MexicoRelative):
    def test_defaults(self):
        np.random.seed(10)
        res = rank.Tau_Local_Neighbor(self.x, self.y, self.w, permutations=999)
        exp = np.array(
            [-0.2, 1.0, 1.0, 1.0, 0.33333333, 0.6, 0.6, -0.5, 1.0, 1.0,
             0.2, 0.33333333, 0.33333333, 0.5, 1.0, 1.0, 1.0, 0.0, 0.6,
             -0.33333333, -0.33333333, -0.6, 1.0, 0.2, 0.0, 0.2, 1.0, 0.6,
             0.33333333, 0.5, 0.5, -0.2]
        )  # fmt: skip
        np.testing.assert_array_almost_equal(res.tau_ln, exp)
        exp = np.array(
            [0.03968254, 0.03968254, 0.03174603, 0.03174603, 0.02380952,
             0.03968254, 0.03968254, 0.03174603, 0.00793651, 0.03968254,
             0.03968254, 0.02380952, 0.02380952, 0.03174603, 0.00793651,
             0.02380952, 0.02380952, 0.03174603, 0.03968254, 0.02380952,
             0.02380952, 0.03968254, 0.03174603, 0.03968254, 0.03174603,
             0.03968254, 0.03174603, 0.03968254, 0.02380952, 0.03174603,
             0.03174603, 0.03968254]
        )  # fmt: skip
        np.testing.assert_array_almost_equal(res.tau_ln_weights, exp)
        exp = np.array(
            [0.541, 0.852, 0.668, 0.568, 0.11, 0.539, 0.609, 0.058, 1.0,
             0.255, 0.125, 0.087, 0.393, 0.433, 0.908, 0.657, 0.447, 0.128,
             0.531, 0.033, 0.12, 0.271, 0.868, 0.234, 0.124, 0.387, 0.859,
             0.697, 0.349, 0.664, 0.596, 0.041]
        )  # fmt: skip
        np.testing.assert_array_almost_equal(res.tau_ln_pvalues, exp)
        exp_sign = np.ones(32, dtype=int)
        exp_sign[[0, 7, 19, 20, 21, 31]] = -1
        np.testing.assert_array_equal(res.sign, exp_sign)
        # the weighted local values sum to the global spatial tau
        st = rank.SpatialTau(self.x, self.y, self.w)
        assert pytest.approx((res.tau_ln * res.tau_ln_weights).sum()) == (
            st.tau_spatial
        )

    def test_pandas_input(self):
        np.random.seed(10)
        expected = rank.Tau_Local_Neighbor(self.x, self.y, self.w, permutations=99)
        np.random.seed(10)
        res = rank.Tau_Local_Neighbor(
            self.r["pcgdp1940"], self.r["pcgdp1950"], self.w, permutations=99
        )
        np.testing.assert_array_equal(res.tau_ln, expected.tau_ln)
        np.testing.assert_array_equal(res.tau_ln_pvalues, expected.tau_ln_pvalues)


class TestTauLocalNeighborhood(_MexicoRelative):
    def test_defaults(self):
        np.random.seed(10)
        res = rank.Tau_Local_Neighborhood(self.x, self.y, self.w, permutations=999)
        exp = np.array(
            [0.06666667, 0.6, 0.2, 0.8, 0.33333333, 0.6, 0.6, 0.2, 1.0,
             0.06666667, 0.06666667, 0.33333333, 0.33333333, 0.2, 1.0,
             0.33333333, 0.33333333, 0.2, 0.6, 0.33333333, 0.33333333,
             0.06666667, 0.8, 0.06666667, 0.2, 0.6, 0.8, 0.6, 0.33333333,
             0.8, 0.8, 0.06666667]
        )  # fmt: skip
        np.testing.assert_array_almost_equal(res.tau_lnhood, exp)
        exp = np.array(
            [0.106, 0.33, 0.107, 0.535, 0.137, 0.414, 0.432, 0.169, 1.0,
             0.03, 0.019, 0.146, 0.249, 0.1, 0.908, 0.225, 0.311, 0.125,
             0.399, 0.215, 0.334, 0.115, 0.669, 0.045, 0.11, 0.525, 0.655,
             0.466, 0.236, 0.413, 0.504, 0.038]
        )  # fmt: skip
        np.testing.assert_array_almost_equal(res.tau_lnhood_pvalues, exp)
        np.testing.assert_array_equal(res.sign, np.ones(32, dtype=int))

    def test_pandas_input(self):
        np.random.seed(10)
        expected = rank.Tau_Local_Neighborhood(self.x, self.y, self.w, permutations=99)
        np.random.seed(10)
        res = rank.Tau_Local_Neighborhood(
            self.r["pcgdp1940"], self.r["pcgdp1950"], self.w, permutations=99
        )
        np.testing.assert_array_equal(res.tau_lnhood, expected.tau_lnhood)
        np.testing.assert_array_equal(
            res.tau_lnhood_pvalues, expected.tau_lnhood_pvalues
        )


class TestTauRegional(_MexicoRelative):
    def test_defaults(self):
        x = self.df["pcgdp1940"].to_numpy()
        y = self.df["pcgdp2000"].to_numpy()
        np.random.seed(10)
        res = rank.Tau_Regional(x, y, self.regime, permutations=999)
        exp = np.array(
            [
                [1.0, 0.25, 0.5, 0.6, 0.83333333, 0.6, 1.0],
                [0.25, 0.33333333, 0.5, 0.3, 0.91666667, 0.4, 0.75],
                [0.5, 0.5, 0.6, 0.4, 0.38888889, 0.53333333, 0.83333333],
                [0.6, 0.3, 0.4, 0.2, 0.4, 0.28, 0.8],
                [0.83333333, 0.91666667, 0.38888889, 0.4, 0.6, 0.73333333, 1.0],
                [0.6, 0.4, 0.53333333, 0.28, 0.73333333, 0.8, 0.8],
                [1.0, 0.75, 0.83333333, 0.8, 1.0, 0.8, 0.33333333],
            ]
        )
        np.testing.assert_array_almost_equal(res.tau_reg, exp)
        exp = np.array(
            [
                [0.782, 0.227, 0.464, 0.638, 0.294, 0.627, 0.201],
                [0.227, 0.352, 0.391, 0.14, 0.048, 0.252, 0.327],
                [0.464, 0.391, 0.587, 0.198, 0.107, 0.423, 0.124],
                [0.638, 0.14, 0.198, 0.141, 0.184, 0.089, 0.217],
                [0.294, 0.048, 0.107, 0.184, 0.583, 0.25, 0.005],
                [0.627, 0.252, 0.423, 0.089, 0.25, 0.38, 0.227],
                [0.201, 0.327, 0.124, 0.217, 0.005, 0.227, 0.322],
            ]
        )
        np.testing.assert_array_almost_equal(res.tau_reg_pvalues, exp)
        # one row/column per region, symmetric
        assert res.tau_reg.shape == (7, 7)
        np.testing.assert_array_almost_equal(res.tau_reg, res.tau_reg.T)

    def test_pandas_input(self):
        x = self.df["pcgdp1940"].to_numpy()
        y = self.df["pcgdp2000"].to_numpy()
        np.random.seed(10)
        expected = rank.Tau_Regional(x, y, self.regime, permutations=99)
        np.random.seed(10)
        res = rank.Tau_Regional(
            self.df["pcgdp1940"],
            self.df["pcgdp2000"],
            self.df["esquivel99"],
            permutations=99,
        )
        np.testing.assert_array_equal(res.tau_reg, expected.tau_reg)
        np.testing.assert_array_equal(res.tau_reg_pvalues, expected.tau_reg_pvalues)


class TestMisalignedIndex(_MexicoRelative):
    """Paired pandas inputs with different indexes must raise, not misalign."""

    def setup_method(self):
        super().setup_method()
        self.x = self.r["pcgdp1940"]
        # same values, different row order: matching by position would be wrong
        self.y_shuffled = self.r["pcgdp1950"].sort_values()
        self.regime = self.df["esquivel99"]

    @pytest.mark.parametrize(
        "cls", [rank.Tau, rank.Tau_Local], ids=lambda c: c.__name__
    )
    def test_xy(self, cls):
        with pytest.raises(ValueError, match="do not share the same index"):
            cls(self.x, self.y_shuffled)

    @pytest.mark.parametrize(
        "cls",
        [rank.SpatialTau, rank.Tau_Local_Neighbor, rank.Tau_Local_Neighborhood],
        ids=lambda c: c.__name__,
    )
    def test_xy_w(self, cls):
        with pytest.raises(ValueError, match="do not share the same index"):
            cls(self.x, self.y_shuffled, self.w)

    def test_tau_regional(self):
        with pytest.raises(ValueError, match="x and regime"):
            rank.Tau_Regional(self.x, self.r["pcgdp1950"], self.regime.sort_values())

    def test_theta(self):
        with pytest.raises(ValueError, match="y and regime"):
            rank.Theta(self.r, self.regime.sort_values(), 9)

    def test_mixed_pandas_and_array_is_allowed(self):
        # only pandas inputs carry an index; arrays are taken as given
        expected = rank.Tau(self.x.to_numpy(), self.r["pcgdp1950"].to_numpy())
        kt = rank.Tau(self.x, self.r["pcgdp1950"].to_numpy())
        assert kt.tau == expected.tau


class TestWeightsIds(_MexicoRelative):
    """Rows follow w.id_order, whatever the weights' ids are."""

    def setup_method(self):
        super().setup_method()
        x, y, regime = self.x, self.y, self.regime
        self.expected = {
            "SpatialTau": rank.SpatialTau(x, y, self.w).tau_spatial,
            "Tau_Local_Neighbor": rank.Tau_Local_Neighbor(x, y, self.w).tau_ln,
            "Tau_Local_Neighborhood": rank.Tau_Local_Neighborhood(
                x, y, self.w
            ).tau_lnhood,
        }
        # a table sorted by income, keeping its original 0..n-1 labels
        self.order = np.argsort(x)
        self.sorted_ids = block_weights(regime[self.order], ids=self.order.tolist())
        # weights keyed by state name
        self.named = block_weights(regime, ids=self.df.index.tolist())

    def _check(self, x, y, w, order):
        exp = self.expected
        res = rank.SpatialTau(x, y, w)
        assert res.tau_spatial == pytest.approx(exp["SpatialTau"])
        res = rank.Tau_Local_Neighbor(x, y, w)
        np.testing.assert_array_almost_equal(
            res.tau_ln, exp["Tau_Local_Neighbor"][order]
        )
        res = rank.Tau_Local_Neighborhood(x, y, w)
        np.testing.assert_array_almost_equal(
            res.tau_lnhood, exp["Tau_Local_Neighborhood"][order]
        )

    @pytest.mark.parametrize("as_series", [False, True], ids=["array", "series"])
    def test_sorted_table_ids(self, as_series):
        o = self.order
        x, y = self.x[o], self.y[o]
        if as_series:
            x, y = pd.Series(x, index=o), pd.Series(y, index=o)
        self._check(x, y, self.sorted_ids, o)

    @pytest.mark.parametrize("as_series", [False, True], ids=["array", "series"])
    def test_name_ids(self, as_series):
        x, y = self.x, self.y
        if as_series:
            x, y = self.r["pcgdp1940"], self.r["pcgdp1950"]
        self._check(x, y, self.named, np.arange(len(x)))

    def test_permutations_with_name_ids(self):
        np.random.seed(10)
        expected = rank.SpatialTau(self.x, self.y, self.w, 99)
        np.random.seed(10)
        res = rank.SpatialTau(self.r["pcgdp1940"], self.r["pcgdp1950"], self.named, 99)
        np.testing.assert_array_almost_equal(res.taus, expected.taus)

    def test_size_mismatch(self):
        with pytest.raises(ValueError, match="observations but the weights"):
            rank.SpatialTau(self.x[:-1], self.y[:-1], self.w)
