# Haftalık AI analizi (Gemini)

Otomatik: `Weekly Gemini Analysis` workflow'u pazartesi ve cuma çalışır (Actions sekmesinden elle de başlatılabilir).
Gereken tek şey repo secret'ı `GEMINI_API_KEY`.

## Elle yapmak istersen

1. `python scripts/ai_prompt.py` çalıştır. `analysis/prompt.txt` oluşur.
2. Dosyanın tamamını Gemini'ye yapıştır (Google Arama açık olsun).
3. Gelen JSON'u `analysis/ai_analysis.json` içine yapıştır (eskisinin üzerine).
4. Commit + push. (GitHub web arayüzünden de düzenleyebilirsin.) Senkron otomatik çalışır.

Uygulama analizleri gün gün alır: maç 5 günlük pencereye girince görünür.
