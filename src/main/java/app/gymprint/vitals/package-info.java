/**
 * Web Vitals aus dem Betrieb (#126, ADR 0099, TNFA-01, NFA-02): Die App meldet LCP, INP und CLS je Seitenaufruf; der
 * Server verdichtet sie sofort zu Kennzahlen je Bereich der App und Geräteklasse. Kein Personenbezug, keine
 * Speicherung einzelner Werte. Technisches Modul ohne Abhängigkeit zu Fachmodulen.
 */
package app.gymprint.vitals;
