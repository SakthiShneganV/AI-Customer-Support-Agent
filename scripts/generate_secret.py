"""Prints a random secret you can paste into .env as SECRET_KEY."""
import secrets

print(secrets.token_urlsafe(48))
