"""
Tensor Network Core for Portfolio Optimization.

This module contains the Matrix Product State (MPS) and Matrix Product Operator (MPO)
implementations for modeling joint return distributions and portfolio constraints.
"""

from tensor_portfolio.core.mps import MatrixProductState
from tensor_portfolio.core.mpo import MatrixProductOperator
from tensor_portfolio.core.dmrg_optimizer import DMRGOptimizer, OptimizationResult
from tensor_portfolio.core.discretization import ReturnDiscretizer
from tensor_portfolio.core.contraction import (
    compute_portfolio_distribution,
    contract_mps_mps,
)

__all__ = [
    "MatrixProductState",
    "MatrixProductOperator",
    "DMRGOptimizer",
    "OptimizationResult",
    "ReturnDiscretizer",
    "compute_portfolio_distribution",
    "contract_mps_mps",
]
