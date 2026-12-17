"""
Utilities for the spatial dynamics module.
"""

__all__ = ["shuffle_matrix", "get_lower", "fill_empty_diagonals"]

import copy
from collections.abc import Mapping

import numpy as np
import pandas as pd
from pandas.api.types import is_list_like


def _resolve_array(data, allow_frame=False):
    """
    Normalize array-like input to a :class:`numpy.ndarray`.

    Follows ``inequality.utils._resolve_array`` (pysal/inequality#116) and the
    PySAL convention agreed there: callers select columns themselves and pass
    the data, e.g. ``Tau(df["1929"], df["2009"])``, rather than a DataFrame
    plus a column name. A :class:`pandas.DataFrame` is accepted only where the
    input is an (n, t) panel of n units over t periods, with every column
    being one period.

    Parameters
    ----------
    data : array-like
        Any list-like object (``list``, ``tuple``, ``range``, generator,
        :class:`numpy.ndarray`, :class:`pandas.Series`, ...). Strings,
        scalars and mappings are rejected.
    allow_frame : bool, default False
        Whether to accept a :class:`pandas.DataFrame` as (n, t) panel input.

    Returns
    -------
    numpy.ndarray
        Nullable (extension) numeric dtypes, such as ``Int64``, ``Float64``
        or Arrow-backed numbers, are converted to plain numpy dtypes, with
        missing values as ``nan``.

    Raises
    ------
    TypeError
        If ``data`` is a mapping, is not list-like (e.g. a string or a
        scalar), or is a :class:`pandas.DataFrame` and ``allow_frame`` is
        ``False``.

    Examples
    --------
    >>> import pandas as pd
    >>> from giddy.util import _resolve_array
    >>> _resolve_array([1, 2, 3])
    array([1, 2, 3])
    >>> _resolve_array(x * x for x in range(4))
    array([0, 1, 4, 9])
    >>> _resolve_array(pd.Series([1, 2, 3], index=[10, 20, 30]))
    array([1, 2, 3])
    >>> df = pd.DataFrame({"a": [1, 2], "b": [3, 4], "c": [5, 6]})
    >>> _resolve_array(df[["c", "a"]], allow_frame=True)
    array([[5, 1],
           [6, 2]])
    >>> _resolve_array(df)
    Traceback (most recent call last):
    ...
    TypeError: DataFrame input is not supported directly — pass a column as a Series, e.g. df['col'].

    Nullable (extension) numeric dtypes are converted to plain numpy dtypes,
    with missing values as ``nan``:

    >>> _resolve_array(pd.Series([1, 2, 3], dtype="Int64"))
    array([1, 2, 3])
    >>> _resolve_array(pd.Series([1.5, None], dtype="Float64"))
    array([1.5, nan])
    """  # noqa: E501
    if isinstance(data, pd.DataFrame):
        if allow_frame:
            return _pandas_to_numpy(data)
        # A DataFrame is list-like, but iterating one yields its column
        # names, not its values, so it must not fall through to the generic
        # branch below.
        raise TypeError(
            "DataFrame input is not supported directly — pass a column as a "
            "Series, e.g. df['col']."
        )
    if isinstance(data, pd.Series):
        return _pandas_to_numpy(data)
    if isinstance(data, np.ndarray):
        return data
    # Objects that define their own array conversion (polars, pyarrow,
    # xarray, ...) must use it: iterating them can yield something else,
    # e.g. a polars DataFrame yields its columns and a pyarrow Array yields
    # pyarrow scalars.
    if hasattr(data, "__array__"):
        return np.asarray(data)
    # iterating a mapping yields its keys, not the data
    if is_list_like(data) and not isinstance(data, Mapping):
        # materialize generators and other one-shot iterables
        return np.asarray(list(data))
    raise TypeError(
        "Input should be array-like (list, tuple, ndarray, generator, "
        "pandas Series, ...)."
    )


