import numpy as np
import pandas as pd
import pytest
from libpysal.weights import W

from .. import util


class TestShuffleMatrix:
    def setup_method(self):
        self.X = np.arange(16)
        self.X.shape = (4, 4)

    def test_shuffle_matrix(self):
        np.random.seed(10)
        obs = util.shuffle_matrix(self.X, list(range(4))).flatten().tolist()
        exp = [10, 8, 11, 9, 2, 0, 3, 1, 14, 12, 15, 13, 6, 4, 7, 5]
        for i in range(16):
            assert exp[i] == obs[i]


class TestGetLower:
    def setup_method(self):
        self.X = np.arange(16)
        self.X.shape = (4, 4)

    def test_get_lower(self):
        np.random.seed(10)
        obs = util.get_lower(self.X).flatten().tolist()
        exp = [4, 8, 9, 12, 13, 14]
        for i in range(6):
            assert exp[i] == obs[i]


class TestFillDiagonal:
    def setup_method(self):
        self.p3 = np.array([[0.5, 0.5, 0], [0.3, 0.7, 0], [0, 0, 0]])
        self.p23 = np.array(
            [
                [[0.5, 0.5, 0], [0.3, 0.7, 0], [0, 0, 0]],
                [[0, 0, 0], [0.3, 0.7, 0], [0, 0, 0]],
            ]
        )

    # def test_fill_diag2(self):
    #     obs = util.fill_empty_diagonal_2d(self.p3)
    #     exp = np.array([[0.5, 0.5, 0. ], [0.3, 0.7, 0. ], [0. , 0. , 1. ]])
    #     np.testing.assert_array_almost_equal(exp, obs)
    #
    #     with self.assertRaises(ValueError):
    #         obs = util.fill_empty_diagonal_2d(self.p23)
    #
    # def test_fill_diag3(self):
    #     obs = util.fill_empty_diagonal_3d(self.p23)
    #     exp = np.array([[[0.5, 0.5, 0. ], [0.3, 0.7, 0. ], [0. , 0. , 1. ]],
    #                     [[1. , 0. , 0. ], [0.3, 0.7, 0. ], [0. , 0. , 1. ]]])
    #     np.testing.assert_array_almost_equal(exp, obs)
    #
    #     with self.assertRaises(ValueError):
    #         obs = util.fill_empty_diagonal_3d(self.p3)

    def test_fill_diag(self):
        obs = util.fill_empty_diagonals(self.p3)
        exp = np.array([[0.5, 0.5, 0.0], [0.3, 0.7, 0.0], [0.0, 0.0, 1.0]])
        np.testing.assert_array_almost_equal(exp, obs)

        obs = util.fill_empty_diagonals(self.p23)
        exp = np.array(
            [
                [[0.5, 0.5, 0.0], [0.3, 0.7, 0.0], [0.0, 0.0, 1.0]],
                [[1.0, 0.0, 0.0], [0.3, 0.7, 0.0], [0.0, 0.0, 1.0]],
            ]
        )
        np.testing.assert_array_almost_equal(exp, obs)


