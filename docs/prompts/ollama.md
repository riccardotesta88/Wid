# Prompt — Ollama (locale, dati sensibili)

Si usa per tutto ciò che contiene dati personali reali: questi dati non vanno mai inviati alle IA in cloud. Consiglio un modello generalista da 7–8B parametri, compatibile con 16 GB di RAM.

## M19 · Analisi delle interviste merchant (Fase 0)
Input: trascrizioni delle interviste, già anonimizzate.

Output: una tabella con una riga per intervista e queste colonne:
- interesse (sì/forse/no);
- scontrino medio dichiarato;
- POS usato;
- disponibilità alla beta;
- disponibilità a uno sconto ridotto sul post-match;
- obiezioni principali.

Chiudi con una sintesi aggregata. Nell'output non devono comparire nomi di persone o di locali.

## M19b · Feedback beta e NPS (Mesi 5–6)
Input: risposte ai form e note dei test.

Output: NPS calcolato, i 5 temi positivi e i 5 negativi più frequenti, i bug segnalati con la relativa frequenza.

## M14b · Dati sintetici di test
Genera 500 profili fittizi in formato JSON: nickname inventati, 3–8 tag presi dalla lista ufficiale, intento, città tra Alba, Asti e Cuneo. Nessun dato reale.
