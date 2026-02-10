# Project Rules
## Database & Scraper Consistency
- **Rule**: Schema changes (columns, tables) → immediately update scrapers ([season_scraper.py](cci:7://file:///C:/Users/micha/.gemini/antigravity/scratch/scripts/scrapers/season_scraper.py:0:0-0:0), [team_scraper.py](cci:7://file:///C:/Users/micha/.gemini/antigravity/scratch/scripts/scrapers/team_scraper.py:0:0-0:0), etc.).
- **Why**: [rebuild_database.py](cci:7://file:///C:/Users/micha/.gemini/antigravity/scratch/rebuild_database.py:0:0-0:0) must always work without errors.
## Migration vs. Ingestion
- **Rule**: Data fixes require BOTH:
  1. **Migration**: Fix existing DB data.
  2. **Ingestion**: Update scrapers to produce correct data.
- **Why**: Fixing only existing data regresses on next scrape.
## Sequence Explorer Compatibility
- **Rule**: Changes to [sequence_explorer.py](cci:7://file:///C:/Users/micha/.gemini/antigravity/scratch/scripts/sequence_explorer.py:0:0-0:0) or [sequence_webapp.py](cci:7://file:///C:/Users/micha/.gemini/antigravity/scratch/scripts/sequence_webapp.py:0:0-0:0) logic (action types, result values, filtering) **MUST** be compatible with:
  1. **Database schema** (column names, data types).
  2. **Scraper output** (values produced by [map_action()](cci:1://file:///C:/Users/micha/.gemini/antigravity/scratch/volley/parsing.py:5:0-59:30) in [volley/parsing.py](cci:7://file:///C:/Users/micha/.gemini/antigravity/scratch/volley/parsing.py:0:0-0:0)).
- **Why**: The explorer queries real data; mismatched assumptions break analysis.