FROM alpine:3.23
RUN apk add --no-cache nodejs npm git python3 nginx ca-certificates \
    && adduser -D -H -s /sbin/nologin webapp \
    && adduser -D -H -s /sbin/nologin webbuild \
    && mkdir -p /run/nginx /var/lib/nginx /var/log/nginx
COPY manager.py /opt/manager.py
COPY repair_permissions.py /opt/repair_permissions.py
CMD ["python3", "-u", "/opt/manager.py"]
