# Multi-Hazard Disaster Response & Rescue Platform
# Phase 0 — Project Blueprint

## Important Architecture Decisions

### Real-time Communication
- **FastAPI Native WebSockets** are used.
- **Socket.IO is NOT used.**
- No Redis for MVP or Phase 1.
- Real-time features are introduced in Phase 10.

### Geospatial Database
- **PostgreSQL** is used initially.
- **PostGIS** is future work.
- Advanced geospatial queries are not part of Phase 1.

### Caching / Infrastructure
- **Redis is NOT part of MVP or Phase 1.**
- No Kafka, Celery, or Elasticsearch.

### Disaster Data Strategy
- **Simulated disaster scenarios** are used during development.
- The application does NOT depend on live disaster APIs or government feeds.
- Simulation enables deterministic testing without external dependencies.

### AI / ML
- **AI/ML is future work.**
- No AI implementation in Phase 1.
- Rule-based systems will be introduced before any ML models.

## Core Principles
1. Modular monolith architecture.
2. Incremental development with working increments at each phase.
3. Clear separation of concerns: API, services, models, schemas.
4. Environment-based configuration.
5. No overengineering.

## Disclaimer
This is an academic prototype. It is NOT an official emergency service and must not replace government emergency systems.
