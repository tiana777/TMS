@echo off
python -m backend.app.infrastructure.database.seed
python -m backend.app.infrastructure.database.seed_vendors
python -m backend.app.infrastructure.database.clean_for_production
echo Installation complete
