FROM alpine:3.23
RUN apk add --no-cache nginx git python3 ca-certificates && mkdir -p /run/nginx /srv/sites && chown -R nginx:nginx /srv/sites /run/nginx /var/lib/nginx /var/log/nginx
COPY sync.py /opt/sync.py
COPY restore_diagnose.py /opt/restore_diagnose.py
COPY repair_permissions.py /opt/repair_permissions.py
RUN apk add --no-cache su-exec
COPY run.sh /opt/run.sh
ENV HOME=/tmp
CMD ["/bin/sh", "/opt/run.sh"]
