"""
Matrix Product State (MPS) representation of the joint return distribution.

Semantics
---------
The MPS stores a *probability* tensor directly (no Born rule):

    P(r_1, ..., r_N) = A[1]_{r_1} A[2]_{r_2} ... A[N]_{r_N} / Z

where A[i]_{r} is the (chi_left x chi_right) matrix slice of site i at bin r
and Z is the total mass (the same contraction with every physical index summed).
Every statistic in this module -- marginals, moments, sampling, likelihood --
is a *linear* contraction of the same tensors, so they are consistent with each
other by construction. Environments are cached, so after one O(N d chi^2) pass
each marginal costs O(d chi^2) and the full covariance costs O(N^2 chi^2).

Fitting
-------
``method="factor"`` (default). A K-factor Gaussian model is fitted to the
returns (top-K eigenvectors of the sample covariance, idiosyncratic variance on
the diagonal) and encoded *exactly* as a mixture of product distributions over
Gauss-Hermite quadrature nodes of the factors. With Q nodes per factor the bond
dimension is Q**K. Because Gauss-Hermite integrates polynomials of degree
2Q-1 exactly, the contracted mean and covariance equal the factor model's
(up to bin discretisation), the tensors are non-negative, and the result does
not depend on the order of the assets.

``method="svd"``. The exact tensor-train of the empirical (binned) measure,
compressed by sequential SVD truncation to ``bond_dim``. Exact when
``bond_dim >= num_samples``. The empirical measure of S points has tensor-train
rank S with an almost flat spectrum, so at bond dimensions well below S this is
a poor estimator; it is kept as the honest non-parametric baseline and the
discarded singular-value weight is reported in ``fit_info``.
"""

from dataclasses import dataclass

import numpy as np
import structlog
from numpy.polynomial.hermite_e import hermegauss
from scipy.linalg import svd
from scipy.special import ndtr

from vriddhi.core.discretization import ReturnDiscretizer

logger = structlog.get_logger(__name__)

_TINY = 1e-300


@dataclass
class MPSConfig:
    """Configuration for MPS."""

    num_assets: int
    physical_dim: int = 40
    bond_dim: int = 32
    max_bond_dim: int = 64
    dtype: np.dtype = np.float64


