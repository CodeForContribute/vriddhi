"""
Sync API routes.

Endpoints for syncing portfolio data with external sources:
- Trigger sync operations
- Check sync status and progress
- Get sync results and history
"""

from typing import Optional
from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from tensor_portfolio.api.routes.auth import get_current_user
from tensor_portfolio.api.dependencies import get_db
from tensor_portfolio.api.schemas.sync import (
    SyncHistoryItem,
    SyncHistoryResponse,
    SyncProgressResponse,
    SyncResultResponse,
    SyncStatus,
    SyncStatusResponse,
    SyncTriggerRequest,
    SyncType,
)
from tensor_portfolio.services.sync_service import SyncService
from tensor_portfolio.data.models import Portfolio

logger = structlog.get_logger(__name__)
router = APIRouter()

# Sync service instances keyed by database session
# Note: In a production system, this would use proper dependency injection


async def get_sync_service(db: AsyncSession = Depends(get_db)) -> SyncService:
    """Get a sync service instance with database session."""
    return SyncService(db=db)


async def verify_portfolio_ownership(
    portfolio_id: str,
    user_id: str,
    db: AsyncSession,
) -> Portfolio:
    """
    Verify that the user owns the portfolio.

    Args:
        portfolio_id: The portfolio ID
        user_id: The user ID
        db: Database session

    Returns:
        Portfolio if ownership verified

    Raises:
        HTTPException: If portfolio not found or user doesn't own it
    """
    try:
        portfolio_uuid = UUID(portfolio_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid portfolio ID format",
        )

    result = await db.execute(
        select(Portfolio).where(Portfolio.id == portfolio_uuid)
    )
    portfolio = result.scalar_one_or_none()

    if not portfolio:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Portfolio not found",
        )

    if str(portfolio.user_id) != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to access this portfolio",
        )

    return portfolio


@router.post(
    "/trigger",
    response_model=SyncProgressResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Trigger portfolio sync",
    description="Trigger a sync operation to fetch latest prices and update valuations.",
)
async def trigger_sync(
    request: SyncTriggerRequest,
    current_user: dict = Depends(get_current_user),
    sync_service: SyncService = Depends(get_sync_service),
    db: AsyncSession = Depends(get_db),
):
    """
    Trigger a sync operation for a portfolio.

    This endpoint initiates a background sync that:
    1. Fetches latest prices from market data sources
    2. Updates portfolio valuations
    3. Calculates unrealized gains/losses
    4. Syncs corporate actions (if full sync)

    The sync runs asynchronously. Use the status endpoint to check progress.

    Args:
        request: Sync trigger request with portfolio_id and sync options
        current_user: The authenticated user

    Returns:
        SyncProgressResponse with sync_id to track the operation
    """
    logger.info(
        "sync_trigger_requested",
        portfolio_id=request.portfolio_id,
        sync_type=request.sync_type.value,
        user_id=current_user.get("user_id"),
    )

    # Verify user owns the portfolio
    await verify_portfolio_ownership(
        request.portfolio_id,
        current_user.get("user_id"),
        db,
    )

    progress = await sync_service.trigger_sync(
        portfolio_id=request.portfolio_id,
        sync_type=request.sync_type,
        force_refresh=request.force_refresh,
        user_id=current_user.get("user_id"),
    )

    return progress


@router.get(
    "/status/{portfolio_id}",
    response_model=SyncStatusResponse,
    summary="Get sync status",
    description="Get the current sync status for a portfolio.",
)
async def get_sync_status(
    portfolio_id: str,
    current_user: dict = Depends(get_current_user),
    sync_service: SyncService = Depends(get_sync_service),
    db: AsyncSession = Depends(get_db),
):
    """
    Get the sync status for a portfolio.

    Returns information about:
    - Last sync time and status
    - Current sync progress (if in progress)
    - Quick summary of portfolio value

    Args:
        portfolio_id: The portfolio ID
        current_user: The authenticated user

    Returns:
        SyncStatusResponse with status details
    """
    logger.debug(
        "sync_status_requested",
        portfolio_id=portfolio_id,
        user_id=current_user.get("user_id"),
    )

    # Verify user owns the portfolio
    await verify_portfolio_ownership(
        portfolio_id,
        current_user.get("user_id"),
        db,
    )

    sync_status = await sync_service.get_sync_status(portfolio_id)
    return sync_status


@router.get(
    "/progress/{portfolio_id}",
    response_model=Optional[SyncProgressResponse],
    summary="Get sync progress",
    description="Get the progress of an ongoing sync operation.",
)
async def get_sync_progress(
    portfolio_id: str,
    current_user: dict = Depends(get_current_user),
    sync_service: SyncService = Depends(get_sync_service),
):
    """
    Get the progress of an ongoing sync.

    Returns detailed progress information if a sync is in progress,
    or None if no sync is currently running.

    Args:
        portfolio_id: The portfolio ID
        current_user: The authenticated user

    Returns:
        SyncProgressResponse or None
    """
    progress = await sync_service.get_sync_progress(portfolio_id)
    return progress


