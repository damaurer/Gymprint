# syntax=docker/dockerfile:1.7
# Photon-Geokodierung für Gymprint (#81, ADR 0054): offizielle Release-JAR mit fester Version und geprüfter
# Prüfsumme auf einer per Digest festgelegten JRE (Photon verlangt Java 21). Läuft ohne Root, nur im internen Netz.
#
# Bauen (auf dem Server oder lokal):  docker build -t gymprint-photon:1.3.0 ops/photon
# Den Index baut und wechselt ops/photon/photon-index.sh (docs/03 B5); der Container liest ihn aus /photon/<index>.
FROM eclipse-temurin:21.0.13.1_2-jre-noble@sha256:897ec01ae1350622de0d5393a48a4ffffee8fe1609f248f4389578b919eaf9f5

# Neue Version: Nummer und SHA-256 der JAR aus dem Release (github.com/komoot/photon/releases) gemeinsam ändern
ADD --checksum=sha256:a89707c0045e4807b2a1180e132e68e108d998709f48b6c94b98a6e281f571a5 \
    https://github.com/komoot/photon/releases/download/1.3.0/photon-1.3.0.jar /opt/photon/photon.jar

RUN chmod 0444 /opt/photon/photon.jar \
    && groupadd --system --gid 2322 photon \
    && useradd --system --uid 2322 --gid photon --home-dir /photon --shell /usr/sbin/nologin photon \
    && mkdir -p /photon \
    && chown photon:photon /photon

COPY --chmod=0555 healthcheck.sh /opt/photon/healthcheck.sh

USER photon:photon
WORKDIR /photon
ENV PHOTON_INDEX=current \
    JAVA_TOOL_OPTIONS="-XX:MaxRAMPercentage=50"
EXPOSE 2322
VOLUME ["/photon"]

HEALTHCHECK --interval=30s --timeout=5s --start-period=120s --retries=3 CMD ["/opt/photon/healthcheck.sh"]

# Index aus /photon/${PHOTON_INDEX}; die übrigen Speicher (OpenSearch) nimmt sich Photon aus dem restlichen RAM
ENTRYPOINT ["/bin/sh", "-c", "exec java -jar /opt/photon/photon.jar serve -data-dir \"/photon/${PHOTON_INDEX}\" -listen-ip 0.0.0.0 -listen-port 2322 \"$@\"", "photon"]
