# Änderungen

# 0.3.1

- Runtime-Proxy erfordert mTLS; Anwendungen müssen auf Loopback lauschen. Ein pro Start erzeugtes Token authentifiziert die Besucher-IP gegenüber der Anwendung. Migration und Zertifikate vor dem Update vorbereiten.

## 0.2.3 – experimentell

- Repariert beim Start Besitzer und fehlende Eigentümerrechte im privaten App-Datenverzeichnis, ohne Symlinks zu folgen. Auf HAOS noch nicht geprüft.

## 0.2.2 – experimentell

- Ausführbare Dateien bleiben für den Anwendungsbenutzer nach dem Build ausführbar. Die Ursache wurde auf HAOS bestätigt; diese Korrektur muss dort noch getestet werden.

## 0.2.1 – Diagnoseversion

- Diagnose von Mount-Optionen, Benutzern, Dateirechten und Next.js-Start vor dem Anwendungsstart.
- Prozessende und fehlgeschlagener HTTP-Healthcheck werden getrennt gemeldet.
- Noch nicht auf HAOS getestet.

## 0.2.0 – experimentell

- Vier unabhängig installierbare Runtime-Slots.
- Home-Assistant-Sicherung bei gestopptem Add-on und Limit für offene Dateien.
- Bereinigung verwaister Releases nach erfolgreichem Start.
- Next.js-Testprojekt mit Login, SQLite und Upload.

## 0.1.0 – experimentell

- Eigenständige Node.js-Runtime mit GitHub-Abruf, npm-Build und Healthcheck vor der NGINX-Umschaltung.
- Private persistente Anwendungsdaten und getrennte Benutzer für Build und Laufzeit.
- HAOS-Installation, Add-on-Netzwerk und Cloudflare Tunnel müssen noch auf dem Zielgerät geprüft werden.
# 0.2.4

- Optionale Trennung von Build- und Laufzeitvariablen über `build_environment`.
- Dokumentiert die Grenzen der Ressourcen- und Netzwerkisolation.
- NGINX-Steuerdateien liegen in einem rootgeschützten Laufzeitverzeichnis statt im gemeinsamen `/tmp`.