def _pandas_to_numpy(data):
    """
    Convert a Series or DataFrame to numpy, mapping nullable (extension)
    numeric dtypes such as ``Int64``, ``Float64`` or Arrow-backed numbers to
    plain numpy dtypes. Without this, ``to_numpy()`` returns an object array
    for those dtypes, which breaks downstream numeric code (e.g. the sparse
    spatial lag).

    Integer columns without missing values become ``int64``; any other
    numeric extension data becomes ``float64`` with missing values as
    ``nan``. Non-numeric data (e.g. string states) is returned unchanged.
    """
    dtypes = list(data.dtypes) if isinstance(data, pd.DataFrame) else [data.dtype]
    has_extension = any(not isinstance(dt, np.dtype) for dt in dtypes)
    all_numeric = all(pd.api.types.is_numeric_dtype(dt) for dt in dtypes)
    if not (has_extension and all_numeric):
        return data.to_numpy()
    all_integer = all(pd.api.types.is_integer_dtype(dt) for dt in dtypes)
    if all_integer and not data.isna().to_numpy().any():
        return data.to_numpy(dtype=np.int64)
    return data.to_numpy(dtype=np.float64, na_value=np.nan)


def _check_index_aligned(**inputs):
    """
    Check that all pandas inputs share the same index.

    Paired inputs (e.g. ``x`` and ``y`` in :class:`giddy.rank.Tau`) are
    matched by position, not by label. If they come from differently ordered
    tables, the results would be silently wrong, so raise instead.

    Parameters
    ----------
    **inputs
        Named inputs. Those that are not a pandas Series or DataFrame are
        ignored.

    Raises
    ------
    ValueError
        If two or more pandas inputs have indexes that are not equal.

    Examples
    --------
    >>> import pandas as pd
    >>> from giddy.util import _check_index_aligned
    >>> x = pd.Series([1, 2, 3], index=["a", "b", "c"])
    >>> _check_index_aligned(x=x, y=x * 2, regime=[0, 1, 1])
    >>> y = x.sort_values(ascending=False)
    >>> _check_index_aligned(x=x, y=y)  # doctest: +ELLIPSIS
    Traceback (most recent call last):
    ...
    ValueError: The pandas inputs x and y do not share the same index. ...
    """
    pandas_inputs = [
        (name, obj)
        for name, obj in inputs.items()
        if isinstance(obj, (pd.Series, pd.DataFrame))
    ]
    if len(pandas_inputs) < 2:
        return
    first_name, first = pandas_inputs[0]
    for name, obj in pandas_inputs[1:]:
        if not first.index.equals(obj.index):
            raise ValueError(
                f"The pandas inputs {first_name} and {name} do not share the "
                "same index. They are matched by position, so they must "
                "describe the same units in the same order. Align them first, "
                f"e.g. with `{name}.reindex({first_name}.index)`."
            )


def _neighbor_positions(w, n):
    """
    Neighbors of each observation as row positions.

    Following the PySAL convention, row ``k`` of the data is the observation
    with id ``w.id_order[k]``. Converting ids to positions once lets callers
    index plain numpy arrays, whatever the weights' ids are (0..n-1, names,
    or the original labels of a sorted or filtered table).

    Parameters
    ----------
    w : libpysal.weights.W
        Spatial weights.
    n : int
        Number of observations in the data.

    Returns
    -------
    list of numpy.ndarray
        Element ``k`` holds the row positions of the neighbors of row ``k``.

    Raises
    ------
    ValueError
        If ``n`` differs from the number of observations in ``w``.

    Examples
    --------
    >>> from libpysal.weights import W
    >>> from giddy.util import _neighbor_positions
    >>> w = W({"b": ["a"], "a": ["b", "c"], "c": ["a"]}, id_order=["a", "b", "c"])
    >>> [p.tolist() for p in _neighbor_positions(w, 3)]
    [[1, 2], [0], [0]]
    """
    if n != w.n:
        raise ValueError(f"The data have {n} observations but the weights have {w.n}.")
    id2i = w.id2i
    return [np.array([id2i[j] for j in w.neighbors[i]], dtype=int) for i in w.id_order]


def shuffle_matrix(X, ids):
    """
    Random permutation of rows and columns of a matrix

    Parameters
    ----------
    X   : array
          (k, k), array to be permutated.
    ids : array
          range (k, ).

    Returns
    -------
    X   : array
          (k, k) with rows and columns randomly shuffled.

    Examples
    --------
    >>> import numpy as np
    >>> from giddy.util import shuffle_matrix
    >>> X=np.arange(16)
    >>> X.shape=(4,4)
    >>> np.random.seed(10)
    >>> shuffle_matrix(X,list(range(4)))
    array([[10,  8, 11,  9],
           [ 2,  0,  3,  1],
           [14, 12, 15, 13],
           [ 6,  4,  7,  5]])

    """
    np.random.shuffle(ids)
    return X[ids, :][:, ids]


