# PostgreSQL mit pgBackRest für Gymprint (#125, ADR 0098). Basis ist dasselbe offizielle Image wie bisher (per
# Digest); pg_trgm und unaccent liegen dort als contrib bei. Gebaut, mit Trivy geprüft und signiert wird es wie das
# Image der Anwendung: ops/backup/postgres/build.sh (lokal und in der CI), ausgerollt per Digest über
# GYMPRINT_DB_IMAGE in /opt/gymprint/.env, Signatur prüft bin/gymprint-deploy.
#
# pgBackRest kommt aus dem PGDG-Repository, das das Basis-Image schon eingerichtet hat; die Version ist fest.
# Der Index von PGDG führt nur die jeweils neueste Fassung: Nach einer neuen Fassung bricht der Build, dann hier
# nachziehen (Liste unter https://apt.postgresql.org/pub/repos/apt/pool/main/p/pgbackrest/).
ARG POSTGRES_IMAGE=postgres:18.7@sha256:64c8b0d31e4ab6ea665e8426ea406a94bf52de3c05b3a4a8bf713704eefa9328
FROM ${POSTGRES_IMAGE}

ARG PGBACKREST_VERSION=2.60.1-1.pgdg13+1

RUN set -eux; \
    apt-get update; \
    # Sicherheitskorrekturen von Debian seit dem Basis-Image (Trivy prüft mit --ignore-unfixed)
    apt-get upgrade -y --no-install-recommends; \
    apt-get install -y --no-install-recommends "pgbackrest=${PGBACKREST_VERSION}"; \
    rm -rf /var/lib/apt/lists/*; \
    pgbackrest version; \
    # Kein Dateiprotokoll (Wurzeldateisystem schreibgeschützt); Ausgabe geht ins Journal
    rm -rf /var/log/pgbackrest /etc/pgbackrest; \
    install -d -o postgres -g postgres -m 0700 /var/lib/pgbackrest /var/spool/pgbackrest; \
    # gosu dient nur dem Start als root; Gymprint startet immer als postgres (user 999:999 in deploy/).
    # Das Go-Binärprogramm bringt sonst Funde der Go-Standardbibliothek mit, die das Basis-Image erst spät nachzieht.
    rm /usr/local/bin/gosu

COPY gymprint-postgres-entrypoint /usr/local/bin/gymprint-postgres-entrypoint

# Konfiguration schreibt der Einstiegspunkt beim Start aus secrets/ in ein tmpfs (nie ins Image)
ENV PGBACKREST_CONFIG=/run/pgbackrest/pgbackrest.conf

ENTRYPOINT ["gymprint-postgres-entrypoint"]
CMD ["postgres"]
