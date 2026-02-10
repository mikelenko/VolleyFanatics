# VolleyFanatics

A powerful volleyball match analysis tool for PlusLiga, designed for deep tactical insights through sequence searching and rotation analysis.

## 🚀 Recent Performance Breakthrough

The core sequence search algorithm has been optimized for massive speed improvements:
- **Search Speedup**: **~350x faster** (searches reduced from 41s to **~115ms**)
- **Data Load**: Efficient caching layer reduces initialization time in web applications.
- **Accuracy**: 100% verified correctness across complex tactical patterns.

## ✨ Key Features

- **Sequence Builder**: Search for specific tactical patterns (e.g., *Serve -> Reception -> Middle Attack*).
- **Rotation Analysis**: Analyze team performance across different rotations.
- **Match Scraper**: Automated data ingestion from plusliga.pl.
- **Admin Panel**: Workflow management for match processing and data quality checks.
- **Sequence Explorer**: Web-based interface for interactive tactical discovery.

## 🛠️ Technology Stack

- **Backend**: Python 3.12, Flask, Pandas, SQLite
- **Efficiency**: Custom O(1) lookup structures for rotations and players
- **Data Engineering**: Robust migration and scraping pipeline

## 📦 Installation & Setup

1. **Clone the repository**:
   ```bash
   git clone https://github.com/mikelenko/VolleyFanatics.git
   cd VolleyFanatics
   ```

2. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

3. **Run the application**:
   - Web App: `python scripts/sequence_webapp.py`
   - Admin Panel: `python run_admin.py`

## 📊 Documentation & Rules
Project rules and database schema consistency are strictly enforced. See `docs/project_rules.md` for more details.

---
*Created for volleyball analysts and enthusiasts.*
