FROM cloudflare/cloudflared:2026.12.0 AS cloudflared
FROM alpine:3.23
COPY --from=cloudflared /usr/local/bin/cloudflared /usr/local/bin/cloudflared
RUN apk add --no-cache nginx git python3 ca-certificates && mkdir -p /run/nginx /srv/sites && chown -R nginx:nginx /srv/sites /run/nginx /var/lib/nginx /var/log/nginx
RUN nginx -V 2>&1 | grep -q -- --with-http_realip_module
COPY sync.py /opt/sync.py
COPY restore_diagnose.py /opt/restore_diagnose.py
COPY repair_permissions.py /opt/repair_permissions.py
RUN apk add --no-cache su-exec
COPY run.sh /opt/run.sh
ENV HOME=/tmp
CMD ["/bin/sh", "/opt/run.sh"]
