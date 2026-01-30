"""
Smallcase Gateway Integration Service.

Provides OAuth-like broker connection flow for 17+ Indian brokers including:
Groww, Zerodha, Upstox, Angel One, HDFC Securities, ICICI Direct, and more.

Documentation: https://developers.gateway.smallcase.com/docs
"""

import time
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

import httpx
import jwt
import structlog

from tensor_portfolio.config import settings

logger = structlog.get_logger(__name__)


class SmallcaseGatewayError(Exception):
    """Custom exception for Smallcase Gateway errors."""

    def __init__(self, message: str, status_code: int = None, response_data: dict = None):
        self.message = message
        self.status_code = status_code
        self.response_data = response_data
        super().__init__(self.message)


class SmallcaseGateway:
    """
    Smallcase Gateway client for broker integrations.

    Supports:
    - Broker account connection via OAuth-like flow
    - Holdings import from connected brokers
    - Multi-broker support (Groww, Zerodha, Upstox, etc.)

    Flow:
    1. Create transaction (backend) -> get transactionId
    2. Frontend triggers SDK with transactionId
    3. User authenticates with broker
    4. Callback with smallcaseAuthToken
    5. Use token to fetch holdings
    """

    BASE_URL = "https://gatewayapi.smallcase.com/v1"

    # Supported brokers
    SUPPORTED_BROKERS = {
        "groww": "Groww",
        "kite": "Zerodha",
        "upstox": "Upstox",
        "angelbroking": "Angel One",
        "hdfc": "HDFC Securities",
        "icici": "ICICI Direct",
        "iifl": "IIFL Securities",
        "kotak": "Kotak Securities",
        "axis": "Axis Securities",
        "fivepaisa": "5Paisa",
        "aliceblue": "Alice Blue",
        "dhan": "Dhan",
        "edelweiss": "Nuvama (Edelweiss)",
        "fisdom": "Fisdom",
        "fundzbazar": "FundzBazar",
        "motilal": "Motilal Oswal",
        "sbi": "SBI Securities",
        "trustline": "Trustline",
    }

    def __init__(
        self,
        gateway_name: str = None,
        gateway_secret: str = None,
        jwt_secret: str = None,
    ):
        """
        Initialize Smallcase Gateway client.

        Args:
            gateway_name: Your unique gateway identifier (from Smallcase)
            gateway_secret: API secret for authentication
            jwt_secret: Secret for signing JWTs
        """
        self.gateway_name = gateway_name or settings.smallcase.gateway_name
        self.gateway_secret = gateway_secret or settings.smallcase.gateway_secret
        self.jwt_secret = jwt_secret or settings.smallcase.jwt_secret

        if not all([self.gateway_name, self.gateway_secret, self.jwt_secret]):
            logger.warning(
                "smallcase_not_configured",
                message="Smallcase Gateway credentials not configured",
            )

        self.client = httpx.AsyncClient(
            base_url=f"{self.BASE_URL}/{self.gateway_name}",
            timeout=30.0,
        )

    def _get_headers(self, auth_token: str = None) -> dict:
        """Get headers for API requests."""
        token = auth_token or self._create_guest_token()
        return {
            "x-gateway-secret": self.gateway_secret,
            "x-gateway-authtoken": token,
            "Content-Type": "application/json",
        }

    def _create_guest_token(self) -> str:
        """Create a guest JWT token for unauthenticated users."""
        payload = {
            "guest": True,
            "iat": int(time.time()),
        }
        return jwt.encode(payload, self.jwt_secret, algorithm="HS256")

    def _create_user_token(self, smallcase_auth_id: str) -> str:
        """
        Create a user JWT token for authenticated users.

        Args:
            smallcase_auth_id: Unique identifier from broker connection
        """
        payload = {
            "smallcaseAuthId": smallcase_auth_id,
            "iat": int(time.time()),
        }
        return jwt.encode(payload, self.jwt_secret, algorithm="HS256")

    async def _request(
        self,
        method: str,
        endpoint: str,
        auth_token: str = None,
        json_data: dict = None,
        params: dict = None,
    ) -> dict:
        """
        Make authenticated API request.

        Args:
            method: HTTP method
            endpoint: API endpoint path
            auth_token: User's auth token (optional, uses guest if not provided)
            json_data: Request body
            params: Query parameters

        Returns:
            Parsed JSON response

        Raises:
            SmallcaseGatewayError: If API request fails
        """
        headers = self._get_headers(auth_token)
        url = f"/engine{endpoint}"

        try:
            logger.debug("smallcase_request", method=method, endpoint=endpoint)

            if method.upper() == "GET":
                response = await self.client.get(url, headers=headers, params=params)
            elif method.upper() == "POST":
                response = await self.client.post(url, headers=headers, json=json_data)
            else:
                raise ValueError(f"Unsupported method: {method}")

            data = response.json()

            if response.status_code == 200 and data.get("success"):
                return data
            else:
                error_msg = data.get("errors", [{}])[0].get("message", "Unknown error")
                raise SmallcaseGatewayError(
                    error_msg,
                    status_code=response.status_code,
                    response_data=data,
                )

        except httpx.RequestError as e:
            raise SmallcaseGatewayError(f"Request failed: {str(e)}")

    async def create_connect_transaction(
        self,
        user_id: str,
        broker: str = None,
    ) -> dict:
        """
        Create a transaction for broker connection.

        Args:
            user_id: Your app's user ID
            broker: Optional specific broker to connect (e.g., 'groww')

        Returns:
            dict with transactionId for frontend SDK
        """
        payload = {
            "intent": "CONNECT",
        }

        if broker:
            if broker not in self.SUPPORTED_BROKERS:
                raise ValueError(f"Unsupported broker: {broker}")
            payload["broker"] = broker

        response = await self._request(
            "POST",
            "/transaction/connect",
            json_data=payload,
        )

        logger.info(
            "connect_transaction_created",
            user_id=user_id,
            transaction_id=response.get("data", {}).get("transactionId"),
        )

        return {
            "transaction_id": response["data"]["transactionId"],
            "expires_at": datetime.utcnow() + timedelta(minutes=5),
        }

    async def create_holdings_import_transaction(
        self,
        auth_token: str,
    ) -> dict:
        """
        Create a transaction for holdings import.

        Args:
            auth_token: User's smallcaseAuthToken from broker connection

        Returns:
            dict with transactionId for frontend SDK
        """
        response = await self._request(
            "POST",
            "/transaction/holdings-import",
            auth_token=auth_token,
            json_data={"intent": "HOLDINGS_IMPORT"},
        )

        return {
            "transaction_id": response["data"]["transactionId"],
            "expires_at": datetime.utcnow() + timedelta(minutes=5),
        }

    async def fetch_holdings(
        self,
        auth_token: str,
        include_mf: bool = False,
    ) -> dict:
        """
        Fetch user's holdings from connected broker.

        Args:
            auth_token: User's smallcaseAuthToken
            include_mf: Include mutual fund holdings

        Returns:
            Holdings data from broker
        """
        params = {}
        if include_mf:
            params["mfHoldings"] = "true"

        response = await self._request(
            "GET",
            "/user/holdings",
            auth_token=auth_token,
            params=params,
        )

        holdings = response.get("data", {})

        logger.info(
            "holdings_fetched",
            securities_count=len(holdings.get("securities", [])),
        )

        return holdings

    async def fetch_funds(self, auth_token: str) -> dict:
        """
        Fetch user's available funds from broker.

        Args:
            auth_token: User's smallcaseAuthToken

        Returns:
            Funds data (available cash, margin, etc.)
        """
        response = await self._request(
            "GET",
            "/user/funds",
            auth_token=auth_token,
        )

        return response.get("data", {})

    def get_sdk_config(self) -> dict:
        """
        Get configuration for frontend SDK initialization.

        Returns:
            Config dict for scDK initialization
        """
        return {
            "gateway": self.gateway_name,
            "sdk_url": "https://gateway.smallcase.com/scdk/2.0.0/scdk.js",
            "supported_brokers": self.SUPPORTED_BROKERS,
        }

    def parse_transaction_response(self, response: dict) -> dict:
        """
        Parse response from triggerTransaction callback.

        Args:
            response: Response from SDK triggerTransaction

        Returns:
            Parsed connection data including smallcaseAuthToken
        """
        return {
            "smallcase_auth_token": response.get("smallcaseAuthToken"),
            "smallcase_auth_id": response.get("smallcaseAuthId"),
            "broker": response.get("broker"),
            "broker_user_id": response.get("data", {}).get("userId"),
        }

    async def close(self):
        """Close HTTP client."""
        await self.client.aclose()


# Singleton instance
_gateway_instance: SmallcaseGateway | None = None


def get_smallcase_gateway() -> SmallcaseGateway:
    """Get or create Smallcase Gateway instance."""
    global _gateway_instance
    if _gateway_instance is None:
        _gateway_instance = SmallcaseGateway()
    return _gateway_instance
