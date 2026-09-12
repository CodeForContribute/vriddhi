"""
FastAPI application for Vriddhi.

Provides REST API endpoints for portfolio management, optimization,
risk analysis, and tax calculations.

Deliberately empty of imports. This package used to re-export `app` from
vriddhi.api.main, which meant that touching anything under vriddhi.api - a
schema module, say - constructed the entire FastAPI application. That closed
a cycle: services/__init__ imports sync_service, sync_service imports
vriddhi.api.schemas.sync, which built the app, which imports routes/sync.py,
which imports SyncService from the module still half-way through executing.

Whichever side got imported first decided whether it blew up, so the Celery
worker's lazy `from vriddhi.services.in_app_notifications import ...` raised
ImportError and every "optimization complete" notification was silently lost
to an except-and-warn.

Import the application from where it is defined: `vriddhi.api.main:app`,
which is what the Dockerfile, the console script and uvicorn already use.
"""