class MatrixProductState:
    """
    Matrix Product State representation of the joint return distribution.

    Each asset i has a tensor of shape (chi_left, d, chi_right) where d is the
    number of return bins and chi the bond dimension. See the module docstring
    for the probability semantics and the fitting methods.
    """

    GRID_SIGMAS = 4.0  # per-asset grid half-width in standard deviations (factor fit)

    def __init__(
        self,
        num_assets: int,
        physical_dim: int = 40,
        bond_dim: int = 32,
        discretizer: ReturnDiscretizer | None = None,
    ):
        if num_assets < 1:
            raise ValueError("num_assets must be >= 1")
        self.num_assets = num_assets
        self.physical_dim = physical_dim
        self.bond_dim = bond_dim
        self.dtype = np.float64

        if discretizer is None:
            self.discretizer = ReturnDiscretizer(num_bins=physical_dim)
        else:
            self.discretizer = discretizer
        if self.discretizer.num_bins != physical_dim:
            raise ValueError(
                f"discretizer has {self.discretizer.num_bins} bins, expected {physical_dim}"
            )

        # One grid per site. The factor fit replaces these with grids scaled to
        # each asset's own volatility, so a 0.05%-vol debt fund and a 3%-vol
        # small cap are both resolved by the same number of bins.
        self.site_discretizers: list[ReturnDiscretizer] = [self.discretizer] * num_assets

        self._version = 0
        self._cache: dict = {}
        self._tensors: list[np.ndarray] = self._initialize_tensors()
        self._canonical_center: int | None = None
        self.fit_info: dict = {}

        logger.info(
            "mps_initialized",
            num_assets=num_assets,
            physical_dim=physical_dim,
            bond_dim=bond_dim,
        )

    # ------------------------------------------------------------------ tensors

    @property
    def tensors(self) -> list[np.ndarray]:
        """Site tensors. Assigning a new list invalidates cached environments.

        In-place edits of an individual tensor (``mps.tensors[i][...] = x``)
        must be followed by ``mps.invalidate_cache()``.
        """
        return self._tensors

    @tensors.setter
    def tensors(self, value: list[np.ndarray]) -> None:
        self._tensors = [np.asarray(t, dtype=self.dtype) for t in value]
        self.invalidate_cache()

    def invalidate_cache(self) -> None:
        """Drop cached environments and moments after the tensors changed."""
        self._version += 1
        self._cache = {}

    def _initialize_tensors(self) -> list[np.ndarray]:
        """Random non-negative tensors (a valid, if meaningless, distribution)."""
        tensors = []
        for i in range(self.num_assets):
            if i == 0:
                chi_left = 1
            else:
                chi_left = tensors[-1].shape[2]
            if i == self.num_assets - 1:
                chi_right = 1
            else:
                chi_right = min(chi_left * self.physical_dim, self.bond_dim)
            tensor = np.random.rand(chi_left, self.physical_dim, chi_right)
            tensors.append((tensor / tensor.sum()).astype(self.dtype))
        return tensors

    def copy(self) -> "MatrixProductState":
        """Create a deep copy of the MPS."""
        new_mps = MatrixProductState(
            num_assets=self.num_assets,
            physical_dim=self.physical_dim,
            bond_dim=self.bond_dim,
            discretizer=self.discretizer,
        )
        new_mps.tensors = [t.copy() for t in self._tensors]
        new_mps.site_discretizers = list(self.site_discretizers)
        new_mps._canonical_center = self._canonical_center
        new_mps.fit_info = dict(self.fit_info)
        return new_mps

    def get_bond_dimensions(self) -> list[int]:
        """Actual bond dimensions between sites."""
        return [self._tensors[i].shape[2] for i in range(self.num_assets - 1)]

    def total_parameters(self) -> int:
        """Total number of parameters in the MPS."""
        return sum(t.size for t in self._tensors)

    # ---------------------------------------------------------------- fitting

    def fit(
        self,
        returns: np.ndarray,
        method: str = "factor",
        num_factors: int | None = None,
        nodes_per_factor: int = 3,
    ) -> float:
        """
        Fit the MPS to historical returns.

        Args:
            returns: Array of shape (num_samples, num_assets).
            method: "factor" (default) or "svd"; see module docstring.
            num_factors: Number of factors for "factor" (default: the largest K
                with nodes_per_factor**K <= bond_dim).
            nodes_per_factor: Gauss-Hermite nodes per factor (>= 2).

        Returns:
            Mean negative log-likelihood of the (binned) data under the model.
        """
        returns = np.asarray(returns, dtype=self.dtype)
        if returns.ndim == 1:
            returns = returns.reshape(-1, 1)
        if returns.shape[0] == 0:
            raise ValueError("Returns array is empty (0 samples)")
        if returns.shape[1] != self.num_assets:
            raise ValueError(f"Returns have {returns.shape[1]} assets, expected {self.num_assets}")

        logger.info(
            "fitting_mps",
            num_samples=returns.shape[0],
            num_assets=self.num_assets,
            method=method,
        )

        if method == "factor":
            info = self._fit_factor(returns, num_factors, nodes_per_factor)
        elif method == "svd":
            info = self._fit_svd(returns)
        elif method == "dmrg":
            raise NotImplementedError(
                "method='dmrg' was removed: the previous implementation maximised an "
                "unnormalised likelihood (no log-partition term) with numerical "
                "gradients and was both ill-posed and unusably slow. Use 'factor'."
            )
        else:
            raise ValueError(f"Unknown fitting method: {method}")

        self.normalize()
        nll = self.negative_log_likelihood(returns)
        info["nll"] = nll
        self.fit_info = info
        logger.info("mps_fitted", method=method, nll=nll, bond_dims=self.get_bond_dimensions())
        return nll

    @staticmethod
    def _bin_probabilities(means: np.ndarray, sigma: float, edges: np.ndarray) -> np.ndarray:
        """Probability mass of N(mean, sigma^2) in each bin; tails go to edge bins.

        Args:
            means: shape (M,)
            edges: bin edges, shape (d+1,)
        Returns:
            shape (M, d), rows sum to 1.
        """
        sigma = max(float(sigma), 1e-12)
        cdf = ndtr((edges[None, :] - means[:, None]) / sigma)  # (M, d+1)
        probs = np.diff(cdf, axis=1)
        probs[:, 0] += cdf[:, 0]
        probs[:, -1] += 1.0 - cdf[:, -1]
        return np.clip(probs, 0.0, None)

    def _fit_factor(
        self, returns: np.ndarray, num_factors: int | None, nodes_per_factor: int
    ) -> dict:
        """K-factor Gaussian encoded exactly as a Gauss-Hermite mixture MPS."""
        num_samples, n = returns.shape
        q = int(nodes_per_factor)
        if q < 2:
            raise ValueError("nodes_per_factor must be >= 2")

        mean = returns.mean(axis=0)
        if num_samples > 1:
            cov = np.atleast_2d(np.cov(returns, rowvar=False))
        else:
            cov = np.zeros((n, n), dtype=self.dtype)

        d = self.physical_dim
        sigma = np.sqrt(np.clip(np.diag(cov), 0.0, None))
        sigma = np.maximum(sigma, 1e-8)

        # Per-asset grid: mean +/- GRID_SIGMAS standard deviations.
        site_grids = [
            ReturnDiscretizer(
                num_bins=d,
                return_min=float(mean[i] - self.GRID_SIGMAS * sigma[i]),
                return_max=float(mean[i] + self.GRID_SIGMAS * sigma[i]),
            )
            for i in range(n)
        ]
        bin_width = np.array([g.bin_width for g in site_grids])

        # Every mixture component must be at least about one bin wide, or the
        # binned distribution is a set of spikes and its moments drift. Reserve
        # that much variance for the idiosyncratic term before extracting factors.
        floor_frac = max((2.0 * self.GRID_SIGMAS / d) ** 2, 0.01)
        floor = floor_frac * sigma**2
        reduced = cov - np.diag(floor)

        evals, evecs = np.linalg.eigh(reduced)
        order = np.argsort(evals)[::-1]
        evals = np.clip(evals[order], 0.0, None)
        evecs = evecs[:, order]
        usable = int(np.sum(evals > 1e-18 * max(evals[0], 1e-300)))

        if num_factors is None:
            k = int(np.floor(np.log(max(self.bond_dim, 1)) / np.log(q) + 1e-9))
        else:
            k = int(num_factors)
        k = max(0, min(k, n, usable))
        if q**k > self.bond_dim:
            raise ValueError(
                f"{q}**{k} = {q**k} mixture components exceed bond_dim={self.bond_dim}"
            )

        loadings = evecs[:, :k] * np.sqrt(evals[:k])  # (n, k)
        idio = np.maximum(np.diag(cov) - (loadings**2).sum(axis=1), 0.5 * floor)

        # Binning to bin centres adds w^2/12 to each marginal variance
        # (Sheppard's correction); the floor above guarantees the component is
        # wide enough for that approximation to hold, so compensate exactly.
        idio_eff = np.maximum(idio - bin_width**2 / 12.0, 0.25 * idio)

        # Gauss-Hermite nodes for N(0,1), tensor product over K factors
        x, w = hermegauss(q)
        w = w / w.sum()
        if k == 0:
            nodes = np.zeros((1, 0))
            weights = np.ones(1)
        else:
            grids = np.meshgrid(*([x] * k), indexing="ij")
            nodes = np.stack([g.ravel() for g in grids], axis=1)  # (M, k)
            wgrids = np.meshgrid(*([w] * k), indexing="ij")
            weights = np.prod(np.stack([g.ravel() for g in wgrids], axis=1), axis=1)
        m = len(weights)

        tensors = []
        for i in range(n):
            cond_mean = mean[i] + nodes @ loadings[i]  # (M,)
            probs = self._bin_probabilities(
                cond_mean, np.sqrt(idio_eff[i]), site_grids[i].bin_edges
            )  # (M, d)
            if n == 1:
                a = (weights[:, None] * probs).sum(axis=0).reshape(1, d, 1)
            elif i == 0:
                a = (weights[:, None] * probs).T.reshape(1, d, m)
            elif i == n - 1:
                a = probs.reshape(m, d, 1)
            else:
                a = np.zeros((m, d, m), dtype=self.dtype)
                a[np.arange(m), :, np.arange(m)] = probs
            tensors.append(np.ascontiguousarray(a, dtype=self.dtype))

        self.tensors = tensors
        self.site_discretizers = site_grids
        self._canonical_center = None
        total_var = float(np.trace(cov))
        return {
            "method": "factor",
            "num_factors": k,
            "nodes_per_factor": q,
            "mixture_components": m,
            "explained_variance": float(evals[:k].sum() / total_var) if total_var > 0 else 1.0,
            "idiosyncratic_floor_fraction": floor_frac,
            "mean": mean,
            "sample_covariance": cov,
            "model_covariance": loadings @ loadings.T + np.diag(idio),
            "truncation_error": 0.0,
        }

    def _fit_svd(self, returns: np.ndarray) -> dict:
        """Exact tensor-train of the binned empirical measure, SVD-truncated."""
        num_samples, n = returns.shape
        d = self.physical_dim
        idx = np.stack(
            [self.discretizer.discretize(returns[:, i]) for i in range(n)], axis=1
        )  # (S, N)

        tensors = []
        state = np.full((1, num_samples), 1.0 / num_samples, dtype=self.dtype)  # (chi, S)
        discarded = 0.0
        total = None
        for i in range(n - 1):
            chi_left = state.shape[0]
            b = np.zeros((chi_left, d, num_samples), dtype=self.dtype)
            b[:, idx[:, i], np.arange(num_samples)] = state
            u, s, vh = svd(b.reshape(chi_left * d, num_samples), full_matrices=False)
            if total is None:
                total = float(np.sum(s**2))
            k = int(min(self.bond_dim, len(s)))
            discarded += float(np.sum(s[k:] ** 2))
            tensors.append(u[:, :k].reshape(chi_left, d, k))
            state = s[:k, None] * vh[:k]

        onehot = np.zeros((num_samples, d), dtype=self.dtype)
        onehot[np.arange(num_samples), idx[:, n - 1]] = 1.0
        last = (state @ onehot).reshape(state.shape[0], d, 1)
        tensors.append(last)

        self.tensors = tensors
        self.site_discretizers = [self.discretizer] * n
        self._canonical_center = n - 1
        rel_err = float(np.sqrt(discarded / total)) if total else 0.0
        if rel_err > 0.1:
            logger.warning(
                "svd_fit_heavy_truncation",
                relative_error=rel_err,
                bond_dim=self.bond_dim,
                num_samples=num_samples,
            )
        return {
            "method": "svd",
            "truncation_error": rel_err,
            "exact": discarded == 0.0,
        }

    # ----------------------------------------------------------- environments

    def _envs(self) -> tuple[list, list, list, list]:
        """Cached transfer matrices and left/right environments.

        Returns (T, L, R, Z) where T[i] = sum_r A[i]_r, L[i] is the row vector
        contracting sites < i, R[i] the column vector contracting sites > i
        (each rescaled to unit max-abs for stability) and
        Z[i] = L[i] T[i] R[i] the mass in that scaling.
        """
        if "envs" in self._cache:
            return self._cache["envs"]
        n = self.num_assets
        t = [a.sum(axis=1) for a in self._tensors]
        left: list = [None] * n
        right: list = [None] * n
        left[0] = np.ones(self._tensors[0].shape[0], dtype=self.dtype)
        for i in range(1, n):
            v = left[i - 1] @ t[i - 1]
            left[i] = v / (np.abs(v).max() or 1.0)
        right[n - 1] = np.ones(self._tensors[-1].shape[2], dtype=self.dtype)
        for i in range(n - 2, -1, -1):
            v = t[i + 1] @ right[i + 1]
            right[i] = v / (np.abs(v).max() or 1.0)
        z = [float(left[i] @ t[i] @ right[i]) for i in range(n)]
        envs = (t, left, right, z)
        self._cache["envs"] = envs
        return envs

    def _moment_ops(self) -> tuple[list, list]:
        """Cached first- and second-moment site operators sum_r c_r^p A[i]_r."""
        if "moments" in self._cache:
            return self._cache["moments"]
        m1, m2 = [], []
        for a, g in zip(self._tensors, self.site_discretizers, strict=True):
            c = g.bin_centers
            m1.append(np.einsum("arb,r->ab", a, c))
            m2.append(np.einsum("arb,r->ab", a, c**2))
        self._cache["moments"] = (m1, m2)
        return m1, m2

    def _compute_norm(self) -> float:
        """Total mass Z = sum over all configurations of the contraction."""
        v = np.ones(self._tensors[0].shape[0], dtype=self.dtype)
        for a in self._tensors:
            v = v @ a.sum(axis=1)
        return float(v.sum())

    def normalize(self) -> None:
        """Rescale the tensors so the total mass is exactly 1."""
        z = self._compute_norm()
        if z > 0 and np.isfinite(z):
            factor = z ** (1.0 / self.num_assets)
            self._tensors = [t / factor for t in self._tensors]
            self.invalidate_cache()
        else:
            logger.warning("mps_normalize_skipped", mass=z)

    # ------------------------------------------------------------- statistics

    def marginal(self, asset_idx: int) -> np.ndarray:
        """Marginal distribution P(r_i) over the bins, shape (d,)."""
        t, left, right, z = self._envs()
        m = np.einsum("a,arb,b->r", left[asset_idx], self._tensors[asset_idx], right[asset_idx])
        m = m / (z[asset_idx] if z[asset_idx] != 0 else _TINY)
        if np.any(m < 0):
            neg = float(-m[m < 0].sum())
            if neg > 1e-6:
                logger.debug("marginal_negative_mass_clipped", asset=asset_idx, mass=neg)
            m = np.clip(m, 0.0, None)
        s = m.sum()
        return m / s if s > 0 else np.full(self.physical_dim, 1.0 / self.physical_dim)

    def mean_vector(self) -> np.ndarray:
        """E[r_i] for every asset, shape (N,)."""
        if "mean" in self._cache:
            return self._cache["mean"]
        t, left, right, z = self._envs()
        m1, _ = self._moment_ops()
        mean = np.array(
            [float(left[i] @ m1[i] @ right[i]) / (z[i] or _TINY) for i in range(self.num_assets)]
        )
        self._cache["mean"] = mean
        return mean

    def expected_return(self, weights: np.ndarray) -> float:
        """Expected portfolio return w . E[r]."""
        weights = np.asarray(weights, dtype=self.dtype)
        return float(weights @ self.mean_vector())

    def two_site_marginal(self, asset_i: int, asset_j: int) -> np.ndarray:
        """Joint distribution P(r_i, r_j), shape (d, d)."""
        if asset_i > asset_j:
            return self.two_site_marginal(asset_j, asset_i).T
        if asset_i == asset_j:
            return np.diag(self.marginal(asset_i))

        t, left, right, _ = self._envs()
        mid = np.eye(self._tensors[asset_i].shape[2], dtype=self.dtype)
        for k in range(asset_i + 1, asset_j):
            mid = mid @ t[k]
            mid = mid / (np.abs(mid).max() or 1.0)
        joint = np.einsum(
            "a,arb,bc,csd,d->rs",
            left[asset_i],
            self._tensors[asset_i],
            mid,
            self._tensors[asset_j],
            right[asset_j],
            optimize=True,
        )
        joint = np.clip(joint, 0.0, None)
        s = joint.sum()
        return joint / s if s > 0 else np.full_like(joint, 1.0 / joint.size)

    def covariance_matrix(self) -> np.ndarray:
        """
        Covariance of returns under the MPS, shape (N, N).

        E[r_i r_j] is obtained by contracting the moment operator at sites i and
        j and the transfer matrices in between, in O(N^2 chi^2) overall. The
        result is symmetric; if truncation produced a slightly indefinite
        matrix it is projected onto the PSD cone.
        """
        if "cov" in self._cache:
            return self._cache["cov"]
        n = self.num_assets
        t, left, right, z = self._envs()
        m1, m2 = self._moment_ops()
        mean = self.mean_vector()

        second = np.zeros((n, n), dtype=self.dtype)
        for i in range(n):
            second[i, i] = float(left[i] @ m2[i] @ right[i]) / (z[i] or _TINY)
            num = left[i] @ m1[i]
            den = left[i] @ t[i]
            for j in range(i + 1, n):
                val = float(num @ m1[j] @ right[j]) / (float(den @ t[j] @ right[j]) or _TINY)
                second[i, j] = second[j, i] = val
                num = num @ t[j]
                den = den @ t[j]
                scale = np.abs(den).max() or 1.0
                num = num / scale
                den = den / scale

        cov = second - np.outer(mean, mean)
        cov = 0.5 * (cov + cov.T)
        evals, evecs = np.linalg.eigh(cov)
        if evals.min() < -1e-12 * max(abs(evals).max(), 1e-30):
            logger.warning("covariance_not_psd_projected", min_eigenvalue=float(evals.min()))
            cov = (evecs * np.clip(evals, 0.0, None)) @ evecs.T
            cov = 0.5 * (cov + cov.T)
        self._cache["cov"] = cov
        return cov

    def variance(self, weights: np.ndarray) -> float:
        """Portfolio variance w^T Cov w (non-negative)."""
        weights = np.asarray(weights, dtype=self.dtype)
        if not np.all(np.isfinite(weights)):
            raise ValueError("Weights contain NaN or Inf values")
        if len(weights) != self.num_assets:
            raise ValueError(f"Expected {self.num_assets} weights, got {len(weights)}")
        return max(float(weights @ self.covariance_matrix() @ weights), 0.0)

    # --------------------------------------------------------- probabilities

    def _discretize_rows(self, returns: np.ndarray) -> np.ndarray:
        """Bin indices of shape (S, N) using each site's own grid."""
        return np.stack(
            [g.discretize(returns[:, i]) for i, g in enumerate(self.site_discretizers)], axis=1
        )

    def _contract_configurations(self, indices: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Unnormalised P for each row of bin indices, as (mantissa, log-scale)."""
        s = indices.shape[0]
        v = np.ones((s, self._tensors[0].shape[0]), dtype=self.dtype)
        logscale = np.zeros(s, dtype=self.dtype)
        for i, a in enumerate(self._tensors):
            v = np.einsum("sa,asb->sb", v, a[:, indices[:, i], :])
            sc = np.abs(v).max(axis=1)
            sc[sc == 0] = 1.0
            v = v / sc[:, None]
            logscale += np.log(sc)
        return v[:, 0], logscale

    def get_probability(self, returns: np.ndarray) -> float:
        """Probability of one return configuration (clipped at 0 if truncated)."""
        returns = np.asarray(returns, dtype=self.dtype).reshape(1, -1)
        idx = self._discretize_rows(returns)
        mant, logscale = self._contract_configurations(idx)
        z = self._cache.get("Z")
        if z is None:
            z = self._compute_norm()
            self._cache["Z"] = z
        p = float(mant[0] * np.exp(logscale[0])) / (z or _TINY)
        return max(p, 0.0)

    def negative_log_likelihood(self, returns: np.ndarray) -> float:
        """Mean -log P over the rows of ``returns`` (binned)."""
        returns = np.asarray(returns, dtype=self.dtype)
        if returns.ndim == 1:
            returns = returns.reshape(-1, 1)
        idx = self._discretize_rows(returns)
        mant, logscale = self._contract_configurations(idx)
        z = self._compute_norm()
        logp = np.log(np.clip(mant, 1e-300, None)) + logscale - np.log(z if z > 0 else _TINY)
        return float(-np.mean(logp))

    def sample(self, num_samples: int = 1, rng: np.random.Generator | None = None) -> np.ndarray:
        """
        Ancestral sampling, vectorised over samples: O(N (chi^2 + d chi) M).

        Returns bin centres, shape (num_samples, num_assets).
        """
        t, left, right, _ = self._envs()
        d = self.physical_dim
        m = int(num_samples)
        v = np.ones((m, self._tensors[0].shape[0]), dtype=self.dtype)
        out = np.zeros((m, self.num_assets), dtype=self.dtype)

        for i, a in enumerate(self._tensors):
            probs = np.einsum("ma,arb,b->mr", v, a, right[i], optimize=True)
            probs = np.clip(probs, 0.0, None)
            tot = probs.sum(axis=1, keepdims=True)
            bad = tot[:, 0] <= 0
            if bad.any():
                probs[bad] = 1.0 / d
                tot[bad] = 1.0
            probs = probs / tot
            u = rng.random(m) if rng is not None else np.random.random(m)
            cdf = np.cumsum(probs, axis=1)
            k = np.minimum((cdf < u[:, None]).sum(axis=1), d - 1)
            out[:, i] = self.site_discretizers[i].bin_centers[k]
            v = np.einsum("ma,amb->mb", v, a[:, k, :])
            sc = np.abs(v).max(axis=1, keepdims=True)
            sc[sc == 0] = 1.0
            v = v / sc
        return out

    def cvar(
        self, weights: np.ndarray, confidence: float = 0.95, num_samples: int = 10000
    ) -> float:
        """Conditional Value at Risk of the portfolio (positive = loss), by sampling."""
        if not 0.5 <= confidence <= 0.999:
            raise ValueError(f"Confidence must be between 0.5 and 0.999, got {confidence}")
        weights = np.asarray(weights, dtype=self.dtype)
        if not np.all(np.isfinite(weights)):
            raise ValueError("Weights contain NaN or Inf values")
        if len(weights) != self.num_assets:
            raise ValueError(f"Expected {self.num_assets} weights, got {len(weights)}")

        samples = self.sample(num_samples)
        portfolio_returns = np.sort(samples @ weights)
        tail_count = max(1, int(np.ceil((1 - confidence) * num_samples)))
        cvar_value = -float(np.mean(portfolio_returns[:tail_count]))
        if not np.isfinite(cvar_value):
            logger.warning("CVaR computation returned non-finite value")
            return 0.05
        return cvar_value

    # --------------------------------------------------------- canonical forms

    def left_canonicalize(self, to_site: int | None = None) -> None:
        """Make tensors 0..to_site-1 left-isometric (QR sweep)."""
        if to_site is None:
            to_site = self.num_assets - 1
        for i in range(to_site):
            chi_left, d, chi_right = self._tensors[i].shape
            q, r = np.linalg.qr(self._tensors[i].reshape(chi_left * d, chi_right))
            self._tensors[i] = q.reshape(chi_left, d, q.shape[1])
            self._tensors[i + 1] = np.einsum("ij,jkl->ikl", r, self._tensors[i + 1])
        self._canonical_center = to_site
        self.invalidate_cache()

    def right_canonicalize(self, to_site: int | None = None) -> None:
        """Make tensors to_site+1..N-1 right-isometric (RQ sweep)."""
        if to_site is None:
            to_site = 0
        for i in range(self.num_assets - 1, to_site, -1):
            chi_left, d, chi_right = self._tensors[i].shape
            q, r = np.linalg.qr(self._tensors[i].reshape(chi_left, d * chi_right).T)
            q, r = q.T, r.T
            self._tensors[i] = q.reshape(q.shape[0], d, chi_right)
            self._tensors[i - 1] = np.einsum("ijk,kl->ijl", self._tensors[i - 1], r)
        self._canonical_center = to_site
        self.invalidate_cache()

    def truncate(self, new_bond_dim: int) -> float:
        """
        Truncate every bond to ``new_bond_dim`` by SVD in mixed-canonical form.

        Returns the sum of discarded squared singular values, which is the exact
        Frobenius-norm error because the sweep keeps the rest of the chain
        isometric.
        """
        if new_bond_dim >= max(self.get_bond_dimensions(), default=0):
            return 0.0
        self.right_canonicalize(to_site=0)
        total_error = 0.0
        for i in range(self.num_assets - 1):
            chi_left, d, chi_right = self._tensors[i].shape
            if chi_right <= new_bond_dim:
                # move the centre one site to the right without truncating
                q, r = np.linalg.qr(self._tensors[i].reshape(chi_left * d, chi_right))
                self._tensors[i] = q.reshape(chi_left, d, q.shape[1])
                self._tensors[i + 1] = np.einsum("ij,jkl->ikl", r, self._tensors[i + 1])
                continue
            u, s, vh = svd(self._tensors[i].reshape(chi_left * d, chi_right), full_matrices=False)
            k = min(new_bond_dim, len(s))
            total_error += float(np.sum(s[k:] ** 2))
            self._tensors[i] = u[:, :k].reshape(chi_left, d, k)
            self._tensors[i + 1] = np.einsum(
                "ij,jkl->ikl", s[:k, None] * vh[:k], self._tensors[i + 1]
            )
        self._canonical_center = self.num_assets - 1
        self.bond_dim = new_bond_dim
        self.invalidate_cache()
        return total_error
