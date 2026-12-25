# Security Policy

## API Keys & Secrets

- Never commit `.env` files, API keys, or personal tokens to the repository.
- Local secrets belong in `backend/.env` (`chmod 600`), which is ignored by `.gitignore`.
- The static HTTP server in `backend/server.py` explicitly blocks requests to `backend/` and dotfiles.
