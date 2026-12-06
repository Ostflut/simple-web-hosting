# Änderungen

# 1.0.0

- Erste stabile Version 1.0.0.

# 0.3.1-beta

- Optional integrierter Cloudflared-Connector und authentifizierte mTLS-Verbindungen zu den vier Runtime-Slots. Migration ist erforderlich.

## 0.2.2-beta

- Repariert Besitzer und fehlende Eigentümerrechte verwalteter Sites beim Start; Symlinks werden nicht verfolgt und Hardlinks abgewiesen.
- Der Zugriffsausfall wurde auf HAOS bestätigt; warum die Wiederherstellung Rechte änderte, ist ungeklärt. Die Reparatur selbst muss auf HAOS geprüft werden.

## 0.2.1-beta

- Lesende Startdiagnose für Besitzer und Berechtigungen nach Wiederherstellung; HAOS-Ursache noch nicht bestätigt.
- Die Diagnose verändert keine Website-Dateien. Die Node-Runtime setzt den Besitzer von `/data/app` selbst, nicht aber rekursiv für enthaltene Daten; deren Wiederherstellung muss ebenfalls geprüft werden.

## 0.2.0-beta

- Optionaler Reverse-Proxy zu separaten Add-ons mit WebSocket-Unterstützung.
- Separate Node-Runtime für eigene Anwendungen; HAOS-Test steht aus.

## 0.1.0-beta

- Erste Beta für AMD64: statisches Hosting mehrerer GitHub-Websites mit sequenziellem Polling.
- Persistente Releases und Git-Cache, konfigurierbare Speicherüberwachung und Zeitlimits.
- Blockweiser Archivexport, Abbruch und Bereinigung bei Fehlern; Speichergrenzen sind keine harte Quota.
- Git LFS und ein lokaler Medienordner sind für Version 1.1 vorgesehen.
# 0.2.3-beta

- Optional eine ausdrücklich konfigurierte Cloudflared-Gegenstelle für die Client-IP vertrauen. Standardmäßig werden Client-IP-Header nicht übernommen.
