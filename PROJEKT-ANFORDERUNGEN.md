# Anleitung für Coding-Agenten: Node-Webprojekt

Diesen Auftrag bei neuen Projekten verwenden:

> Entwickle das Projekt für Simple Web Hosting auf Home Assistant OS (AMD64, Alpine Linux). Liefere `package.json` und `package-lock.json`; `npm ci`, optional `npm run build` und `npm start` müssen funktionieren. Der Server liest `PORT`, lauscht ausschließlich auf `127.0.0.1` und bietet einen unauthentifizierten HTTP-Healthcheck. Öffne keine weiteren Netzwerkports. Lege SQLite, Uploads und alle dauerhaften Daten unter `DATA_DIR` ab; schreibe nicht ins Release-Verzeichnis. Konfiguriere Geheimnisse ausschließlich über Umgebungsvariablen. Der Build läuft ohne Zugriff auf `DATA_DIR`, erhält aber konfigurierte Umgebungsvariablen. Unterstütze Neustarts und teste persistente Daten und fehlerhafte Updates. Dokumentiere Migrationen, Sicherungen und benötigte externe Datenbanken. Implementiere sichere Authentifizierung, Sitzungen, CSRF-Schutz, Upload-Prüfung und Zugriffskontrolle für die konkrete Anwendung. Berücksichtige den Reverse-Proxy und HTTPS. Prüfe bei Next.js, ob benötigte Caches in einem schreibgeschützten Release funktionieren.

Diese Vorgabe ist ein Anwendungsvertrag; der Runtime-Container erzwingt keine Netzwerkisolation gegenüber kompromittiertem Anwendungscode.

Für besucherbezogene Limits darf die Anwendung `X-Forwarded-For` nur als einzelne gültige IP verwenden, wenn die direkte Gegenstelle `127.0.0.1` ist und der Header `X-Runtime-Proxy-Token` mit der Umgebungsvariable `RUNTIME_PROXY_TOKEN` übereinstimmt. Die Runtime erzeugt das Geheimnis beim Start und überschreibt den Header. Ohne gültigen Nachweis nur die direkte Gegenstelle verwenden; den Token niemals ausgeben oder weiterreichen.

Das Beispiel unter `tests/fixtures/next-app` dient ausschließlich Funktionstests. Seine vereinfachte Anmeldung ist keine Vorlage für produktive Authentifizierung. Die Runtime und ihre HAOS-Integration sind in Version 1 enthalten; siehe `node_runtime/README.md`.
