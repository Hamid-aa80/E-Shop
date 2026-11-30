# E-Shop

## Environment files

Keep local `.env` files out of Git and deployment builds. Configure production
environment variables through the hosting provider instead. Vite variables
prefixed with `VITE_` are included in browser code and must not contain secrets.

Removing an environment file from Git tracking does not remove it from existing
Git history. Rotate any credentials that have been committed.