@router.get(
    "/result/{sync_id}",
    response_model=SyncResultResponse,
    summary="Get sync result",
    description="Get the detailed result of a completed sync operation.",
)
async def get_sync_result(
    sync_id: str,
    current_user: dict = Depends(get_current_user),
    sync_service: SyncService = Depends(get_sync_service),
):
    """
    Get the result of a specific sync operation.

    Returns detailed results including:
    - Price sync results for each security
    - Updated valuations for each holding
    - Corporate actions found
    - Any errors encountered

    Args:
        sync_id: The sync operation ID
        current_user: The authenticated user

    Returns:
        SyncResultResponse with full sync details
    """
    result = await sync_service.get_sync_result(sync_id)

    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Sync result not found",
        )

    return result


@router.get(
    "/history/{portfolio_id}",
    response_model=SyncHistoryResponse,
    summary="Get sync history",
    description="Get the sync history for a portfolio.",
)
async def get_sync_history(
    portfolio_id: str,
    limit: int = Query(default=10, ge=1, le=100),
    current_user: dict = Depends(get_current_user),
    sync_service: SyncService = Depends(get_sync_service),
):
    """
    Get sync history for a portfolio.

    Returns a list of past sync operations with summary information.

    Args:
        portfolio_id: The portfolio ID
        limit: Maximum number of history items to return
        current_user: The authenticated user

    Returns:
        SyncHistoryResponse with list of past syncs
    """
    history = await sync_service.get_sync_history(portfolio_id, limit)

    return SyncHistoryResponse(
        portfolio_id=portfolio_id,
        history=history,
        total_count=len(history),
    )


@router.post(
    "/quick/{portfolio_id}",
    response_model=SyncResultResponse,
    summary="Quick sync (prices only)",
    description="Perform a quick sync that only updates prices.",
)
async def quick_sync(
    portfolio_id: str,
    current_user: dict = Depends(get_current_user),
    sync_service: SyncService = Depends(get_sync_service),
    db: AsyncSession = Depends(get_db),
):
    """
    Perform a quick sync that only updates prices.

    This is a synchronous operation that waits for completion.
    Useful for getting immediate price updates.

    Args:
        portfolio_id: The portfolio ID
        current_user: The authenticated user

    Returns:
        SyncResultResponse with price sync results
    """
    # Verify user owns the portfolio
    await verify_portfolio_ownership(
        portfolio_id,
        current_user.get("user_id"),
        db,
    )

    logger.info(
        "quick_sync_requested",
        portfolio_id=portfolio_id,
        user_id=current_user.get("user_id"),
    )

    # Trigger price-only sync and wait for completion
    progress = await sync_service.trigger_sync(
        portfolio_id=portfolio_id,
        sync_type=SyncType.PRICES,
        force_refresh=True,
        user_id=current_user.get("user_id"),
    )

    # Wait for sync to complete (with timeout)
    import asyncio
    max_wait = 30  # seconds
    waited = 0
    while waited < max_wait:
        result = await sync_service.get_sync_result(progress.sync_id)
        if result and result.status in [SyncStatus.COMPLETED, SyncStatus.FAILED]:
            return result
        await asyncio.sleep(0.5)
        waited += 0.5

    # Timeout - return current state
    result = await sync_service.get_sync_result(progress.sync_id)
    if result:
        return result

    raise HTTPException(
        status_code=status.HTTP_504_GATEWAY_TIMEOUT,
        detail="Sync operation timed out",
    )


@router.post(
    "/full/{portfolio_id}",
    response_model=SyncProgressResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Full sync",
    description="Perform a full sync including prices, valuations, and corporate actions.",
)
async def full_sync(
    portfolio_id: str,
    force: bool = Query(default=False, description="Force refresh even if recently synced"),
    current_user: dict = Depends(get_current_user),
    sync_service: SyncService = Depends(get_sync_service),
    db: AsyncSession = Depends(get_db),
):
    """
    Trigger a full sync operation.

    Equivalent to calling trigger_sync with sync_type=FULL.

    Args:
        portfolio_id: The portfolio ID
        force: Force refresh even if recently synced
        current_user: The authenticated user

    Returns:
        SyncProgressResponse with sync_id to track the operation
    """
    # Verify user owns the portfolio
    await verify_portfolio_ownership(
        portfolio_id,
        current_user.get("user_id"),
        db,
    )

    logger.info(
        "full_sync_requested",
        portfolio_id=portfolio_id,
        force=force,
        user_id=current_user.get("user_id"),
    )

    progress = await sync_service.trigger_sync(
        portfolio_id=portfolio_id,
        sync_type=SyncType.FULL,
        force_refresh=force,
        user_id=current_user.get("user_id"),
    )

    return progress
