Kassesystem med SQLite (fresh DB included)

Installation (local):
1. Install Python (add to PATH)
2. Unzip
3. Open command prompt in folder
4. pip install -r requirements.txt
5. python app.py
6. Open http://127.0.0.1:5000/ or http://YOUR_IP:5000/ for other devices on LAN

Notes:
- Leader (kofod/alexLA) can edit users, inventory, profit. Changes are permanent in data.db.
- Undo works for 30s after a sale.
- data.db is included and fresh (no sales). The app will also safely create tables if data.db missing.