def get_lower(matrix):
    """
    Flattens the lower part of an n x n matrix into an n*(n-1)/2 x 1 vector.

    Parameters
    ----------
    matrix  : array
              (n, n) numpy array, a distance matrix.

    Returns
    -------
    lowvec  : array
              numpy array, the lower half of the distance matrix flattened into
              a vector of length n*(n-1)/2.

    Examples
    --------
    >>> import numpy as np
    >>> from giddy.util import get_lower
    >>> test = np.array([[0,1,2,3],[1,0,1,2],[2,1,0,1],[4,2,1,0]])
    >>> lower = get_lower(test)
    >>> lower
    array([[1],
           [2],
           [1],
           [4],
           [2],
           [1]])

    """
    n = matrix.shape[0]
    lowvec = matrix[np.tril_indices(n, k=-1)].reshape(-1, 1)
    return lowvec


def fill_empty_diagonals(p):
    """
    Assign 1 to diagonal elements which fall in rows full of 0s to ensure
    the transition probability matrix is a stochastic one. Currently
    implemented for two- and three-dimensional transition probability
    matrices.

    Parameters
    ----------
    p        : array
               (k, k), an ergodic/non-ergodic Markov transition probability
               matrix.

    Returns
    -------
    p_temp   : array
               Matrix without rows full of 0 transition probabilities.
               (stochastic matrix)

    Examples
    --------
    >>> import numpy as np
    >>> from giddy.util import fill_empty_diagonals
    >>> p2 = np.array([[.5, .5, 0], [.3, .7, 0], [0, 0, 0]])
    >>> fill_empty_diagonals(p2)
    array([[0.5, 0.5, 0. ],
           [0.3, 0.7, 0. ],
           [0. , 0. , 1. ]])

    >>> p3 = np.array([[[0.5, 0.5, 0. ], [0.3, 0.7, 0. ], [0. , 0. , 0. ]],
    ...  [[0. , 0. , 0. ], [0.3, 0.7, 0. ], [0. , 0. , 0. ]]])
    >>> p_new = fill_empty_diagonals(p3)
    >>> p_new[1]
    array([[1. , 0. , 0. ],
           [0.3, 0.7, 0. ],
           [0. , 0. , 1. ]])
    """

    p_temp = np.asarray(p)
    if len(p_temp.shape) == 3:
        return _fill_empty_diagonal_3d(p_temp)
    elif len(p_temp.shape) == 2:
        return _fill_empty_diagonal_2d(p_temp)
    else:
        raise NotImplementedError(
            "Filling empty diagonals is only implemented for 2/3d matrices."
        )


def _fill_empty_diagonal_2d(p):
    """
    Assign 1 to diagonal elements which fall in rows full of 0s to ensure
    the transition probability matrix is a stochastic one.

    Parameters
    ----------
    p        : array
               (k, k), an ergodic/non-ergodic Markov transition probability
               matrix.

    Returns
    -------
    p_temp   : array
               Matrix without rows full of 0 transition probabilities.
               (stochastic matrix)

    """

    p_temp = copy.copy(p)
    p0 = p_temp.sum(axis=1) == 0
    if p0.sum() > 0:
        row_zero_i = np.where(p0)
        for row in row_zero_i:
            p_temp[row, row] = 1
    return p_temp


def _fill_empty_diagonal_3d(p):
    """
    Assign 1 to diagonal elements which fall in rows full of 0s to ensure
    the conditional transition probability matrices is are stochastic matrices.
    Staying probabilities are 1.

    Parameters
    ----------
    p        : array
               (m, k, k), m ergodic/non-ergodic Markov transition probability
               matrices.

    Returns
    -------
    p_temp   : array
               Matrices without rows full of 0 transition probabilities.
               (stochastic matrices)

    """

    p_temp = copy.copy(p)
    p0 = p_temp.sum(axis=2) == 0
    if p0.sum() > 0:
        rows, cols = np.where(p0)
        row_zero_i = list(zip(rows, cols, strict=False))
        for row in row_zero_i:
            i, j = row
            p_temp[i, j, j] = 1
    return p_temp
