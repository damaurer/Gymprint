# PostgreSQL mit pgBackRest für Gymprint (#125, ADR 0098). Basis ist dasselbe offizielle Image wie bisher (per
# Digest); pg_trgm und unaccent liegen dort als contrib bei. Gebaut, mit Trivy geprüft und signiert wird es wie das
# Image der Anwendung: ops/backup/postgres/build.sh (lokal und in der CI), ausgerollt per Digest über
# GYMPRINT_DB_IMAGE in /opt/gymprint/.env, Signatur prüft bin/gymprint-deploy.
#
# pgBackRest kommt aus dem PGDG-Repository, das das Basis-Image schon eingerichtet hat; die Version ist fest.
# Der Index von PGDG führt nur die jeweils neueste Fassung: Nach einer neuen Fassung bricht der Build, dann hier
# nachziehen (Liste unter https://apt.postgresql.org/pub/repos/apt/pool/main/p/pgbackrest/).
ARG POSTGRES_IMAGE=postgres:18.6@sha256:e3d24f6906d0760bf4da0dae872415391ededefad23fd471c47dc53b0ddf3c42
FROM ${POSTGRES_IMAGE}

ARG PGBACKREST_VERSION=2.60.1-1.pgdg13+1

RUN set -eux; \
    apt-get update; \
    apt-get install -y --no-install-recommends "pgbackrest=${PGBACKREST_VERSION}"; \
    rm -rf /var/lib/apt/lists/*; \
    pgbackrest version; \
    # Kein Dateiprotokoll (Wurzeldateisystem schreibgeschützt); Ausgabe geht ins Journal
    rm -rf /var/log/pgbackrest /etc/pgbackrest; \
    install -d -o postgres -g postgres -m 0700 /var/lib/pgbackrest /var/spool/pgbackrest

COPY gymprint-postgres-entrypoint /usr/local/bin/gymprint-postgres-entrypoint

# Konfiguration schreibt der Einstiegspunkt beim Start aus secrets/ in ein tmpfs (nie ins Image)
ENV PGBACKREST_CONFIG=/run/pgbackrest/pgbackrest.conf

ENTRYPOINT ["gymprint-postgres-entrypoint"]
CMD ["postgres"]
