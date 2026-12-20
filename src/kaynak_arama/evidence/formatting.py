"""Terminal and JSON output formatting for E03 / Preserve / session responses."""
from __future__ import annotations

import json


def emit(body, as_json):
    if as_json:
        print(json.dumps(body, ensure_ascii=False, allow_nan=False))
    elif body.get("schema_version") == "connect-1":
        print(f"İstemci: {body['client']} ({body['scope']})")
        print(f"Hedef dosya: {body['target_path']}")
        print("Not: Hiçbir harici dosya değiştirilmedi (salt okunur çıktı).")
        print("\nAşağıdaki yapılandırmayı hedef dosyaya ekleyin:\n")
        print(body["snippet"].rstrip("\n"))
        print("\nAdımlar:")
        for index, step in enumerate(body["steps"], start=1):
            print(f"{index}. {step}")
    elif body.get("schema_version") == "preserve-1":
        best = body["best_answer"]
        print("Preserve yanıt adayı: " + (best["text"] if best else "Getirilen kaynaklardan yanıt seçilemedi."))
        if body["original_rejected"] and body["language"] == "tr":
            print("İlk aramada kısa yanıt seçilemediği için çeviri yapılmadı. "
                  "Aşağıdaki kaynak alıntılarını inceleyin.")
        if best:
            print("Kaynak: " + best["path"])
            print("Bildirilen geçerlilik: " + best["validity"]["status"])
        print("Arama sayısı: " + str(body["search_count"]))
        for route, response in body["searches"].items():
            print("\nSorgu (" + route + "): " + response["query"])
            emit(response, False)
    elif "results" in body:
        latest = body
        if "session" in body:
            session = body["session"]
            print(f"Oturum: {session['id']} | Arama: {session['search_count']}/{session['max_searches']} | Durum: {session['status']} | Durma: {session['stop_reason']}")
            if body["error"]:
                print(f"Arama hatası: {body['error']['code']} — {body['error']['message']}")
            assessment = body["trace"]["assessment"]
            if assessment:
                print(f"Ajan değerlendirmesi: {assessment['decision']} — {assessment['reason']}")
                if assessment["answer"]:
                    print("Ajanın yanıtı: " + assessment["answer"])
            if body["answer_query"] is None:
                return
            print("QA adayının sorgusu: " + body["answer_query"])
            latest = next(step["response"] for step in reversed(body["trace"]["steps"]) if step["response"])
        if latest["index_metadata"]["status"] == "changed":
            print("Uyarı: Yan metadata dosyası değişti. Geçerlilik bilgisi indeksleme anına ait.")
        best = body.get("best_answer")
        if best:
            print("Modelin yanıt adayı: " + best["text"])
            validity = best["validity"]
            print(f"Kaynak: {best['relative_path']} | Bildirilen geçerlilik: {validity['status']} ({validity['as_of']})")
            if best["source_status"] != "current":
                change = "değişti" if best["source_status"] == "changed" else "bulunamadı"
                print(f"Uyarı: Dosya {change}. Aday indekslenmiş eski metinden alındı. İndeksi güncelleyip tekrar arayın.")
        elif body["results"]:
            print("Model, getirilen kaynaklardan kısa bir yanıt seçemedi.")
        else:
            print("İndekste aranabilir metin yok.")
        for row in body["results"]:
            print(f"\n{row['rank']}. {row['path']}")
            if "validity" in row:
                print(f"  Dosya: {row['source_status']} | Bildirilen geçerlilik: {row['validity']['status']} ({row['validity']['as_of']})")
            for quote in row["quotes"]:
                print("  " + quote["text"])
    else:
        print(json.dumps(body, ensure_ascii=False, indent=2, allow_nan=False))