class TestResolveArray:
    def test_passthrough(self):
        np.testing.assert_array_equal(util._resolve_array([1, 2]), [1, 2])
        a = np.arange(6).reshape(3, 2)
        np.testing.assert_array_equal(util._resolve_array(a), a)

    def test_series_drops_index(self):
        s = pd.Series([1, 2, 3], index=["a", "b", "c"])
        out = util._resolve_array(s)
        assert isinstance(out, np.ndarray)
        np.testing.assert_array_equal(out, [1, 2, 3])

    def test_dataframe_as_panel(self):
        df = pd.DataFrame({"a": [1, 2], "b": [3, 4], "c": [5, 6]})
        out = util._resolve_array(df, allow_frame=True)
        np.testing.assert_array_equal(out, [[1, 3, 5], [2, 4, 6]])
        out = util._resolve_array(df[["c", "a"]], allow_frame=True)
        np.testing.assert_array_equal(out, [[5, 1], [6, 2]])

    def test_dataframe_rejected_by_default(self):
        df = pd.DataFrame({"a": [1, 2]})
        with pytest.raises(TypeError, match="DataFrame input is not supported"):
            util._resolve_array(df)

    @pytest.mark.parametrize(
        "data",
        [(1, 2, 3), range(1, 4), (v for v in [1, 2, 3]), pd.Index([1, 2, 3])],
        ids=["tuple", "range", "generator", "index"],
    )
    def test_any_list_like(self, data):
        np.testing.assert_array_equal(util._resolve_array(data), [1, 2, 3])

    def test_nested_list_as_panel(self):
        out = util._resolve_array([[1, 2], [3, 4]])
        np.testing.assert_array_equal(out, [[1, 2], [3, 4]])

    def test_uses_own_array_conversion(self):
        # like a polars DataFrame: its array form is (n, t), but iterating
        # it yields columns, which would transpose the panel
        class ColumnIterable:
            def __init__(self, values):
                self.values = np.asarray(values)

            def __array__(self, dtype=None, copy=None):
                return self.values

            def __iter__(self):
                return iter(self.values.T)

        panel = np.arange(6).reshape(3, 2)
        out = util._resolve_array(ColumnIterable(panel), allow_frame=True)
        np.testing.assert_array_equal(out, panel)

    def test_pyarrow_array(self):
        pa = pytest.importorskip("pyarrow")
        out = util._resolve_array(pa.array([1.5, 2.5]))
        assert out.dtype == np.float64
        np.testing.assert_array_equal(out, [1.5, 2.5])

    @pytest.mark.parametrize(
        "data",
        ["abc", 3, 3.5, None, {"a": 1}],
        ids=["str", "int", "float", "none", "dict"],
    )
    def test_not_array_like(self, data):
        with pytest.raises(TypeError, match="should be array-like"):
            util._resolve_array(data)

    def test_nullable_integer(self):
        out = util._resolve_array(pd.Series([1, 2, 3], dtype="Int64"))
        assert out.dtype == np.int64
        np.testing.assert_array_equal(out, [1, 2, 3])

    def test_nullable_integer_with_missing(self):
        out = util._resolve_array(pd.Series([1, None, 3], dtype="Int64"))
        assert out.dtype == np.float64
        np.testing.assert_array_equal(out, [1.0, np.nan, 3.0])

    def test_nullable_float_dataframe(self):
        df = pd.DataFrame({"a": [0.5, 1.5], "b": [2.5, None]}).astype("Float64")
        out = util._resolve_array(df, allow_frame=True)
        assert out.dtype == np.float64
        np.testing.assert_array_equal(out, [[0.5, 2.5], [1.5, np.nan]])

    def test_mixed_numpy_and_nullable_columns(self):
        df = pd.DataFrame({"a": [1, 2], "b": pd.array([3, 4], dtype="Int64")})
        out = util._resolve_array(df, allow_frame=True)
        assert out.dtype == np.int64
        np.testing.assert_array_equal(out, [[1, 3], [2, 4]])

    def test_string_dtype_unchanged(self):
        out = util._resolve_array(pd.Series(["a", "b"], dtype="string"))
        np.testing.assert_array_equal(out, ["a", "b"])


class TestCheckIndexAligned:
    def setup_method(self):
        self.x = pd.Series([1, 2, 3], index=["a", "b", "c"])

    def test_aligned(self):
        util._check_index_aligned(x=self.x, y=self.x * 2)

    def test_misaligned(self):
        with pytest.raises(ValueError, match="x and y do not share"):
            util._check_index_aligned(x=self.x, y=self.x.sort_values(ascending=False))

    def test_dataframe_and_series(self):
        df = self.x.to_frame("v")
        util._check_index_aligned(y=df, regime=self.x)
        with pytest.raises(ValueError, match="y and regime"):
            util._check_index_aligned(y=df, regime=self.x.iloc[::-1])

    def test_non_pandas_ignored(self):
        util._check_index_aligned(x=self.x, y=[3, 2, 1], w=None)


class TestNeighborPositions:
    def test_reordered_integer_ids(self):
        # ids are 0..n-1 but not in row order, e.g. a sorted table
        w = W({2: [0], 0: [2, 1], 1: [0]}, id_order=[2, 0, 1])
        out = [p.tolist() for p in util._neighbor_positions(w, 3)]
        assert out == [[1], [0, 2], [1]]

    def test_size_mismatch(self):
        w = W({0: [1], 1: [0]})
        with pytest.raises(ValueError, match="3 observations but the weights have 2"):
            util._neighbor_positions(w, 3)
