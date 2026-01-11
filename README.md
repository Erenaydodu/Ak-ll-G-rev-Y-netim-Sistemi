# Akıllı Görev ve Öncelik Yönetim Sistemi (Proje #1)

Bu repo, BIL440 Final Projesi: "Akıllı Görev ve Öncelik Yönetim Sistemi" için bir başlangıç uygulamasıdır.
Backend: Flask + SQLAlchemy + SQLite
Frontend: Basit HTML + JS (fetch)

Özellikler:
- Kullanıcıya özel görevler (user_id ile ayrılır)
- Görev CRUD (başlık, açıklama, öncelik, tahmini süre, son teslim tarihi, bağımlılıklar)
- Bağımlılık (bir görev diğerinden önce tamamlanmalı)
- Analiz endpoint'i: gecikme riski, öncelik çakışmaları, yeniden önceliklendirme önerisi (kural-temelli AI)
- AI karar günlük kaydı: `AI_DECISION_LOG.md`

Kurulum & Çalıştırma:
1. Python 3.9+ kullan.
2. Sanal ortam oluştur ve aktive et:
   python -m venv venv
   source venv/bin/activate   # veya Windows: venv\Scripts\activate
3. Gereksinimleri yükle:
   pip install -r requirements.txt
4. Veritabanını başlat:
   python app.py initdb
5. Sunucuyu başlat:
   python app.py run
6. Tarayıcıda `http://127.0.0.1:5000/` aç.

API (kısa):
- GET /api/tasks?user_id=<id>
- POST /api/tasks  (JSON)
- PUT /api/tasks/<id>
- DELETE /api/tasks/<id>
- POST /api/analysis  (JSON { "user_id": <id> }) -> risk, conflicts, suggestions

Notlar:
- Bu bir başlangıç uygulamasıdır; prod ortam için authentication, pagination, input validation, rate limiting, unit tests eklenmelidir.
- AI öneri motoru `ai_engine.py` içinde kural-temelli olarak bulunur. İstersen OpenAI ya da başka ML modelleri ile entegre edilebilir.
