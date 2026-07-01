# Backend modules

Each feature lives in its own folder following the convention:

```
<module>/
  models.py       # SQLAlchemy models (import Base from app.core.db)
  schemas.py      # Pydantic request/response schemas
  repository.py   # DB access
  service.py      # business logic
  router.py       # FastAPI routes; included in app/api/router.py
  dependencies.py # auth / permission / scope dependencies (optional)
```

Planned modules (see ../../../docs/architecture.md for build order):
platform, payments_subscription, auth, rbac, tenants, hotels, users,
rooms, minibar, guests, stays, payments_guest, shifts, housekeeping,
reports. The `police` system is isolated and lives under app/police/.
