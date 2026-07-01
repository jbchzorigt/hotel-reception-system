"""Models package.

Model classes are registered for Alembic/create_all via `app.models.registry`,
not here, so importing `app.models.base` from a model module does not trigger a
circular import.
"""
