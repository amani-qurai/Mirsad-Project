"""All SQLAlchemy access (ADR-0001 §6). Functions take a Connection inside the caller's
transaction and return plain values; nothing here decides anything about the data."""
