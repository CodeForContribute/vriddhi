"""
Tensor Network Core for Portfolio Optimization.

This module contains the Matrix Product State (MPS) and Matrix Product Operator (MPO)
implementations for modeling joint return distributions and portfolio constraints.
"""

from vriddhi.core.contraction import compute_portfolio_distribution, contract_mps_mps
from vriddhi.core.discretization import ReturnDiscretizer
from vriddhi.core.dmrg_optimizer import DMRGOptimizer, OptimizationResult
from vriddhi.core.mpo import MatrixProductOperator
from vriddhi.core.mps import MatrixProductState

__all__ = [
    "MatrixProductState",
    "MatrixProductOperator",
    "DMRGOptimizer",
    "OptimizationResult",
    "ReturnDiscretizer",
    "compute_portfolio_distribution",
    "contract_mps_mps",
]
