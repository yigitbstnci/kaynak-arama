---
title: Yerel SQLite Geçiş Planı (2027)
subject: depolama-mimarisi
document_date: 2026-11-01
valid_from: 2027-01-01
supersedes:
  - senaryolar/karar-veritabani-2025.md
---
# Yerel SQLite Geçiş Planı (2027)

## Karar
1 Ocak 2027 itibarıyla kişisel arşiv indeksleme katmanı tek dosyalık SQLite (WAL kipi) yapısına geçirilecektir.

## Gerekçe
Sunucu kurulumu gerektirmeden çevrimdışı çalışabilmek, atomik snapshot yayını yapmak ve kurulum karmaşıklığını ortadan kaldırmak hedeflendi.
